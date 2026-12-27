"""The editor: the workspace's source, checking it and saving it."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from c4studio.atomic import atomic_write
from c4studio.diagnostics import Diagnostic, Severity
from c4studio.graph import react_flow
from c4studio.languages.calm import (
    read_calm,
    theme_edit,
    theme_references,
)
from c4studio.languages.structurizr.dsl import ParseError, parse_dsl
from c4studio.languages.structurizr.json_reader import parse_json
from c4studio.languages.structurizr.locations import style_locations
from c4studio.models import Workspace
from c4studio.sources import (
    SourceFormat,
    element_locations,
    is_layout_file,
    json_format,
)
from c4studio.webapp.bodies import CheckRequest, SaveSourceRequest
from c4studio.webapp.checks import run_checks
from c4studio.webapp.paths import (
    CALM_LOCKED,
    client_diagnostic,
    fingerprint_of,
    is_calm,
    locks_itself,
    read_source,
    safe_resolve,
)
from c4studio.webapp.reload import reload_now
from c4studio.webapp.state import (
    AppState,
    forget_sources,
    get_state,
    locked,
    require_workspace,
    require_writable,
)

router = APIRouter()


def _check_json(state: AppState, target: Path, text: str) -> dict[str, Any]:
    """``POST /api/check`` for a JSON buffer (PP-286).

    A JSON buffer used to be parsed as DSL, which reported a missing
    ``workspace`` block on every Structurizr export. It is checked as what
    it is: its syntax, then, for a Structurizr workspace, its contents. A
    CALM architecture gets the CALM reader's structural checks (PP-287),
    and other JSON (lint configuration, schemas) needs only to parse.
    """
    diagnostics: list[Diagnostic] = []
    workspace: Workspace | None = None
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        diagnostics.append(
            Diagnostic(
                message=f"not valid JSON: {exc.msg}",
                path=target,
                line=exc.lineno,
                column=exc.colno,
                code="invalid-json",
            )
        )
    else:
        fmt = json_format(data)
        if fmt is SourceFormat.CALM:
            diagnostics.extend(read_calm(text, path=target).diagnostics)
        elif fmt is SourceFormat.STRUCTURIZR_JSON:
            try:
                workspace = parse_json(text)
            except (ValueError, KeyError, TypeError) as exc:
                diagnostics.append(
                    Diagnostic(message=str(exc), path=target, code="invalid-workspace")
                )
            else:
                diagnostics.extend(workspace.diagnostics)
    return {
        "ok": not any(d.severity is Severity.ERROR for d in diagnostics),
        "diagnostics": [client_diagnostic(state.root, d) for d in diagnostics],
        "name": workspace.name if workspace is not None else None,
        "views": react_flow.views_index(workspace) if workspace is not None else [],
    }


@router.post("/api/check")
def check_source(
    body: CheckRequest, state: AppState = Depends(get_state)
) -> dict[str, Any]:
    """Parse DSL text and report its problems, touching nothing.

    Writes no file and mutates no server state — the loaded workspace,
    the graph caches and the reload generation are all left exactly as
    they were. It answers a question about some text; that is all.

    Not guarded by :func:`require_writable`: checking is a read, and
    Viewer wants diagnostics for the file it is displaying too.

    A fragment is not a valid workspace on its own, so a buffer that
    belongs to the loaded workspace is parsed *in its root's context*
    with the buffer standing in for the file on disk. Checking a
    fragment in isolation would report a missing ``workspace`` block
    and nothing useful.
    """
    target = safe_resolve(state.root, body.path)
    if target.suffix.lower() == ".json":
        return _check_json(state, target, body.content)
    if body.root is not None:
        root = safe_resolve(state.root, body.root)
    elif state.current_path is not None and (
        target == state.current_path or target in state.watch_files
    ):
        root = state.current_path
    else:
        root = target

    overlay = {target: body.content}
    # `overlay.get(root)` covers "the buffer is the root"; the overlay
    # itself covers "the buffer is a fragment of it". One path, both.
    root_text = overlay.get(root)
    if root_text is None:
        try:
            root_text = root.read_text(encoding="utf-8")
        except OSError as exc:
            raise HTTPException(
                status_code=404, detail=f"Cannot read {body.path}: {exc}"
            ) from exc

    workspace: Workspace | None = None
    try:
        workspace = parse_dsl(
            root_text, base_dir=root.parent, path=root, overlay=overlay
        )
    except ParseError as error:
        # Every problem found, not just the one that stopped parsing.
        diagnostics = list(error.diagnostics)
    else:
        diagnostics = list(workspace.diagnostics)

    return {
        "ok": not any(d.severity is Severity.ERROR for d in diagnostics),
        "diagnostics": [client_diagnostic(state.root, d) for d in diagnostics],
        "name": workspace.name if workspace is not None else None,
        # Free, since the workspace is already in hand, and it lets the
        # editor show a view appearing or disappearing as you type —
        # including a warning that the view you are looking at is about
        # to go away.
        "views": react_flow.views_index(workspace) if workspace is not None else [],
    }


@router.put("/api/source")
@locked
def save_source(
    body: SaveSourceRequest, state: AppState = Depends(require_writable)
) -> dict[str, Any]:
    """Write DSL text to a file under the root.

    Saving is the render trigger: the write changes the file's mtime,
    which is the signal the live-reload watcher exists to notice. Rather
    than leave that to the next poll, the reload happens here and the
    resulting ``generation`` comes back in the response — so the client
    can tell its own save apart from someone else's edit and leave the
    buffer alone for the former.

    **Invalid DSL still saves.** An editor that refuses to save
    mid-thought is unusable. The text lands on disk, the response
    carries the diagnostics, and the last good workspace keeps being
    served — the same fail-soft contract the watcher already honours.
    """
    target = safe_resolve(state.root, body.path)
    # A locked file stays locked: removing the key is done elsewhere,
    # by whoever owns the tool that generates it.
    if target.exists() and locks_itself(target):
        raise HTTPException(status_code=403, detail=CALM_LOCKED)
    if is_layout_file(target):
        # Per-user UI state, written only by the layout routes. The
        # editor never lists one, so a request to save one is not
        # coming from the editor (PP-286).
        raise HTTPException(
            status_code=403,
            detail="Layout files are written by arranging a diagram, not saved",
        )

    on_disk = fingerprint_of(target)
    if not body.force and on_disk != body.fingerprint:
        # Someone else wrote to this file since the buffer was loaded.
        # Hand back what is actually there, so the client can show both
        # sides without a second round trip.
        raise HTTPException(
            status_code=409,
            detail={
                "code": "conflict",
                "path": body.path,
                "fingerprint": on_disk,
                "content": (read_source(target)[0] if on_disk is not None else None),
            },
        )

    if on_disk is not None and not read_source(target)[1]:
        # Writing it would replace whatever those bytes really were
        # with the U+FFFD the reader substituted.
        raise HTTPException(
            status_code=422,
            detail=f"{body.path} is not valid UTF-8 and cannot be edited here",
        )

    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        atomic_write(target, body.content)
    except OSError as exc:
        raise HTTPException(
            status_code=400, detail=f"Cannot write {body.path}: {exc}"
        ) from exc

    # Unconditional, and before the reload: `begin_watching` clears
    # this too, but only on a *successful* load. Leaving it to that
    # would serve pre-save text after a save that does not parse, and
    # the editor's fingerprints would silently diverge from disk.
    forget_sources(state)

    reloaded = state.current_path is not None and (
        target == state.current_path or target in state.watch_files
    )
    if reloaded:
        reload_now(state)

    workspace = state.workspace
    return {
        "path": body.path,
        # Recomputed from disk rather than hashed from the request, so
        # the client's next save is exact even if the filesystem
        # normalised something.
        "fingerprint": fingerprint_of(target),
        "generation": state.generation,
        "reloaded": reloaded,
        "error": state.load_error or None,
        "diagnostics": [
            client_diagnostic(state.root, d)
            for d in (workspace.diagnostics if workspace else [])
        ],
        "views": react_flow.views_index(workspace) if workspace else [],
    }


@router.get("/api/source")
def get_source(state: AppState = Depends(get_state)) -> dict[str, Any]:
    """Return the loaded workspace's DSL source files and element sites.

    ``files`` holds every DSL file (root plus ``!include`` fragments)
    with root-relative paths; ``locations`` maps element ids to the
    file and 1-based line where they are defined, for the source
    viewer's double-click-to-definition.
    """
    require_workspace(state)
    if state.current_path is None:
        raise HTTPException(status_code=409, detail="No source file loaded")
    epoch = state.epoch
    cached = state.source_cache
    if cached is not None:
        return cached

    dsl_suffixes = {".dsl", ".structurizr"}
    files: list[dict[str, Any]] = []
    seen: set[Path] = set()
    candidates = [state.current_path] + list(state.watch_files)
    # A CALM architecture's theme and mapping files are part of what
    # it is drawn from, and the card's recolouring edits the theme
    # (PP-324), so they are offered beside it with their fingerprints.
    calm = is_calm(state.current_path)
    for file in candidates:
        if file in seen:
            continue
        seen.add(file)
        offered = file.suffix.lower() in dsl_suffixes or (
            calm and file.suffix.lower() == ".json" and file.is_relative_to(state.root)
        )
        if not offered and file != state.current_path:
            continue
        try:
            content, editable = read_source(file)
        except OSError:
            continue
        if locks_itself(file, content):
            editable = False
        try:
            rel = file.relative_to(state.root).as_posix()
        except ValueError:
            rel = file.name
        files.append(
            {
                "path": rel,
                "content": content,
                # The editor's baseline for conflict detection, and its
                # cue not to offer editing a file it cannot faithfully
                # write back.
                "fingerprint": fingerprint_of(file),
                "editable": editable,
            }
        )

    locations: dict[str, dict[str, Any]] = {}
    if state.current_path.suffix.lower() in dsl_suffixes or is_calm(state.current_path):
        for eid, (path, line) in element_locations(state.current_path).items():
            try:
                rel = path.relative_to(state.root).as_posix()
            except ValueError:
                rel = path.name
            locations[eid] = {"path": rel, "line": line}

    # Where each style rule is written (PP-230), in source order, so the
    # details card can jump to the rule that paints a selection. A
    # theme's rules are absent: they come from a URL, not a file.
    styles: list[dict[str, Any]] = []
    if state.current_path.suffix.lower() in dsl_suffixes:
        for kind, tag, path, line in style_locations(state.current_path):
            try:
                rel = path.relative_to(state.root).as_posix()
            except ValueError:
                rel = path.name
            styles.append({"kind": kind, "tag": tag, "path": rel, "line": line})
    elif calm:
        # The theme files' rules, in the order they are named (PP-324).
        try:
            arch_text = state.current_path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            arch_text = ""
        for reference in theme_references(arch_text):
            theme = (state.current_path.parent / reference).resolve()
            if not theme.is_relative_to(state.root) or not theme.is_file():
                continue
            try:
                theme_text = theme.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            rel = theme.relative_to(state.root).as_posix()
            for kind, tag, line in theme_edit.rule_locations(theme_text):
                styles.append({"kind": kind, "tag": tag, "path": rel, "line": line})

    data = {"files": files, "locations": locations, "styles": styles}
    if epoch == state.epoch:
        state.source_cache = data
    return data


@router.get("/api/checks")
def model_checks(state: AppState = Depends(get_state)) -> dict[str, Any]:
    """The model check: ``c4 lint`` and the workspace's schema (PP-282).

    Findings have the shape of ``c4 lint --json``, each naming the
    element it is about (``elementId``) so the diagram can mark it.
    ``schema`` is the schema checked against, if the workspace names
    one; ``schemaError`` says why it could not be used.
    """
    require_workspace(state)
    return run_checks(state)
