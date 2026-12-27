"""The editor: the workspace's source, checking it and saving it."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from c4studio.atomic import atomic_write
from c4studio.diagnostics import Diagnostic, Severity
from c4studio.graph import react_flow
from c4studio.languages.base import Checked
from c4studio.languages.registry import (
    DEFAULT_LANGUAGE,
    language_of_json,
    language_of_suffix,
)
from c4studio.sources import detect_language, is_layout_file
from c4studio.webapp.bodies import CheckRequest, SaveSourceRequest
from c4studio.webapp.checks import run_checks
from c4studio.webapp.paths import (
    client_diagnostic,
    fingerprint_of,
    lock_reason,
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


def _checked(state: AppState, found: Checked) -> dict[str, Any]:
    """What ``POST /api/check`` answers."""
    return {
        "ok": not any(d.severity is Severity.ERROR for d in found.diagnostics),
        "diagnostics": [client_diagnostic(state.root, d) for d in found.diagnostics],
        "name": found.workspace.name if found.workspace is not None else None,
        # Free when a workspace is already in hand, and it lets the
        # editor show a view appearing or disappearing as you type —
        # including a warning that the view you are looking at is about
        # to go away.
        "views": (
            react_flow.views_index(found.workspace)
            if found.workspace is not None
            else []
        ),
    }


def _check_json(target: Path, text: str) -> Checked:
    """``POST /api/check`` for a JSON buffer (PP-286).

    Its syntax, then whatever its language checks. JSON of no language
    (lint configuration, schemas) needs only to parse.
    """
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return Checked(
            [
                Diagnostic(
                    message=f"not valid JSON: {exc.msg}",
                    path=target,
                    line=exc.lineno,
                    column=exc.colno,
                    code="invalid-json",
                )
            ]
        )
    language = language_of_json(data)
    return Checked([]) if language is None else language.check(text, target)


@router.post("/api/check")
def check_source(
    body: CheckRequest, state: AppState = Depends(get_state)
) -> dict[str, Any]:
    """Parse some source text and report its problems, touching nothing.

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
        return _checked(state, _check_json(target, body.content))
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

    language = language_of_suffix(target.suffix.lower()) or DEFAULT_LANGUAGE
    return _checked(state, language.check(root_text, root, overlay))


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
    reason = lock_reason(target) if target.exists() else None
    if reason is not None:
        raise HTTPException(status_code=403, detail=reason)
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

    language = detect_language(state.current_path)
    files: list[dict[str, Any]] = []
    candidates = [state.current_path, *state.watch_files]
    if language is None:
        candidates = [state.current_path]
    else:
        candidates = language.editor_files(state.current_path, candidates, state.root)
    for file in dict.fromkeys(candidates):
        try:
            content, editable = read_source(file)
        except OSError:
            continue
        if lock_reason(file, content) is not None:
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

    def shown(path: Path) -> str:
        try:
            return path.relative_to(state.root).as_posix()
        except ValueError:
            return path.name

    locations: dict[str, dict[str, Any]] = {}
    # Where each style rule is written (PP-230), in source order, so the
    # details card can jump to the rule that paints a selection. A
    # theme's rules are absent: they come from a URL, not a file.
    styles: list[dict[str, Any]] = []
    # The editor opens a source without a suffix, but cannot name it back.
    if language is not None and state.current_path.suffix:
        for eid, (path, line) in language.element_locations(state.current_path).items():
            locations[eid] = {"path": shown(path), "line": line}
        for kind, tag, path, line in language.style_locations(
            state.current_path, state.root
        ):
            styles.append({"kind": kind, "tag": tag, "path": shown(path), "line": line})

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
