"""What the server holds between requests, and what a route may ask of it."""

from __future__ import annotations

import functools
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from fastapi import Depends, HTTPException, Request

from c4studio.models import View, Workspace
from c4studio.webapp import assistant as assistant_module
from c4studio.webapp.discovery import Discovery


@dataclass(frozen=True)
class AppConfig:
    """Immutable per-app configuration, fixed at startup.

    Held on :class:`AppState` rather than in a module global so tests can
    build independent apps, and so every route keeps its single
    ``Depends(get_state)``.

    Attributes:
        read_only: Serve in Viewer mode — DSL cannot be written. Layout
            and expansion state still persist: you cannot change the
            model, but you can arrange the view, and the sidecar holding
            that arrangement is gitignored per-user UI state either way.
        assistant: Enable the assistant. **Off by default**, because it is
            the one feature that sends the workspace off this machine.
        dynamic_perspectives: Let the server read a perspective's ``url``
            for its live value. **Off by default**: unlike the assistant,
            the addresses come from the workspace file, so opening
            someone else's model must not make this machine call their
            hosts.
    """

    read_only: bool = False
    assistant: bool = False
    dynamic_perspectives: bool = False


#: A cached graph: the view's key, then the ids expanded and collapsed.
GraphKey = tuple[str, tuple[str, ...], tuple[str, ...]]


@dataclass
class AppState:
    """Mutable server state, stored on ``app.state``.

    Attributes:
        config: Immutable startup configuration (see :class:`AppConfig`).
        root: The directory sources are browsed and resolved within.
        current_path: The absolute path of the currently loaded source, if any.
        workspace: The currently loaded workspace, if any.
        diagrams: Per-view-key cache of computed React Flow graph data.
        watch_files: Source files (root + !include targets) to watch.
        watch_token: mtime fingerprint of watch_files at last (re)load.
        generation: Bumped on every successful live reload so clients know
            to refetch.
        load_error: Parse error from the last failed live reload, if any.
        source_cache: Cached /api/source payload; cleared on (re)load.
        workspace_cache: Cached ``dataclasses.asdict`` of the workspace,
            dropped wherever ``diagrams`` is.
        discovery: Cached /api/files walk, revalidated by stat rather than
            invalidated by an event — the tree changes underneath this
            server, so there is nothing to hook.
        waypoints: Relationship bend points from the layout sidecar, as
            ``{view_key: {edge_id: [[x, y], ...]}}``. Held here rather than
            on the workspace because deployment and dynamic views synthesise
            edges that have no RelationshipView to hang vertices on.
        labels: Dragged edge-label offsets, as
            ``{view_key: {edge_id: [dx, dy]}}``, relative to where the label
            would otherwise sit. Held here for the same reason as waypoints,
            and additionally because Structurizr has no per-view label
            position to store it in — upstream places labels with the
            ``position`` relationship style (0-100 along the line), so a
            free 2-D offset is ours alone and belongs in per-user UI state.
    """

    root: Path
    config: AppConfig = field(default_factory=AppConfig)
    current_path: Path | None = None
    workspace: Workspace | None = None
    diagrams: dict[GraphKey, dict[str, Any]] = field(default_factory=dict)
    watch_files: list[Path] = field(default_factory=list)
    watch_token: str = ""
    generation: int = 0
    load_error: str = ""
    source_cache: dict[str, Any] | None = None
    workspace_cache: dict[str, Any] | None = None
    discovery: Discovery | None = None
    waypoints: dict[str, dict[str, list[list[int]]]] = field(default_factory=dict)
    labels: dict[str, dict[str, list[int]]] = field(default_factory=dict)
    # Edges re-routed orthogonally by dragging a segment (PP-196), or keeping
    # ELK's route (PP-278), from the sidecar's `routing` section:
    # ``{view_key: {edge_id: "orthogonal" | "elk"}}``. Their `waypoints` are
    # then the corners of that route.
    routing: dict[str, dict[str, str]] = field(default_factory=dict)
    # Pinned sides of re-routed edges (PP-201), from the sidecar's `sides`
    # section: ``{view_key: {edge_id: {"source"|"target": side}}}``.
    sides: dict[str, dict[str, dict[str, str]]] = field(default_factory=dict)
    # Each view's line style (PP-222), from the sidecar's `lineStyle`
    # section: ``{view_key: "smoothstep"}``.
    line_styles: dict[str, str] = field(default_factory=dict)
    # Assistant conversations (PP-301), in memory only: cleared by the
    # person or by stopping the server, never written to disk.
    chats: dict[str, assistant_module.Conversation] = field(default_factory=dict)
    # Per-view UI state from the sidecar's `expanded`/`collapsed` sections:
    # element ids expanded in place and group node ids collapsed, as
    # ``{view_key: [id, ...]}``. Applied when a graph request names neither.
    expanded: dict[str, list[str]] = field(default_factory=dict)
    collapsed: dict[str, list[str]] = field(default_factory=dict)
    # Dragged diagram-chrome positions (title, legend) from the sidecar's
    # `chrome` section, as ``{view_key: {"title"|"legend": [x, y]}}``.
    # Absent chrome keeps its computed placement.
    chrome: dict[str, dict[str, list[int]]] = field(default_factory=dict)
    # The last model check (PP-282): its token (see `checks_token_of`) and the
    # response, so the heartbeat can say when it changed and `/api/checks`
    # runs lint once per change rather than once per request.
    checks_cache: tuple[str, dict[str, Any]] | None = None
    # Moves on whenever something derived from the workspace is forgotten, so
    # an answer computed from the old one is returned but not kept (PP-347).
    epoch: int = 0
    # Guards ``diagrams``, whose order is its recency.
    cache_lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    # Held while the loaded workspace or its layout file is read, changed
    # and written back. Routes run in a thread pool, and two of them doing
    # that at once would each lose what the other wrote (PP-345).
    lock: threading.RLock = field(default_factory=threading.RLock, repr=False)


def locked[**P, R](route: Callable[P, R]) -> Callable[P, R]:
    """Run a route while holding its :class:`AppState`'s lock.

    For every route that changes the loaded workspace or its layout file.
    ``wraps`` keeps the signature, which is what FastAPI reads.
    """

    @functools.wraps(route)
    def held(*args: P.args, **kwargs: P.kwargs) -> R:
        state = kwargs["state"]
        assert isinstance(state, AppState)
        with state.lock:
            return route(*args, **kwargs)

    return held


def get_state(request: Request) -> AppState:
    """Return the :class:`AppState` attached to the running app."""
    state: AppState = request.app.state.app_state
    return state


def require_workspace(state: AppState) -> Workspace:
    """Return the loaded workspace or raise 409 if none is loaded."""
    if state.workspace is None:
        raise HTTPException(status_code=409, detail="No workspace loaded")
    return state.workspace


def require_assistant(state: AppState = Depends(get_state)) -> AppState:
    """Return the state, or 403 when the assistant was not enabled.

    A dependency for the same reason :func:`require_writable` is one: the
    route cannot forget it, and it shows up in the generated OpenAPI. The
    guarantee has to hold against a crafted request, not just against a
    hidden button — this is the feature that leaves the machine.
    """
    if not state.config.assistant:
        raise HTTPException(
            status_code=403,
            detail=(
                "The assistant is off. Start the server with --assistant to "
                "enable it; it is the one feature that sends your workspace "
                "to an external API."
            ),
        )
    # What `/api/capabilities` and the CLI both say of Viewer mode.
    return require_writable(state)


def require_writable(state: AppState = Depends(get_state)) -> AppState:
    """Return the state, or raise 403 when serving in Viewer mode.

    A dependency rather than a call inside each route body: a route that
    writes cannot forget to depend on it the way it could forget a call,
    and the requirement shows up in the generated OpenAPI.
    """
    if state.config.read_only:
        raise HTTPException(
            status_code=403,
            detail="Server is running in viewer (read-only) mode",
        )
    return state


def find_view(workspace: Workspace, key: str) -> View:
    """Return the view with ``key`` or raise 404."""
    for view in workspace.views:
        if view.key == key:
            return view
    raise HTTPException(status_code=404, detail=f"Unknown view key: {key}")


# Most graph payloads this many back. The cache key carries the expand and
# collapse sets, so the key space is 2**(expandable elements) *per view* —
# not merely unbounded but exponentially so, and reachable by clicking
# around. At the ~5 KB mean payload measured on samples/structurizr/complete/hedge-fund this cap
# is well under a megabyte; the cost of a miss is one graph rebuild.
MAX_CACHED_GRAPHS = 64


def drop_model_caches(state: AppState) -> None:
    """Forget everything derived from the workspace currently loaded.

    One function so a future cache cannot be added to the state and
    forgotten at one of the several places a reload happens.
    """
    with state.cache_lock:
        state.epoch += 1
        state.diagrams.clear()
    state.workspace_cache = None
    state.checks_cache = None


def forget_sources(state: AppState) -> None:
    """Forget the ``/api/source`` payload, and one still being computed."""
    with state.cache_lock:
        state.epoch += 1
    state.source_cache = None


def cache_graph(
    state: AppState, key: GraphKey, data: dict[str, Any], epoch: int
) -> dict[str, Any]:
    """Store a graph payload, evicting the least recently used beyond the cap.

    Plain-dict LRU: insertion order is the recency order, so re-inserting on
    a hit moves an entry to the back and eviction pops from the front.

    ``epoch`` is the state's when the computation began. If it has moved on
    since, the workspace or the view's layout changed underneath, and
    keeping the answer would serve the old model until the next change.
    """
    with state.cache_lock:
        if epoch == state.epoch:
            state.diagrams.pop(key, None)
            state.diagrams[key] = data
            while len(state.diagrams) > MAX_CACHED_GRAPHS:
                state.diagrams.pop(next(iter(state.diagrams)))
    return data


def cached_graph(state: AppState, key: GraphKey) -> dict[str, Any] | None:
    """Return a cached payload, marking it most recently used."""
    with state.cache_lock:
        data = state.diagrams.pop(key, None)
        if data is not None:
            state.diagrams[key] = data
        return data


def invalidate_view_cache(state: AppState, key: str) -> None:
    """Drop what a change to one view's layout invalidates.

    The workspace payload goes too, which is not obvious: saving or
    resetting a layout calls ``apply_positions``/``apply_sizes``, and
    those mutate the view **in place**. The model the memoised
    ``asdict`` was taken from is therefore no longer the model, so
    keeping it would serve coordinates that have been overwritten.
    """
    with state.cache_lock:
        state.epoch += 1
        for cached in [k for k in state.diagrams if k[0] == key]:
            state.diagrams.pop(cached)
    state.workspace_cache = None
