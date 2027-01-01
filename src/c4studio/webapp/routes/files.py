"""The file tree: listing, loading, and changing files and folders."""

from __future__ import annotations

import shutil
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from c4studio import layout_sidecar, templates
from c4studio.graph import react_flow
from c4studio.languages.registry import SOURCE_SUFFIXES
from c4studio.sources import (
    WorkspaceLoadError,
    detect_language,
    is_layout_file,
    load_workspace,
)
from c4studio.webapp.bodies import FolderRequest, LoadRequest, RenameRequest
from c4studio.webapp.checks import checks_token_of
from c4studio.webapp.discovery import kind_of, walk_source_files
from c4studio.webapp.paths import (
    client_diagnostic,
    editability,
    fingerprint_of,
    lock_reason,
    read_source,
    relative_or_name,
    safe_resolve,
    safe_resolve_dir,
)
from c4studio.webapp.reload import (
    after_tree_change,
    apply_saved_layout,
    begin_watching,
    reload_now,
    watch_token_of,
)
from c4studio.webapp.state import (
    AppState,
    drop_model_caches,
    get_state,
    locked,
    require_writable,
)

router = APIRouter()


def _iter_source_files(root: Path, state: AppState) -> list[dict[str, str]]:
    """Return the listable source files under ``root``, each with its kind.

    ``kind`` is ``"workspace"`` for a file that can be loaded on its own and
    ``"fragment"`` for one that only exists to be ``!include``-ed. Fragments
    are listed because they are valid *edit* targets even though they are
    not loadable — hiding them made them unreachable from the UI.

    Cached on ``state`` — not in a module global, so two apps over one root
    cannot see each other's answer.

    The cache is deliberately stat-based, which shares the granularity
    caveat spelled out on :func:`fingerprint_of`: a content change that lands
    within the same mtime tick *and* keeps the byte count identical is not
    noticed. The consequence is a file missing from, or lingering in, the
    picker until its next change — never wrong content, and never data loss.
    """
    cached = state.discovery
    if cached is not None and cached.is_current():
        return list(cached.entries)

    discovery = walk_source_files(root, cached)
    state.discovery = discovery
    return list(discovery.entries)


def _require_listable(state: AppState, rel: str) -> Path:
    """Resolve a path that the file listing would actually show.

    The rule for destructive routes: **if you cannot see it, you cannot
    delete or rename it.** That rules out layout sidecars, unsupported
    suffixes and anything outside the root in one check, rather than
    leaving each route to remember three of them.
    """
    target = safe_resolve(state.root, rel)
    if not target.is_file():
        raise HTTPException(status_code=404, detail=f"No such file: {rel}")
    if kind_of(target) is None:
        raise HTTPException(
            status_code=400,
            detail=f"{rel} is not a listed source file",
        )
    return target


def _refuse_if_loaded(state: AppState, target: Path, verb: str) -> None:
    """Refuse to move or remove the workspace the server has open.

    ``state.current_path`` would be left pointing at a file that is gone,
    and every subsequent reload would fail against it. Loading something
    else first is one click and leaves no broken state.
    """
    if state.current_path is not None and target == state.current_path:
        raise HTTPException(
            status_code=409,
            detail=f"Cannot {verb} the loaded workspace; load another file first",
        )


def _layout_shared(source: Path) -> bool:
    """Whether another workspace beside ``source`` uses its layout file.

    A layout file is named by the source's stem, so ``shop.dsl`` and
    ``shop.json`` have one between them. ``source`` itself need not exist.
    """
    return any(
        kind_of(sibling) == "workspace"
        for suffix in SOURCE_SUFFIXES
        if (sibling := source.with_suffix(suffix)) != source and sibling.is_file()
    )


@router.get("/api/files")
def list_files(state: AppState = Depends(get_state)) -> list[dict[str, str]]:
    """List the source files under the root, each with its kind.

    Both kinds are returned: a ``workspace`` can be loaded, a
    ``fragment`` can only be edited. The client decides what to do with
    each — the server's job is to stop pretending fragments are not
    there.
    """
    return _iter_source_files(state.root, state)


@router.post("/api/load")
@locked
def load(body: LoadRequest, state: AppState = Depends(get_state)) -> dict[str, Any]:
    """Load the workspace at the given relative path."""
    path = safe_resolve(state.root, body.path)
    try:
        workspace = load_workspace(path)
    except WorkspaceLoadError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    state.workspace = workspace
    state.current_path = path
    drop_model_caches(state)
    begin_watching(state, path)
    apply_saved_layout(state)
    language = detect_language(path)
    return {
        "path": relative_or_name(path, state.root),
        "name": workspace.name,
        # What the workspace was read from (PP-286); additive.
        "format": language.name if language is not None else None,
        # The source's own capability (PP-290), apart from Viewer mode:
        # a source that locks itself is arranged, not edited.
        **editability(path),
        "views": react_flow.views_index(workspace),
    }


@router.get("/api/status")
@locked
def status(state: AppState = Depends(get_state)) -> dict[str, Any]:
    """Live-reload heartbeat: reload the workspace if its files changed.

    Returns the loaded path, a ``generation`` counter that increments on
    every successful reload (clients refetch when it changes), and the
    parse error of the last failed reload, if any — the previous good
    workspace stays served in that case.
    """
    if state.workspace is None or state.current_path is None:
        return {"path": None, "generation": state.generation, "error": None}
    if watch_token_of(state.watch_files) != state.watch_token:
        reload_now(state)
    return {
        # A name alone when the workspace is a link to a file elsewhere.
        "path": relative_or_name(state.current_path, state.root),
        "generation": state.generation,
        # Changes when the model check would (PP-282): a reload, or an
        # edit to the schema or lint configuration, which are not
        # watched as sources. The client refetches /api/checks then.
        "checks": checks_token_of(state),
        "error": state.load_error or None,
        **editability(state.current_path),
        # Constructs the parser understood but skipped. Always been in
        # the model and never surfaced here, so even Viewer showed a
        # clean diagram for a workspace it had quietly dropped parts of.
        "diagnostics": [
            client_diagnostic(state.root, d)
            for d in (state.workspace.diagnostics if state.workspace else [])
        ],
    }


@router.get("/api/file")
def get_file(path: str, state: AppState = Depends(get_state)) -> dict[str, Any]:
    """Read one source file under the root, loaded or not.

    ``GET /api/source`` serves the *loaded* workspace's files, which
    left reading as the only asymmetric operation: ``PUT /api/source``
    and ``POST /api/check`` both already take any path under the root,
    so a fragment belonging to some other workspace could be written
    and checked but never opened. This closes that.

    A read, so Viewer serves it too — the guarantee Viewer makes is
    about writes.
    """
    target = safe_resolve(state.root, path)
    if not target.is_file():
        raise HTTPException(status_code=404, detail=f"No such file: {path}")
    try:
        content, editable = read_source(target)
    except OSError as exc:
        raise HTTPException(
            status_code=404, detail=f"Cannot read {path}: {exc}"
        ) from exc
    return {
        "path": target.relative_to(state.root).as_posix(),
        "content": content,
        "fingerprint": fingerprint_of(target),
        # As `/api/source` says it, so the editor offers no save that
        # would be refused.
        "editable": editable and lock_reason(target, content) is None,
    }


@router.post("/api/folder")
def create_folder(
    body: FolderRequest, state: AppState = Depends(require_writable)
) -> dict[str, str]:
    """Create an empty folder under the root.

    Creating a *file* needs no route of its own: ``PUT /api/source``
    with a null fingerprint asserts the file does not exist and makes
    its parent directories on the way. Only an empty folder — one with
    nothing to write into it yet — has nowhere else to come from.
    """
    target = safe_resolve_dir(state.root, body.path)
    if target.exists():
        raise HTTPException(status_code=409, detail=f"{body.path} already exists")
    try:
        target.mkdir(parents=True)
    except OSError as exc:
        raise HTTPException(
            status_code=400, detail=f"Cannot create {body.path}: {exc}"
        ) from exc
    return {"path": target.relative_to(state.root).as_posix()}


@router.post("/api/rename")
@locked
def rename_source(
    body: RenameRequest, state: AppState = Depends(require_writable)
) -> dict[str, str]:
    """Rename or move a listed source file.

    **Never clobbers.** An existing destination is a conflict, not an
    overwrite — the one-keystroke typo that silently destroys another
    file is exactly what a rename route must not allow.

    Renaming a fragment the loaded workspace ``!include``s leaves that
    include dangling, and the next reload reports it. That is the
    project's fail-soft contract rather than an oversight: the DSL text
    is the user's, and rewriting their `!include` lines to match is the
    model-to-DSL generation Principle 1 rules out.
    """
    source = _require_listable(state, body.path)
    _refuse_if_loaded(state, source, "rename")
    target = safe_resolve(state.root, body.to)
    if is_layout_file(target):
        raise HTTPException(
            status_code=400, detail=f"{body.to} is the name of a layout file"
        )
    if target.exists():
        raise HTTPException(status_code=409, detail=f"{body.to} already exists")
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        source.rename(target)
    except OSError as exc:
        raise HTTPException(
            status_code=400, detail=f"Cannot rename {body.path}: {exc}"
        ) from exc
    # Carry the layout across with the file. Losing an arrangement
    # because a file was renamed is a bad surprise, and the sidecar is
    # keyed by filename with nothing inside it that knows better.
    old_sidecar = layout_sidecar.sidecar_path(source)
    new_sidecar = layout_sidecar.sidecar_path(target)
    if old_sidecar.is_file() and not new_sidecar.exists():
        if _layout_shared(source):
            # `shop.dsl` and `shop.json` have one layout file between
            # them (PP-346), so the one that stays keeps it.
            shutil.copyfile(old_sidecar, new_sidecar)
        else:
            old_sidecar.rename(new_sidecar)
    after_tree_change(state, source)
    return {
        "path": target.relative_to(state.root).as_posix(),
        "from": body.path,
    }


@router.delete("/api/file")
@locked
def delete_source(
    path: str, state: AppState = Depends(require_writable)
) -> dict[str, str]:
    """Delete one listed source file.

    Only a file the listing shows: not a layout sidecar, not an
    unsupported suffix, not anything outside the root. If you cannot
    see it you cannot delete it, which keeps the blast radius equal to
    what the tree offered.

    Directories are not deleted here, and never recursively — see
    ``DELETE /api/folder``.
    """
    target = _require_listable(state, path)
    _refuse_if_loaded(state, target, "delete")
    try:
        target.unlink()
    except OSError as exc:
        raise HTTPException(
            status_code=400, detail=f"Cannot delete {path}: {exc}"
        ) from exc
    # Derived per-user state for a file that no longer exists. Left
    # behind it would silently attach itself to any future file of the
    # same name. Unless another workspace is arranged by it (PP-346).
    if not _layout_shared(target):
        layout_sidecar.sidecar_path(target).unlink(missing_ok=True)
    after_tree_change(state, target)
    return {"deleted": path}


@router.delete("/api/folder")
def delete_folder(
    path: str, state: AppState = Depends(require_writable)
) -> dict[str, str]:
    """Remove an empty folder.

    Empty only. A recursive delete is the one operation here that could
    destroy work the user never named, and nothing in the UI needs it.
    """
    target = safe_resolve_dir(state.root, path)
    if not target.is_dir():
        raise HTTPException(status_code=404, detail=f"No such folder: {path}")
    if any(target.iterdir()):
        raise HTTPException(
            status_code=409,
            detail=f"{path} is not empty; delete its contents first",
        )
    target.rmdir()
    return {"deleted": path}


@router.get("/api/templates")
def list_starter_templates() -> list[dict[str, str]]:
    """List the starter workspaces shipped with the package, in each language.

    A read, and not gated: knowing what exists is harmless, and Viewer
    is stopped at the write it would need to use one.
    """
    return [
        {
            "name": template.name,
            "summary": template.summary,
            "format": format_name,
            "suffix": suffix,
        }
        for format_name, suffix in templates.SUFFIXES.items()
        for template in templates.list_templates(format_name)
    ]


@router.get("/api/templates/{name}")
def read_starter_template(
    name: str,
    workspace: str | None = None,
    format: str = templates.DEFAULT_FORMAT,
) -> dict[str, str]:
    """Render one starter workspace, optionally renamed.

    Rendering stays here rather than in the client so the name
    substitution has exactly one implementation — the one ``c4 new``
    already uses. The client writes the result through
    ``PUT /api/source``, which is why creating a workspace needs no
    writable route of its own and inherits the 409-on-clobber and the
    Viewer guard for free.
    """
    try:
        content = templates.render(name, workspace, format)
    except templates.TemplateError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return {"name": name, "content": content}
