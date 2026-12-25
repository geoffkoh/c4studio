"""Loading the workspace again when a file it was built from changes."""

from __future__ import annotations

from pathlib import Path

from c4studio import layout_sidecar
from c4studio.graph.view_graph import (
    apply_positions,
    apply_sizes,
)
from c4studio.sources import (
    WorkspaceLoadError,
    load_workspace,
    watched_files,
)
from c4studio.webapp.state import AppState, drop_model_caches, forget_sources


def watch_token_of(files: list[Path]) -> str:
    """Fingerprint of the given files' mtimes and sizes, for change detection.

    The size as well, because two writes can share an mtime where the clock
    is coarse, as on Windows.
    """
    parts: list[str] = []
    for file in files:
        try:
            stat = file.stat()
            parts.append(f"{file}:{stat.st_mtime_ns}:{stat.st_size}")
        except OSError:
            parts.append(f"{file}:missing")
    return "|".join(parts)


def begin_watching(state: AppState, path: Path) -> None:
    """Point live-reload watching at ``path`` and its include fragments."""
    state.watch_files = watched_files(path)
    state.watch_token = watch_token_of(state.watch_files)
    state.load_error = ""
    forget_sources(state)


def reload_now(state: AppState) -> None:
    """Re-parse the loaded source, keeping the last good workspace on failure.

    The watch token is claimed *before* the attempt, so a source that does
    not parse is not re-parsed on every poll until it changes again.

    On failure the watched file list is still refreshed. Without that, a
    root that fails to parse keeps watching the files it referenced when it
    last parsed — so adding ``!include model/new.dsl`` before ``new.dsl``
    exists means nothing ever starts watching ``new.dsl``, and creating it
    reloads nothing. Rare with an external editor, which touches the root
    on save anyway; the normal order in an in-app editor.

    Called from the ``/api/status`` heartbeat and, once editing lands, from
    the save path — one reload implementation, not two.
    """
    if state.workspace is None or state.current_path is None:
        return
    watched = state.watch_files
    claimed = state.watch_token = watch_token_of(watched)
    try:
        workspace = load_workspace(state.current_path)
    except WorkspaceLoadError as exc:
        state.load_error = str(exc)
        state.watch_files = watched_files(state.current_path)
        state.watch_token = watch_token_of(state.watch_files)
        return
    state.workspace = workspace
    drop_model_caches(state)
    begin_watching(state, state.current_path)
    if watch_token_of(watched) != claimed:
        # Written again while it was being read, so what was read may be the
        # older text. Matching no token makes the next poll read it again.
        state.watch_token = ""
    apply_saved_layout(state)
    state.generation += 1


def after_tree_change(state: AppState, target: Path) -> None:
    """Re-read the workspace when a file it depends on moved or vanished.

    The C1 discovery cache needs no invalidation here: creating, renaming
    or removing anything changes a directory's mtime, which is exactly
    what its stat revalidation already checks.

    A fragment the loaded workspace includes is a different matter — the
    reload happens now so the parse error surfaces immediately rather than
    up to two seconds later, the same reasoning ``PUT /api/source`` uses.
    """
    forget_sources(state)
    if state.current_path is not None and target in state.watch_files:
        reload_now(state)


def apply_saved_layout(state: AppState) -> None:
    """Apply sidecar positions onto the loaded workspace's views."""
    if state.workspace is None or state.current_path is None:
        return
    # Waypoints stay on the state: they are keyed by edge id, and synthesised
    # deployment/dynamic edges have no RelationshipView to hold them.
    state.waypoints = layout_sidecar.read_waypoints(state.current_path)
    state.labels = layout_sidecar.read_labels(state.current_path)
    state.routing = layout_sidecar.read_routing(state.current_path)
    state.sides = layout_sidecar.read_sides(state.current_path)
    state.line_styles = layout_sidecar.read_line_styles(state.current_path)
    state.expanded = layout_sidecar.read_ids(state.current_path, "expanded")
    state.collapsed = layout_sidecar.read_ids(state.current_path, "collapsed")
    state.chrome = layout_sidecar.read_chrome(state.current_path)
    saved = layout_sidecar.read_positions(state.current_path)
    if not saved:
        return
    views_by_key = {view.key: view for view in state.workspace.views}
    for key, positions in saved.items():
        view = views_by_key.get(key)
        if view is None:
            continue
        apply_positions(
            view,
            {eid: (g[0], g[1]) for eid, g in positions.items()},
        )
        apply_sizes(
            view,
            {eid: (g[2], g[3]) for eid, g in positions.items() if len(g) == 4},
        )
