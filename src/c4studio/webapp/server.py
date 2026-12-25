"""FastAPI application factory and JSON API for the React web app.

The API is intentionally thin: it browses Structurizr sources under a root
directory, loads a selected workspace into :class:`AppState`, and serves
view metadata plus React Flow graph data. All mutable state lives on
``app.state`` (via dependency injection) so there are no module-level
globals.
"""

from __future__ import annotations

import base64
import binascii
import dataclasses
import functools
import hashlib
import importlib.metadata
import importlib.resources
import json
import os
import shutil
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, Any, Literal
from urllib.parse import urlsplit

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.datastructures import Headers
from starlette.types import ASGIApp, Receive, Scope, Send

from c4studio import bundled_icons, templates
from c4studio.atomic import atomic_write
from c4studio.calm import (
    READ_ONLY_KEY,
    THEME_KEY,
    calm_locked,
    read_calm,
    theme_edit,
    theme_references,
)
from c4studio.diagnostics import Diagnostic, Severity
from c4studio.graph.view_graph import (
    WORKSPACE_ICON_TAG,
    apply_positions,
    apply_sizes,
    workspace_icon,
)
from c4studio.icon_library import ICON_FOLDER, IMAGE_SUFFIXES
from c4studio.icon_library import scan as scan_icons
from c4studio.icons import (
    MAX_ICON_BYTES,
    file_data_uri,
    file_paints_in_current_color,
    image_size,
)
from c4studio.impact import analyse as analyse_impact
from c4studio.impact import family as impact_family
from c4studio.impact import to_dict as impact_to_dict
from c4studio.layout_sidecar import (
    LINE_STYLES as _LINE_STYLES,
)
from c4studio.layout_sidecar import (
    ROUTING_MODES as _ROUTING_MODES,
)
from c4studio.layout_sidecar import (
    SNAPSHOT_SECTIONS as _SNAPSHOT_SECTIONS,
)
from c4studio.layout_sidecar import (
    attach_labels as _attach_labels,
)
from c4studio.layout_sidecar import (
    attach_routing as _attach_routing,
)
from c4studio.layout_sidecar import (
    attach_sides as _attach_sides,
)
from c4studio.layout_sidecar import (
    attach_waypoints as _attach_waypoints,
)
from c4studio.layout_sidecar import (
    clean_sides as _clean_sides,
)
from c4studio.layout_sidecar import (
    read_chrome as _read_layout_chrome,
)
from c4studio.layout_sidecar import (
    read_document as _read_layout_document,
)
from c4studio.layout_sidecar import (
    read_ids as _read_layout_ids,
)
from c4studio.layout_sidecar import (
    read_labels as _read_layout_labels,
)
from c4studio.layout_sidecar import (
    read_line_styles as _read_layout_line_styles,
)
from c4studio.layout_sidecar import (
    read_positions as _read_layout_sidecar,
)
from c4studio.layout_sidecar import (
    read_routing as _read_layout_routing,
)
from c4studio.layout_sidecar import (
    read_sides as _read_layout_sides,
)
from c4studio.layout_sidecar import (
    read_snapshots as _read_layout_snapshots,
)
from c4studio.layout_sidecar import (
    read_waypoints as _read_layout_waypoints,
)
from c4studio.layout_sidecar import (
    sidecar_path as _layout_sidecar,
)
from c4studio.layout_sidecar import (
    write_document as _write_layout_sidecar,
)
from c4studio.lint import LintConfig
from c4studio.lint import lint as run_lint
from c4studio.lint import load_config as load_lint_config
from c4studio.lint_schema import SchemaError, load_schema, schema_path
from c4studio.logo_library import BRAND_FOLDER, LogoCopyError, plan_copy
from c4studio.logo_library import scan as scan_logos
from c4studio.models import View, Workspace
from c4studio.models.enums import ColorScheme
from c4studio.parser.dsl import ParseError, parse_dsl
from c4studio.parser.json_parser import parse_json
from c4studio.parser.locations import element_locations, style_locations
from c4studio.render import renderer_script
from c4studio.sources import (
    SOURCE_SUFFIXES,
    SourceFormat,
    WorkspaceLoadError,
    classify,
    detect_format,
    is_layout_file,
    json_format,
    load_workspace,
    watched_files,
)
from c4studio.style_edit import (
    StyleEditError,
    add_element_tag,
    add_rule,
    element_tag_counts,
    is_own_tag,
    own_tag_name,
    relationship_tag_counts,
    set_rule_property,
)
from c4studio.webapp import assistant as assistant_module
from c4studio.webapp import graph, model_graph
from c4studio.webapp.perspectives import refresh_values

_SOURCE_SUFFIXES = SOURCE_SUFFIXES
# Most graph payloads this many back. The cache key carries the expand and
# collapse sets, so the key space is 2**(expandable elements) *per view* —
# not merely unbounded but exponentially so, and reachable by clicking
# around. At the ~5 KB mean payload measured on samples/structurizr/hedge_fund this cap
# is well under a megabyte; the cost of a miss is one graph rebuild.
_MAX_CACHED_GRAPHS = 64
_SKIP_DIRS = frozenset({"node_modules", ".venv", "__pycache__"})
_MAX_DEPTH = 5


@dataclass(frozen=True)
class AppConfig:
    """Immutable per-app configuration, fixed at startup.

    Held on :class:`AppState` rather than in a module global so tests can
    build independent apps, and so every route keeps its single
    ``Depends(_get_state)``.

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
    discovery: _Discovery | None = None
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
    # The last model check (PP-282): its token (see `_checks_token`) and the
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


def _locked[**P, R](route: Callable[P, R]) -> Callable[P, R]:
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


class LoadRequest(BaseModel):
    """Body for ``POST /api/load``."""

    path: str


class LayoutRequest(BaseModel):
    """Body for ``POST /api/views/{key}/layout``."""

    positions: dict[str, tuple[int, int]]
    # Boundary and resized element dimensions, persisted alongside positions.
    sizes: dict[str, tuple[int, int]] = {}
    # Relationship bend points, keyed by edge id. An edge present with an
    # empty list has had its waypoints cleared.
    waypoints: dict[str, list[tuple[int, int]]] = {}
    # Dragged label offsets, keyed by edge id. An edge present with a zero
    # offset has been dragged back to its default place.
    labels: dict[str, tuple[int, int]] = {}
    # Edges re-routed orthogonally (PP-196) or keeping ELK's route (PP-278),
    # keyed by edge id. The whole view's map is sent on every save, so an
    # edge absent here is not re-routed (any other mode string is ignored).
    routing: dict[str, str] = {}
    # Sides a re-routed edge's ends are pinned to (PP-201), keyed by edge
    # id: ``{"source": "top", "target": "left"}``, either end optional.
    # Sent whole, like routing; only re-routed edges keep their pins.
    sides: dict[str, dict[str, str]] = {}
    # Dragged diagram-chrome positions ("title", "legend"), absolute flow
    # coordinates. Only chrome the user actually moved is sent; anything
    # absent returns to its computed placement.
    chrome: dict[str, tuple[int, int]] = {}


class CheckRequest(BaseModel):
    """Body for ``POST /api/check``."""

    # Root-relative path the buffer belongs to.
    path: str
    # The buffer's current text, saved or not.
    content: str
    # Which file to parse as the workspace root. Normally inferred: a
    # buffer that is part of the loaded workspace is checked in its
    # context, anything else on its own.
    root: str | None = None


class StyleEditRequest(BaseModel):
    """Body for ``POST /api/style`` (PP-231).

    Exactly one of ``tag`` (every element or line carrying it) and
    ``element`` (that element alone) names what to recolour.
    """

    kind: str
    property: str
    # ``None`` removes the property from the rule, back to what it inherits.
    value: str | None = None
    tag: str | None = None
    element: str | None = None
    # The editor's unsaved text by path: the edit is made to what the user
    # is looking at, not to the file underneath their changes.
    buffers: dict[str, str] = {}


class LogoCopyRequest(BaseModel):
    """Body for ``POST /api/logos/copy`` (PP-238): a file picked from the machine."""

    # The picked file's name; only its last part is used.
    name: str
    # Its bytes, base64: a logo is at most 256 KB, so JSON is no burden and
    # no multipart parser is needed.
    content: str
    # Say where it would go without writing it, for the confirmation.
    dry_run: bool = False


class BundledIconCopyRequest(BaseModel):
    """Body for ``POST /api/icons/bundled/copy`` (PP-239)."""

    pack: str
    name: str


class SaveSourceRequest(BaseModel):
    """Body for ``PUT /api/source``."""

    path: str
    content: str
    # The file as the client last saw it. ``None`` asserts the file does
    # not exist yet, which is how a new fragment is created — and what
    # makes an accidental create-over-existing a 409 rather than a clobber.
    fingerprint: str | None = None
    # Save anyway, discarding what is on disk. Set by the client only after
    # a person has seen the conflict and chosen.
    force: bool = False


class FolderRequest(BaseModel):
    """Body for ``POST /api/folder``."""

    path: str


class RenameRequest(BaseModel):
    """Body for ``POST /api/rename``."""

    # Both root-relative. `to` must not exist: rename never clobbers.
    path: str
    to: str


class ChatBuffer(BaseModel):
    """An unsaved editor buffer, sent in place of the file on disk."""

    path: str
    content: str


class ChatRequest(BaseModel):
    """Body for ``POST /api/assistant/chat``."""

    # Absent for the first message; the reply names the conversation.
    conversation_id: str | None = None
    # What the person said, in their words.
    message: str
    # Unsaved buffers, so the assistant sees what the person sees.
    buffers: list[ChatBuffer] = []
    # Where they are: the view on screen and the file in the editor.
    view: str | None = None
    editor_path: str | None = None


class ProposalDecision(BaseModel):
    """Body for ``POST /api/assistant/chat/{id}/proposals/{proposal_id}``."""

    decision: Literal["applied", "rejected"]


class SnapshotRequest(BaseModel):
    """Body for ``POST /api/views/{key}/layouts``."""

    # What the person called it. Leading/trailing space is not part of a
    # name, so "Review " and "Review" are the same layout.
    name: str
    # Replace a layout of the same name. Without it that is a 409, so a
    # typo cannot silently overwrite an arrangement someone kept.
    overwrite: bool = False


class SnapshotNameRequest(BaseModel):
    """Body naming one saved layout of a view.

    The name travels in the body rather than the path: a person may call a
    layout "Ops / on-call", and an encoded slash does not survive routing.
    """

    name: str


class LineStyleRequest(BaseModel):
    """Body for ``PUT /api/views/{key}/line-style``."""

    # "bezier", "straight", "step" or "smoothstep"; null forgets the view's
    # choice, so it is drawn in the viewer's own default again.
    style: str | None = None


class ExpansionRequest(BaseModel):
    """Body for ``POST /api/views/{key}/expansion``."""

    # Element ids expanded in place, and group node ids collapsed. Both are
    # complete lists for the view; empty means none.
    expanded: list[str] = []
    collapsed: list[str] = []


def _version() -> str:
    """The installed distribution version, or ``"unknown"`` from a checkout."""
    try:
        return importlib.metadata.version("c4studio")
    except importlib.metadata.PackageNotFoundError:  # pragma: no cover - source tree
        return "unknown"


def _get_state(request: Request) -> AppState:
    """Return the :class:`AppState` attached to the running app."""
    state: AppState = request.app.state.app_state
    return state


def _require_workspace(state: AppState) -> Workspace:
    """Return the loaded workspace or raise 409 if none is loaded."""
    if state.workspace is None:
        raise HTTPException(status_code=409, detail="No workspace loaded")
    return state.workspace


#: Assistant conversations kept in memory at once (PP-301).
_MAX_CHATS = 8


def _require_assistant(state: AppState = Depends(_get_state)) -> AppState:
    """Return the state, or 403 when the assistant was not enabled.

    A dependency for the same reason :func:`_require_writable` is one: the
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
    return _require_writable(state)


def _require_writable(state: AppState = Depends(_get_state)) -> AppState:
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


def _relative_or_name(path: Path, root: Path) -> str:
    """``path`` relative to ``root`` for the client, or its name if outside."""
    try:
        return path.relative_to(root).as_posix() or "."
    except ValueError:
        return path.name


def _safe_resolve(root: Path, rel: str) -> Path:
    """Resolve ``rel`` under ``root``, rejecting traversal and bad suffixes.

    Args:
        root: The directory that resolved paths must stay within.
        rel: A relative path supplied by the client.

    Returns:
        The resolved absolute path.

    Raises:
        HTTPException: 400 if the path escapes ``root`` or has an unsupported
            suffix.
    """
    candidate = (root / rel).resolve()
    if not candidate.is_relative_to(root):
        raise HTTPException(status_code=400, detail="Path escapes the root directory")
    if candidate.suffix.lower() not in _SOURCE_SUFFIXES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {candidate.suffix or '(none)'}",
        )
    return candidate


def _icon_for_rule(root: Path, value: str, rule_file: str) -> str:
    """An icon the card picked, as the rule's file must spell it (PP-233).

    The picker names files relative to ``root``; the DSL resolves ``icon``
    against the file the rule is written in, which may be a fragment in
    another folder. A URL stands as it is.

    Raises:
        HTTPException: 422 for a path outside ``root``, or one that is not
            an image file.
    """
    if value.startswith(("http://", "https://", "data:")):
        return value
    path = (root / value).resolve()
    if not path.is_relative_to(root):
        raise HTTPException(status_code=422, detail="The icon is outside the workspace")
    if path.suffix.lower() not in IMAGE_SUFFIXES or not path.is_file():
        raise HTTPException(status_code=422, detail=f"No image file {value!r}")
    rule_dir = (root / rule_file).resolve().parent
    return Path(os.path.relpath(path, rule_dir)).as_posix()


def _safe_resolve_dir(root: Path, rel: str) -> Path:
    """Resolve a *directory* path under ``root``, rejecting traversal.

    :func:`_safe_resolve` insists on a source suffix, which a folder does
    not have. The traversal guard is the part that matters and is kept; the
    suffix allowlist is what is dropped, deliberately and only here.
    """
    candidate = (root / rel).resolve()
    if not candidate.is_relative_to(root):
        raise HTTPException(status_code=400, detail="Path escapes the root directory")
    if candidate == root:
        raise HTTPException(status_code=400, detail="Refusing to operate on the root")
    return candidate


def _require_listable(state: AppState, rel: str) -> Path:
    """Resolve a path that the file listing would actually show.

    The rule for destructive routes: **if you cannot see it, you cannot
    delete or rename it.** That rules out layout sidecars, unsupported
    suffixes and anything outside the root in one check, rather than
    leaving each route to remember three of them.
    """
    target = _safe_resolve(state.root, rel)
    if not target.is_file():
        raise HTTPException(status_code=404, detail=f"No such file: {rel}")
    if _classify(target) is None:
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
        _classify(sibling) == "workspace"
        for suffix in _SOURCE_SUFFIXES
        if (sibling := source.with_suffix(suffix)) != source and sibling.is_file()
    )


def _find_view(workspace: Workspace, key: str) -> View:
    """Return the view with ``key`` or raise 404."""
    for view in workspace.views:
        if view.key == key:
            return view
    raise HTTPException(status_code=404, detail=f"Unknown view key: {key}")


def _classify(path: Path) -> str | None:
    """What a source file is listed as; see :func:`c4studio.sources.classify`.

    ``workspace`` can be loaded, a DSL ``fragment`` and JSON ``data`` can
    only be edited, and ``None`` (a layout file) is not listed at all.
    """
    return classify(path)


def _signature(path: Path, *, with_size: bool) -> str:
    """Stat-based change token for one directory or file.

    A directory's mtime moves when an entry is added, removed or renamed in
    it, which is exactly what would change the walk's result. A file's mtime
    and size stand in for "might this still be a workspace root?".
    """
    try:
        info = path.stat()
    except OSError:
        return "missing"
    return f"{info.st_mtime_ns}:{info.st_size}" if with_size else str(info.st_mtime_ns)


@dataclass
class _Discovery:
    """A completed walk, plus everything its result depended on.

    Attributes:
        entries: The walk's answer — ``{"path", "kind", "format"}`` per
            listable source, ordered as the walk found them. ``format`` is
            the workspace format, empty for a fragment or data.
        directories: Every directory the walk descended into, with the
            signature it had at the time.
        candidates: Every file that was classified, with its signature and
            the answer (kind, format), so an unchanged file is never opened
            and read again.
    """

    entries: list[dict[str, str]]
    directories: dict[Path, str]
    candidates: dict[Path, tuple[str, str | None, str]]

    def is_current(self) -> bool:
        """Whether re-walking would reach the same answer.

        Any addition, removal or rename moves the mtime of the directory
        holding it, and any edit that could change a file's classification
        moves that file's mtime or size — so re-stat-ing what the walk
        depended on is enough. Stat is ~40x cheaper than the 8 KB reads it
        avoids.
        """
        return all(
            _signature(directory, with_size=False) == token
            for directory, token in self.directories.items()
        ) and all(
            _signature(file, with_size=True) == token
            for file, (token, _, _) in self.candidates.items()
        )


def _walk_source_files(root: Path, previous: _Discovery | None) -> _Discovery:
    """Walk ``root`` for loadable sources, reusing ``previous`` where valid.

    Recurses up to ``_MAX_DEPTH`` levels, skipping hidden directories and
    well-known noise directories (``node_modules``, ``.venv`` ...).

    A file whose signature is unchanged keeps the answer the previous walk
    computed for it, so the 8 KB read happens once per edit rather than once
    per request.
    """
    known = previous.candidates if previous else {}
    entries_found: list[dict[str, str]] = []
    directories: dict[Path, str] = {}
    candidates: dict[Path, tuple[str, str | None, str]] = {}

    def walk(directory: Path, depth: int) -> None:
        if depth > _MAX_DEPTH:
            return
        directories[directory] = _signature(directory, with_size=False)
        try:
            entries = sorted(directory.iterdir())
        except OSError:
            return
        for entry in entries:
            if entry.is_dir():
                if entry.name.startswith(".") or entry.name in _SKIP_DIRS:
                    continue
                walk(entry, depth + 1)
            elif entry.suffix.lower() in _SOURCE_SUFFIXES:
                token = _signature(entry, with_size=True)
                cached = known.get(entry)
                if cached and cached[0] == token:
                    _, kind, fmt = cached
                else:
                    kind = _classify(entry)
                    found = detect_format(entry) if kind == "workspace" else None
                    fmt = found.value if found is not None else ""
                candidates[entry] = (token, kind, fmt)
                if kind is not None:
                    entries_found.append(
                        {
                            "path": entry.relative_to(root).as_posix(),
                            "kind": kind,
                            "format": fmt,
                        }
                    )

    walk(root, 0)
    return _Discovery(
        entries=entries_found, directories=directories, candidates=candidates
    )


def _iter_source_files(root: Path, state: AppState) -> list[dict[str, str]]:
    """Return the listable source files under ``root``, each with its kind.

    ``kind`` is ``"workspace"`` for a file that can be loaded on its own and
    ``"fragment"`` for one that only exists to be ``!include``-ed. Fragments
    are listed because they are valid *edit* targets even though they are
    not loadable — hiding them made them unreachable from the UI.

    Cached on ``state`` — not in a module global, so two apps over one root
    cannot see each other's answer.

    The cache is deliberately stat-based, which shares the granularity
    caveat spelled out on :func:`_fingerprint`: a content change that lands
    within the same mtime tick *and* keeps the byte count identical is not
    noticed. The consequence is a file missing from, or lingering in, the
    picker until its next change — never wrong content, and never data loss.
    """
    cached = state.discovery
    if cached is not None and cached.is_current():
        return list(cached.entries)

    discovery = _walk_source_files(root, cached)
    state.discovery = discovery
    return list(discovery.entries)


def _drop_model_caches(state: AppState) -> None:
    """Forget everything derived from the workspace currently loaded.

    One function so a future cache cannot be added to the state and
    forgotten at one of the several places a reload happens.
    """
    with state.cache_lock:
        state.epoch += 1
        state.diagrams.clear()
    state.workspace_cache = None
    state.checks_cache = None


def _forget_sources(state: AppState) -> None:
    """Forget the ``/api/source`` payload, and one still being computed."""
    with state.cache_lock:
        state.epoch += 1
    state.source_cache = None


#: The lint configuration `c4 lint` reads beside a workspace.
_LINT_CONFIG = "c4studio.lint.json"


def _mtime(path: Path | None) -> str:
    if path is None:
        return "-"
    try:
        return str(path.stat().st_mtime_ns)
    except OSError:
        return "missing"


def _checks_token(state: AppState) -> str:
    """What the model check depends on, cheaply: the reload generation and
    the schema and lint configuration files, which are not DSL and so are
    not watched by the reload. Changes whenever the check would."""
    if state.workspace is None or state.current_path is None:
        return ""
    schema = schema_path(state.workspace, state.current_path)
    config = state.current_path.parent / _LINT_CONFIG
    return (
        f"{state.generation}:{state.current_path}:{schema}:{_mtime(schema)}:"
        f"{_mtime(config)}"
    )


def _model_checks(state: AppState) -> dict[str, Any]:
    """`c4 lint` over the loaded workspace, with its schema (PP-282).

    The same rules, configuration and schema the CLI uses, so the Studio
    and CI agree on what fails. A schema or configuration that cannot be
    read is reported rather than raised: the built-in rules still run.
    """
    token = _checks_token(state)
    if state.checks_cache is not None and state.checks_cache[0] == token:
        return state.checks_cache[1]
    workspace = state.workspace
    source = state.current_path
    if workspace is None or source is None:
        return {"token": "", "findings": [], "schema": None, "schemaError": None}

    config = LintConfig()
    config_error = None
    config_file = source.parent / _LINT_CONFIG
    if config_file.is_file():
        try:
            config = load_lint_config(config_file)
        except ValueError as error:
            config_error = f"{_LINT_CONFIG}: {error}"

    schema = None
    schema_error = None
    schema_file = schema_path(workspace, source)
    if schema_file is not None:
        try:
            schema = load_schema(schema_file)
        except SchemaError as error:
            schema_error = str(error)

    findings = run_lint(workspace, config, element_locations(source), schema)
    data: dict[str, Any] = {
        "token": token,
        "findings": [_client_diagnostic(state.root, d) for d in findings],
        "schema": _display_path(state.root, schema_file),
        "schemaError": schema_error,
        "configError": config_error,
    }
    state.checks_cache = (token, data)
    return data


def _display_path(root: Path, path: Path | None) -> str | None:
    if path is None:
        return None
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path)


def _cache_graph(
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
            while len(state.diagrams) > _MAX_CACHED_GRAPHS:
                state.diagrams.pop(next(iter(state.diagrams)))
    return data


def _cached_graph(state: AppState, key: GraphKey) -> dict[str, Any] | None:
    """Return a cached payload, marking it most recently used."""
    with state.cache_lock:
        data = state.diagrams.pop(key, None)
        if data is not None:
            state.diagrams[key] = data
        return data


def _watch_token(files: list[Path]) -> str:
    """Fingerprint of the given files' mtimes, for change detection."""
    parts: list[str] = []
    for file in files:
        try:
            parts.append(f"{file}:{file.stat().st_mtime_ns}")
        except OSError:
            parts.append(f"{file}:missing")
    return "|".join(parts)


def _begin_watching(state: AppState, path: Path) -> None:
    """Point live-reload watching at ``path`` and its include fragments."""
    state.watch_files = watched_files(path)
    state.watch_token = _watch_token(state.watch_files)
    state.load_error = ""
    _forget_sources(state)


def _fingerprint(path: Path) -> str | None:
    """Content hash of a file, or ``None`` when it does not exist.

    A hash rather than an mtime, because this answers "is this still the
    text the editor last saw?". Mtimes move when a file is copied, checked
    out or restored without its content changing, and two writes inside one
    filesystem clock tick share one mtime.

    Mtime keeps its own job in :func:`_watch_token`, where the question is
    the cheaper "did anything change?" and hashing every watched file on
    every poll would be far too expensive. Two questions, two mechanisms.
    """
    try:
        return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def _read_source(path: Path) -> tuple[str, bool]:
    """Return a file's text and whether it is safe to edit.

    A file that is not valid UTF-8 is still *shown* — with the offending
    bytes replaced, which is what a viewer wants — but is flagged
    uneditable, and :func:`save_source` refuses it. Round-tripping replaced
    bytes through an editor would write U+FFFD over whatever was really
    there, destroying data to no purpose.
    """
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8"), True
    except UnicodeDecodeError:
        return raw.decode("utf-8", errors="replace"), False


def _is_calm(path: Path | None, text: str | None = None) -> bool:
    """Whether ``path`` (or ``text`` destined for it) is a CALM architecture.

    The Studio edits CALM source as text (PP-322) unless it locks itself
    (:func:`_calm_locked`); the card's recolouring still refuses it.
    """
    return path is not None and detect_format(path, text) is SourceFormat.CALM


def _calm_locked(path: Path | None, text: str | None = None) -> bool:
    """Whether ``path`` is a CALM architecture that locks itself (PP-322).

    CALM is editable in the Studio like DSL, unless its metadata says
    ``c4studio.calm.readOnly: true``, for a file another tool generates.
    ``text`` is the content to judge; without it the file on disk is read.
    """
    if path is None or not _is_calm(path, text):
        return False
    if text is None:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return False
    return calm_locked(text)


def _editability(path: Path) -> dict[str, bool]:
    """``modelEditable`` and ``styleEditable`` for the loaded source (PP-322).

    Reads the file at most once, since ``/api/status`` asks on every poll.
    """
    text: str | None = None
    if path.suffix.lower() == ".json":
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            text = None
    fmt = detect_format(path, text)
    locked = fmt is SourceFormat.CALM and text is not None and calm_locked(text)
    return {
        "modelEditable": not locked,
        # The card recolours DSL, and CALM through its theme file (PP-324).
        "styleEditable": fmt is SourceFormat.DSL
        or (fmt is SourceFormat.CALM and not locked),
        # "Only this element" gives the element a tag, which CALM has not.
        "elementStyleEditable": fmt is SourceFormat.DSL,
    }


CALM_LOCKED = (
    "This CALM architecture is read-only in the Studio: its metadata says "
    f"{READ_ONLY_KEY!r}: true, for a file another tool generates. Edit the "
    "JSON elsewhere, or remove the key to edit it here"
)

CALM_ELEMENT_STYLE = (
    "A CALM element cannot be recoloured on its own: CALM has no tags to "
    "give it. Recolour every element of its node type or control instead"
)


def _plan_calm_style_edit(state: AppState, body: StyleEditRequest) -> dict[str, Any]:
    """``POST /api/style`` for a CALM architecture (PP-324): edit its theme.

    The rule goes in a theme file the architecture names with
    ``c4studio.calm.theme``: the last one with a rule for the tag, else the
    last one named. With none named, ``<stem>.theme.json`` beside the
    architecture is created and named, which is two files' edits, the
    theme's first so it exists when the architecture's save reloads.
    Nothing is written; the client saves each file.
    """
    path = state.current_path
    assert path is not None
    if body.element is not None:
        raise HTTPException(status_code=409, detail=CALM_ELEMENT_STYLE)
    tag = body.tag
    if tag is None:
        raise HTTPException(status_code=422, detail="Give the tag to recolour")
    root = state.root

    def relative(target: Path) -> str:
        return target.relative_to(root).as_posix()

    texts: dict[str, str] = {}
    originals: dict[str, str | None] = {}

    def text_of(rel: str) -> str | None:
        if rel not in originals:
            if rel in body.buffers:
                originals[rel] = body.buffers[rel]
            else:
                target = _safe_resolve(root, rel)
                originals[rel] = _read_source(target)[0] if target.is_file() else None
        return texts.get(rel, originals[rel])

    architecture = relative(path)
    arch_text = text_of(architecture)
    if arch_text is None:
        raise HTTPException(status_code=409, detail="The architecture was not found")
    if calm_locked(arch_text):
        raise HTTPException(status_code=403, detail=CALM_LOCKED)

    named: list[str] = []
    outside = False
    for reference in theme_references(arch_text):
        if reference.startswith(("http://", "https://")):
            continue
        resolved = (path.parent / reference).resolve()
        if not resolved.is_relative_to(root):
            outside = True
            continue
        named.append(relative(resolved))

    target = next(
        (
            rel
            for rel in reversed(named)
            if (text := text_of(rel)) is not None
            and theme_edit.has_rule(text, body.kind, tag)
        ),
        None,
    )
    created = False
    if target is None:
        if named:
            target = named[-1]
        elif outside:
            raise HTTPException(
                status_code=409,
                detail="The architecture's theme file is outside the folder the "
                "Studio serves: edit it there",
            )
        else:
            stem = path.name.split(".")[0]
            target = relative(path.parent / f"{stem}.theme.json")
            created = True

    value = body.value
    if body.property == "icon" and value is not None:
        value = _icon_for_rule(root, value, target)
    try:
        before = text_of(target)
        if before is None:
            texts[target] = theme_edit.new_theme(
                f"{path.name.split('.')[0]} theme", body.kind, tag, body.property, value
            )
        elif theme_edit.has_rule(before, body.kind, tag):
            texts[target] = theme_edit.set_property(
                before, body.kind, tag, body.property, value
            )
        else:
            texts[target] = theme_edit.add_rule(
                before, body.kind, tag, body.property, value
            )
        if created:
            texts[architecture] = theme_edit.add_theme_reference(
                arch_text, THEME_KEY, Path(target).name
            )
    except StyleEditError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    order = [target, architecture]
    files = [
        {"path": rel, "content": texts[rel]}
        for rel in order
        if rel in texts and texts[rel] != originals.get(rel)
    ]
    return {"files": files, "tag": tag, "newTag": False, "theme": target}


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
        "diagnostics": [_client_diagnostic(state.root, d) for d in diagnostics],
        "name": workspace.name if workspace is not None else None,
        "views": graph.views_index(workspace) if workspace is not None else [],
    }


def _client_diagnostic(root: Path, diagnostic: Diagnostic) -> dict[str, Any]:
    """``Diagnostic.to_dict()`` with ``path`` made relative to the root.

    The client matches diagnostics against editor tabs, which are keyed by
    root-relative path. ``to_dict`` stays the single source of key names so
    this and ``c4 check --json`` never drift apart.
    """
    data = diagnostic.to_dict()
    if diagnostic.path is not None:
        try:
            data["path"] = diagnostic.path.relative_to(root).as_posix()
        except ValueError:
            data["path"] = diagnostic.path.name
    return data


def _reload_now(state: AppState) -> None:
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
    state.watch_token = _watch_token(state.watch_files)
    try:
        workspace = load_workspace(state.current_path)
    except WorkspaceLoadError as exc:
        state.load_error = str(exc)
        state.watch_files = watched_files(state.current_path)
        state.watch_token = _watch_token(state.watch_files)
        return
    state.workspace = workspace
    _drop_model_caches(state)
    _begin_watching(state, state.current_path)
    _apply_saved_layout(state)
    state.generation += 1


def _after_tree_change(state: AppState, target: Path) -> None:
    """Re-read the workspace when a file it depends on moved or vanished.

    The C1 discovery cache needs no invalidation here: creating, renaming
    or removing anything changes a directory's mtime, which is exactly
    what its stat revalidation already checks.

    A fragment the loaded workspace includes is a different matter — the
    reload happens now so the parse error surfaces immediately rather than
    up to two seconds later, the same reasoning ``PUT /api/source`` uses.
    """
    _forget_sources(state)
    if state.current_path is not None and target in state.watch_files:
        _reload_now(state)


#: Longest name a saved layout may have; it is shown in a menu.
_SNAPSHOT_NAME_LIMIT = 80


def _write_snapshots(
    source: Path, snapshots: dict[str, dict[str, dict[str, Any]]]
) -> None:
    """Rewrite the sidecar with new named layouts and every other section."""
    _write_layout_sidecar(
        source,
        _read_layout_sidecar(source),
        _read_layout_waypoints(source),
        _read_layout_labels(source),
        _read_layout_ids(source, "expanded"),
        _read_layout_ids(source, "collapsed"),
        _read_layout_chrome(source),
        _read_layout_routing(source),
        snapshots,
    )


def _apply_saved_layout(state: AppState) -> None:
    """Apply sidecar positions onto the loaded workspace's views."""
    if state.workspace is None or state.current_path is None:
        return
    # Waypoints stay on the state: they are keyed by edge id, and synthesised
    # deployment/dynamic edges have no RelationshipView to hold them.
    state.waypoints = _read_layout_waypoints(state.current_path)
    state.labels = _read_layout_labels(state.current_path)
    state.routing = _read_layout_routing(state.current_path)
    state.sides = _read_layout_sides(state.current_path)
    state.line_styles = _read_layout_line_styles(state.current_path)
    state.expanded = _read_layout_ids(state.current_path, "expanded")
    state.collapsed = _read_layout_ids(state.current_path, "collapsed")
    state.chrome = _read_layout_chrome(state.current_path)
    saved = _read_layout_sidecar(state.current_path)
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


#: How a browser on this machine names a server on its loopback interface.
LOOPBACK_HOSTS = frozenset({"localhost", "127.0.0.1", "::1"})


def _host_name(value: str) -> str:
    """The name in a ``Host`` header or an ``Origin``, without its port."""
    try:
        return urlsplit(value if "://" in value else f"//{value}").hostname or ""
    except ValueError:
        return ""


class _HostGuard:
    """Refuse requests that were not addressed to this machine by name.

    The Studio has no login: listening only on the loopback interface is
    what keeps others out. A web page can get past that by pointing its own
    host name at 127.0.0.1 (DNS rebinding), after which the browser lets it
    read and write files here as if it were the Studio. The browser still
    sends the page's own name, so checking it is enough (PP-347).
    """

    def __init__(self, app: ASGIApp, allowed: frozenset[str]) -> None:
        self._app = app
        self._allowed = allowed

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] == "http" and not self._accepts(Headers(scope=scope)):
            response = JSONResponse(
                {
                    "detail": "This server answers only at "
                    f"{', '.join(sorted(self._allowed))}. Start it with --host "
                    "to serve another name."
                },
                status_code=403,
            )
            await response(scope, receive, send)
            return
        await self._app(scope, receive, send)

    def _accepts(self, headers: Headers) -> bool:
        origin = headers.get("origin")
        return _host_name(headers.get("host", "")) in self._allowed and (
            origin is None or _host_name(origin) in self._allowed
        )


def allowed_hosts(host: str) -> frozenset[str] | None:
    """The names a server bound to ``host`` answers to; ``None`` for any.

    Bound to the loopback interface, only this machine's own names. Bound
    to anything else it was exposed on purpose, under names it cannot know.
    """
    if host in LOOPBACK_HOSTS or host.startswith("127."):
        return LOOPBACK_HOSTS | {host}
    return None


def create_app(
    root: Path,
    initial: Path | None = None,
    static_dir: Path | None = None,
    *,
    read_only: bool = False,
    assistant: bool = False,
    dynamic_perspectives: bool = False,
    hosts: frozenset[str] | None = None,
) -> FastAPI:
    """Build the FastAPI app serving the web backend.

    Args:
        root: Directory that sources are browsed and resolved within.
        initial: Optional source to load eagerly on startup.
        static_dir: Directory holding the built SPA. When ``None`` the
            packaged ``c4studio/webapp/static`` directory is used.
        read_only: Serve in Viewer mode — routes that write DSL refuse
            with 403. Keyword-only, so existing positional callers are
            unaffected.
        assistant: Enable ``POST /api/assistant``. Off by default: it is
            the one route that sends the workspace to an external API.
        dynamic_perspectives: Enable
            ``GET /api/perspectives/{name}/values``, which reads the URLs
            a workspace's perspectives declare. Off by default.
        hosts: The host names to answer to; any other is refused with 403.
            ``None`` answers to every name (see :func:`allowed_hosts`).

    Returns:
        A configured :class:`fastapi.FastAPI` instance.
    """
    root = root.resolve()
    app = FastAPI(title="c4studio webapp")
    if hosts is not None:
        app.add_middleware(_HostGuard, allowed=hosts)
    state = AppState(
        root=root,
        config=AppConfig(
            read_only=read_only,
            assistant=assistant,
            dynamic_perspectives=dynamic_perspectives,
        ),
    )

    if initial is not None:
        initial = initial.resolve()
        state.workspace = load_workspace(initial)
        state.current_path = initial
        _begin_watching(state, initial)
        _apply_saved_layout(state)

    app.state.app_state = state

    def _chat_files(
        state: AppState, buffers: list[ChatBuffer]
    ) -> list[assistant_module.AssistantFile]:
        """The workspace source as the person has it: buffers over disk."""
        texts: dict[str, str] = {}
        for path in [state.current_path, *state.watch_files]:
            if path is None:
                continue
            try:
                content, _ = _read_source(path)
                relative = path.relative_to(state.root).as_posix()
            except (OSError, ValueError):
                continue
            texts.setdefault(relative, content)
        for buffer in buffers:
            # Refuses a path outside the root, like every other route.
            target = _safe_resolve(state.root, buffer.path)
            texts[target.relative_to(state.root).as_posix()] = buffer.content
        return [
            assistant_module.AssistantFile(
                path,
                content,
                # CALM is editable unless it locks itself (PP-325).
                editable=not _calm_locked(state.root / path, content),
            )
            for path, content in texts.items()
        ]

    def _conversation(
        state: AppState, conversation_id: str
    ) -> assistant_module.Conversation:
        conversation = state.chats.get(conversation_id)
        if conversation is None:
            raise HTTPException(
                status_code=404,
                detail="That conversation is gone; the server may have restarted.",
            )
        return conversation

    @app.post("/api/assistant/chat")
    def assistant_chat(
        body: ChatRequest, state: AppState = Depends(_require_assistant)
    ) -> dict[str, Any]:
        """Send one message to the assistant (PP-301). Executes nothing.

        **This is the one route that sends data off the machine.** It ships
        the workspace source — every file on the first message, then only
        what changed, unsaved buffers in place of disk — to an external
        API. That scope is the operator's choice, made when they passed
        ``--assistant``, and the window states it.

        A reply may carry one proposed rewrite of one editable file. Nothing
        here writes a file: applying a proposal puts it in the editor, and
        only the person's own save writes it, with the conflict detection
        and the guards that path already has.
        """
        if body.conversation_id is None:
            conversation = assistant_module.Conversation()
            # One person, a handful of chats at most: keep the newest few.
            while len(state.chats) >= _MAX_CHATS:
                state.chats.pop(next(iter(state.chats)))
            state.chats[conversation.id] = conversation
        else:
            conversation = _conversation(state, body.conversation_id)
        files = _chat_files(state, body.buffers)
        try:
            reply = assistant_module.send(
                conversation,
                body.message,
                files,
                assistant_module.ChatContext(
                    view=body.view, editor_path=body.editor_path
                ),
            )
        except assistant_module.AssistantUnavailableError as exc:
            # 503: the server is willing, the operator has something to fix.
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except assistant_module.ConversationBusyError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
        except assistant_module.AssistantError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc
        proposal = reply.proposal
        return {
            "conversationId": conversation.id,
            "text": reply.text,
            "proposal": None
            if proposal is None
            else {
                "id": proposal.id,
                "path": proposal.path,
                "content": proposal.content,
                "summary": proposal.summary,
                "original": proposal.original,
                "findings": list(proposal.findings),
            },
            "note": reply.note,
            "refused": reply.refused,
            "refusalReason": reply.refusal_reason,
            "model": reply.model,
            "usage": {
                "inputTokens": reply.input_tokens,
                "outputTokens": reply.output_tokens,
                "cacheReadTokens": reply.cache_read_tokens,
            },
            # What was actually sent this time, so the window can be
            # specific rather than vague about the disclosure.
            "filesSent": list(reply.files_sent),
        }

    @app.post("/api/assistant/chat/{conversation_id}/proposals/{proposal_id}")
    def assistant_decision(
        conversation_id: str,
        proposal_id: str,
        body: ProposalDecision,
        state: AppState = Depends(_require_assistant),
    ) -> dict[str, bool]:
        """Record whether a proposal was applied, for the next message."""
        conversation = _conversation(state, conversation_id)
        if not conversation.decide(proposal_id, body.decision):
            raise HTTPException(status_code=404, detail="No such proposal is waiting.")
        return {"ok": True}

    @app.delete("/api/assistant/chat/{conversation_id}")
    def assistant_clear(
        conversation_id: str, state: AppState = Depends(_require_assistant)
    ) -> dict[str, bool]:
        """Forget a conversation. Clearing one that is gone is not an error."""
        state.chats.pop(conversation_id, None)
        return {"ok": True}

    @app.get("/api/templates")
    def list_starter_templates() -> list[dict[str, str]]:
        """List the starter workspaces shipped with the package.

        A read, and not gated: knowing what exists is harmless, and Viewer
        is stopped at the write it would need to use one.
        """
        return [
            {"name": template.name, "summary": template.summary}
            for template in templates.list_templates()
        ]

    @app.get("/api/templates/{name}")
    def read_starter_template(
        name: str, workspace: str | None = None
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
            content = templates.render(name, workspace)
        except templates.TemplateError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return {"name": name, "content": content}

    @app.get("/api/vendor/elk.bundled.js")
    def elk_bundle() -> FileResponse:
        """Serve elkjs for views laid out with the ELK engine (PP-277).

        The one copy in the package, beside the headless renderer that
        also loads it: the SPA bundle leaves it out, and fetches it only
        when a view asks for ELK. Under ``/api`` so the Vite dev server's
        proxy reaches it too.
        """
        path = renderer_script().parent / "elk.bundled.js"
        if not path.is_file():
            raise HTTPException(status_code=404, detail="elkjs is not built")
        return FileResponse(
            path,
            media_type="text/javascript",
            headers={"Cache-Control": "public, max-age=86400"},
        )

    @app.get("/api/capabilities")
    def capabilities(state: AppState = Depends(_get_state)) -> dict[str, Any]:
        """Report what this server allows, so the SPA can gate its UI.

        Answers with no workspace loaded — it describes the server, not a
        workspace. ``features`` is an open map for the same reason the
        layout sidecar's sections are additive: a later release can add a
        key without a shape change, and an older client ignores what it
        does not recognise.
        """
        read_only = state.config.read_only
        return {
            "readOnly": read_only,
            "mode": "viewer" if read_only else "studio",
            "version": _version(),
            "features": {
                "editSource": not read_only,
                # Arranging a diagram is part of reading it, so Viewer
                # keeps its layout writes (the sidecar is gitignored
                # per-user UI state regardless).
                "saveLayout": True,
                "checkSource": True,
                # Off unless asked for, and reported here so the UI cannot
                # offer what the server will not do.
                "assistant": (not read_only) and state.config.assistant,
                # Reading a live value is not a write, so Viewer may do it
                # — but only when the server was started with the flag.
                "dynamicPerspectives": state.config.dynamic_perspectives,
            },
        }

    @app.get("/api/impact/{element_id}")
    def element_impact(
        element_id: str,
        depth: int | None = None,
        state: AppState = Depends(_get_state),
    ) -> dict[str, Any]:
        """What else is involved when ``element_id`` changes (PP-193).

        The same answer as ``c4 impact --json``, plus the element's
        ``family`` — what contains it and what it contains — so the page
        can mark whatever a view draws in its place. A read, so Viewer
        may ask too.
        """
        workspace = _require_workspace(state)
        if depth is not None and depth < 1:
            raise HTTPException(status_code=422, detail="depth must be at least 1")
        try:
            result = impact_to_dict(analyse_impact(workspace, element_id, depth))
            result["family"] = impact_family(workspace, element_id)
        except KeyError:
            raise HTTPException(
                status_code=404, detail=f"No element {element_id!r} in the model"
            ) from None
        return result

    @app.get("/api/perspectives/{name}/values")
    async def perspective_values(
        name: str, state: AppState = Depends(_get_state)
    ) -> dict[str, Any]:
        """Read the live value of every dynamic ``name`` perspective.

        One request fans out to the URLs the workspace declares, so the
        page never talks to those hosts itself — most would refuse it for
        want of CORS headers, and a failure there would be silent.

        Refuses with 403 unless the server was started with
        ``--dynamic-perspectives``: the capability lives here rather than
        in a hidden button, so the guarantee holds against a crafted
        request.
        """
        if not state.config.dynamic_perspectives:
            raise HTTPException(
                status_code=403,
                detail=(
                    "Dynamic perspectives are off. Start the server with "
                    "--dynamic-perspectives to let it read perspective URLs."
                ),
            )
        workspace = _require_workspace(state)
        return {"values": await refresh_values(workspace, name)}

    @app.post("/api/check")
    def check_source(
        body: CheckRequest, state: AppState = Depends(_get_state)
    ) -> dict[str, Any]:
        """Parse DSL text and report its problems, touching nothing.

        Writes no file and mutates no server state — the loaded workspace,
        the graph caches and the reload generation are all left exactly as
        they were. It answers a question about some text; that is all.

        Not guarded by :func:`_require_writable`: checking is a read, and
        Viewer wants diagnostics for the file it is displaying too.

        A fragment is not a valid workspace on its own, so a buffer that
        belongs to the loaded workspace is parsed *in its root's context*
        with the buffer standing in for the file on disk. Checking a
        fragment in isolation would report a missing ``workspace`` block
        and nothing useful.
        """
        target = _safe_resolve(state.root, body.path)
        if target.suffix.lower() == ".json":
            return _check_json(state, target, body.content)
        if body.root is not None:
            root = _safe_resolve(state.root, body.root)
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
            "diagnostics": [_client_diagnostic(state.root, d) for d in diagnostics],
            "name": workspace.name if workspace is not None else None,
            # Free, since the workspace is already in hand, and it lets the
            # editor show a view appearing or disappearing as you type —
            # including a warning that the view you are looking at is about
            # to go away.
            "views": graph.views_index(workspace) if workspace is not None else [],
        }

    @app.put("/api/source")
    @_locked
    def save_source(
        body: SaveSourceRequest, state: AppState = Depends(_require_writable)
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
        target = _safe_resolve(state.root, body.path)
        # A locked file stays locked: removing the key is done elsewhere,
        # by whoever owns the tool that generates it.
        if target.exists() and _calm_locked(target):
            raise HTTPException(status_code=403, detail=CALM_LOCKED)
        if is_layout_file(target):
            # Per-user UI state, written only by the layout routes. The
            # editor never lists one, so a request to save one is not
            # coming from the editor (PP-286).
            raise HTTPException(
                status_code=403,
                detail="Layout files are written by arranging a diagram, not saved",
            )

        on_disk = _fingerprint(target)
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
                    "content": (
                        _read_source(target)[0] if on_disk is not None else None
                    ),
                },
            )

        if on_disk is not None and not _read_source(target)[1]:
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

        # Unconditional, and before the reload: `_begin_watching` clears
        # this too, but only on a *successful* load. Leaving it to that
        # would serve pre-save text after a save that does not parse, and
        # the editor's fingerprints would silently diverge from disk.
        _forget_sources(state)

        reloaded = state.current_path is not None and (
            target == state.current_path or target in state.watch_files
        )
        if reloaded:
            _reload_now(state)

        workspace = state.workspace
        return {
            "path": body.path,
            # Recomputed from disk rather than hashed from the request, so
            # the client's next save is exact even if the filesystem
            # normalised something.
            "fingerprint": _fingerprint(target),
            "generation": state.generation,
            "reloaded": reloaded,
            "error": state.load_error or None,
            "diagnostics": [
                _client_diagnostic(state.root, d)
                for d in (workspace.diagnostics if workspace else [])
            ],
            "views": graph.views_index(workspace) if workspace else [],
        }

    @app.get("/api/files")
    def list_files(state: AppState = Depends(_get_state)) -> list[dict[str, str]]:
        """List the source files under the root, each with its kind.

        Both kinds are returned: a ``workspace`` can be loaded, a
        ``fragment`` can only be edited. The client decides what to do with
        each — the server's job is to stop pretending fragments are not
        there.
        """
        return _iter_source_files(state.root, state)

    @app.post("/api/load")
    @_locked
    def load(
        body: LoadRequest, state: AppState = Depends(_get_state)
    ) -> dict[str, Any]:
        """Load the workspace at the given relative path."""
        path = _safe_resolve(state.root, body.path)
        try:
            workspace = load_workspace(path)
        except WorkspaceLoadError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        state.workspace = workspace
        state.current_path = path
        _drop_model_caches(state)
        _begin_watching(state, path)
        _apply_saved_layout(state)
        fmt = detect_format(path)
        return {
            "path": _relative_or_name(path, state.root),
            "name": workspace.name,
            # What the workspace was read from (PP-286); additive.
            "format": fmt.value if fmt is not None else None,
            # The source's own capability (PP-290), apart from Viewer mode:
            # a CALM workspace that locks itself is arranged, not edited.
            **_editability(path),
            "views": graph.views_index(workspace),
        }

    @app.get("/api/status")
    @_locked
    def status(state: AppState = Depends(_get_state)) -> dict[str, Any]:
        """Live-reload heartbeat: reload the workspace if its files changed.

        Returns the loaded path, a ``generation`` counter that increments on
        every successful reload (clients refetch when it changes), and the
        parse error of the last failed reload, if any — the previous good
        workspace stays served in that case.
        """
        if state.workspace is None or state.current_path is None:
            return {"path": None, "generation": state.generation, "error": None}
        if _watch_token(state.watch_files) != state.watch_token:
            _reload_now(state)
        return {
            # A name alone when the workspace is a link to a file elsewhere.
            "path": _relative_or_name(state.current_path, state.root),
            "generation": state.generation,
            # Changes when the model check would (PP-282): a reload, or an
            # edit to the schema or lint configuration, which are not
            # watched as sources. The client refetches /api/checks then.
            "checks": _checks_token(state),
            "error": state.load_error or None,
            **_editability(state.current_path),
            # Constructs the parser understood but skipped. Always been in
            # the model and never surfaced here, so even Viewer showed a
            # clean diagram for a workspace it had quietly dropped parts of.
            "diagnostics": [
                _client_diagnostic(state.root, d)
                for d in (state.workspace.diagnostics if state.workspace else [])
            ],
        }

    @app.get("/api/checks")
    def model_checks(state: AppState = Depends(_get_state)) -> dict[str, Any]:
        """The model check: ``c4 lint`` and the workspace's schema (PP-282).

        Findings have the shape of ``c4 lint --json``, each naming the
        element it is about (``elementId``) so the diagram can mark it.
        ``schema`` is the schema checked against, if the workspace names
        one; ``schemaError`` says why it could not be used.
        """
        _require_workspace(state)
        return _model_checks(state)

    @app.get("/api/source")
    def get_source(state: AppState = Depends(_get_state)) -> dict[str, Any]:
        """Return the loaded workspace's DSL source files and element sites.

        ``files`` holds every DSL file (root plus ``!include`` fragments)
        with root-relative paths; ``locations`` maps element ids to the
        file and 1-based line where they are defined, for the source
        viewer's double-click-to-definition.
        """
        _require_workspace(state)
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
        calm = _is_calm(state.current_path)
        for file in candidates:
            if file in seen:
                continue
            seen.add(file)
            offered = file.suffix.lower() in dsl_suffixes or (
                calm
                and file.suffix.lower() == ".json"
                and file.is_relative_to(state.root)
            )
            if not offered and file != state.current_path:
                continue
            try:
                content, editable = _read_source(file)
            except OSError:
                continue
            if _calm_locked(file, content):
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
                    "fingerprint": _fingerprint(file),
                    "editable": editable,
                }
            )

        locations: dict[str, dict[str, Any]] = {}
        if state.current_path.suffix.lower() in dsl_suffixes or _is_calm(
            state.current_path
        ):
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

    @app.post("/api/style")
    def plan_style_edit(
        body: StyleEditRequest, state: AppState = Depends(_require_writable)
    ) -> dict[str, Any]:
        """Work out the text edit that recolours an element or a line (PP-231).

        Writes nothing. The response is each changed file's new text, which
        the client saves through ``PUT /api/source`` — conflict detection,
        diagnostics and the live reload included — or, for a file with
        unsaved edits, puts into the editor's buffer instead.

        ``tag`` edits the last rule for that tag, or adds one after every
        other rule. ``element`` uses a tag only that element carries when a
        rule for it exists; otherwise it gives the element a new tag (its
        own name) and adds a rule for it.
        """
        _require_workspace(state)
        if _is_calm(state.current_path):
            return _plan_calm_style_edit(state, body)
        workspace = _require_workspace(state)
        root_path = state.current_path
        if root_path is None or root_path.suffix.lower() not in (
            ".dsl",
            ".structurizr",
        ):
            raise HTTPException(
                status_code=409, detail="Only a DSL workspace can be restyled"
            )
        if (body.tag is None) == (body.element is None):
            raise HTTPException(
                status_code=422, detail="Give exactly one of tag and element"
            )

        def relative(path: Path) -> str:
            try:
                return path.relative_to(state.root).as_posix()
            except ValueError:
                return path.name

        rules = [
            (kind, tag, relative(path))
            for kind, tag, path, _ in style_locations(root_path)
        ]
        texts: dict[str, str] = {}
        originals: dict[str, str] = {}

        def text_of(rel: str) -> str:
            if rel not in texts:
                if rel in body.buffers:
                    originals[rel] = body.buffers[rel]
                else:
                    originals[rel], _ = _read_source(_safe_resolve(state.root, rel))
                texts[rel] = originals[rel]
            return texts[rel]

        def rule_file(tag: str) -> str:
            # The tag's last rule; for a new rule, the file holding the last
            # rule of all, so the new one is declared after it and wins.
            for kind, rule_tag, rel in reversed(rules):
                if kind == body.kind and rule_tag == tag:
                    return rel
            return rules[-1][2] if rules else relative(root_path)

        tag = body.tag
        new_tag = False
        if body.element is not None:
            if body.kind != "element":
                raise HTTPException(
                    status_code=422, detail="Only an element can be restyled alone"
                )
            element = workspace.find_element(body.element)
            if element is None:
                raise HTTPException(
                    status_code=404, detail=f"No element {body.element!r}"
                )
            counts = element_tag_counts(workspace)
            written = {rule_tag for kind, rule_tag, _ in rules if kind == "element"}
            # Reuse only a tag made for this element by an earlier "only
            # this": a generic tag that one element happens to carry today
            # (`Database`) would pass the colour to the next one tagged.
            own = [
                t
                for t in element.tags
                if is_own_tag(t, element.name) and counts[t] == 1 and t in written
            ]
            if own:
                tag = own[-1]
            else:
                location = element_locations(root_path).get(body.element)
                if location is None:
                    raise HTTPException(
                        status_code=409, detail="The element's definition was not found"
                    )
                defined_in = relative(location[0])
                if defined_in in body.buffers:
                    raise HTTPException(
                        status_code=409,
                        detail=f"Save {defined_in} first: it has unsaved changes",
                    )
                taken = (
                    set(counts)
                    | set(relationship_tag_counts(workspace))
                    | {rule_tag for _, rule_tag, _ in rules}
                )
                tag = own_tag_name(element.name, taken)
                new_tag = True
                try:
                    texts[defined_in] = add_element_tag(
                        text_of(defined_in), location[1], tag
                    )
                except StyleEditError as exc:
                    raise HTTPException(status_code=409, detail=str(exc)) from exc
        assert tag is not None

        target = rule_file(tag)
        value = body.value
        if body.property == "icon" and value is not None:
            value = _icon_for_rule(state.root, value, target)
        try:
            before = text_of(target)
            if new_tag:
                texts[target] = add_rule(before, body.kind, tag, body.property, value)
            else:
                texts[target] = set_rule_property(
                    before, body.kind, tag, body.property, value
                )
        except StyleEditError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        files = [
            {"path": rel, "content": content}
            for rel, content in texts.items()
            if content != originals[rel]
        ]
        return {"files": files, "tag": tag, "newTag": new_tag}

    #: An SVG the Studio serves can carry script; the sandbox keeps it
    #: inert even when the URL is opened directly, as ``<img>`` already does.
    image_headers = {
        "Content-Security-Policy": "sandbox; default-src 'none'; "
        "style-src 'unsafe-inline'",
        "X-Content-Type-Options": "nosniff",
    }

    @app.get("/api/icons")
    def list_icons(state: AppState = Depends(_get_state)) -> dict[str, Any]:
        """The icon library beside the loaded workspace, for the picker (PP-233).

        ``icons/`` next to the workspace file, as downloaded packs are laid
        out (see ``icon_library``). Paths are relative to the root, as every
        other path this API takes. ``used`` marks icons a style already
        names, which the picker offers first; ``tint`` that the diagram will
        paint it in the text colour. A read, so Viewer serves it.
        """
        workspace = _require_workspace(state)
        if state.current_path is None:
            raise HTTPException(status_code=409, detail="No workspace loaded")
        folder = state.current_path.parent / ICON_FOLDER
        icons, truncated = scan_icons(folder, state.root)
        # A style's path is relative to its own file, so match on what is
        # left once the climb out of that file's folder is dropped.
        used = {
            Path(style.icon_source).as_posix().lstrip("./")
            for style in workspace.views.configuration.styles.element_styles
            if style.icon_source
            and not style.icon_source.startswith(("http://", "https://", "data:"))
        }
        try:
            shown = folder.relative_to(state.root).as_posix()
        except ValueError:
            shown = ICON_FOLDER
        return {
            "folder": shown,
            "exists": folder.is_dir(),
            "truncated": truncated,
            "icons": [
                {
                    "path": icon.path,
                    "name": icon.name,
                    "pack": icon.pack,
                    "used": any(icon.path.endswith(u) for u in used),
                    # Previewed as the diagram will draw it (PP-246).
                    "tint": file_paints_in_current_color(state.root / icon.path),
                }
                for icon in icons
            ],
        }

    @app.get("/api/icons/file")
    def icon_file(path: str, state: AppState = Depends(_get_state)) -> FileResponse:
        """One image under the root, for the picker's thumbnails (PP-233).

        Only image types, served under ``image_headers``, since an SVG
        from a downloaded pack can carry script.
        """
        candidate = (state.root / path).resolve()
        if not candidate.is_relative_to(state.root):
            raise HTTPException(
                status_code=400, detail="Path escapes the root directory"
            )
        if candidate.suffix.lower() not in IMAGE_SUFFIXES or not candidate.is_file():
            raise HTTPException(status_code=404, detail="No such image")
        return FileResponse(
            candidate, headers={**image_headers, "Cache-Control": "no-cache"}
        )

    @app.get("/api/icons/bundled")
    def list_bundled_icons() -> dict[str, Any]:
        """The icon packs c4studio ships, for the picker (PP-239).

        Needs no workspace: the packs are the package's. A read, so Viewer
        serves it.
        """
        return {"packs": [bundled_icons.summary(name) for name in bundled_icons.PACKS]}

    @app.get("/api/icons/bundled/{pack}/{name}.svg")
    def bundled_icon_file(pack: str, name: str) -> Response:
        """One bundled icon, for the picker's thumbnails and preview (PP-239)."""
        try:
            content = bundled_icons.svg(pack, name)
        except bundled_icons.BundledIconError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return Response(
            content,
            media_type="image/svg+xml",
            # The pack changes only with c4studio, which restarts the server.
            headers={**image_headers, "Cache-Control": "max-age=3600"},
        )

    @app.post("/api/icons/bundled/copy")
    def copy_bundled_icon(
        body: BundledIconCopyRequest, state: AppState = Depends(_require_writable)
    ) -> dict[str, Any]:
        """Copy a bundled icon into the workspace's ``icons/<pack>/`` (PP-239).

        With the pack's licence beside it. The style then names the copy,
        through ``POST /api/style`` as for any other icon, so the DSL never
        points inside the installed package.
        """
        _require_workspace(state)
        if state.current_path is None:
            raise HTTPException(status_code=409, detail="No workspace loaded")
        try:
            target, written = bundled_icons.copy_into(
                state.current_path.parent, body.pack, body.name
            )
        except bundled_icons.BundledIconError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return {"path": _relative_or_name(target, state.root), "written": written}

    @app.get("/api/logos")
    def list_logos(state: AppState = Depends(_get_state)) -> dict[str, Any]:
        """The images the logo picker offers, and the logo now set (PP-238).

        Every image under the workspace file's folder, suggested ones first
        (see ``logo_library``). ``current`` is the ``Workspace:Icon`` rule's
        icon as a root-relative path when it is a file in the workspace, or
        as written otherwise; ``fromTheme`` says a theme sets the logo and
        no rule here does. ``branding`` is a ``branding { logo }`` that is
        no longer drawn, offered only while nothing else sets a logo.
        A read, so Viewer serves it.
        """
        workspace = _require_workspace(state)
        if state.current_path is None:
            raise HTTPException(status_code=409, detail="No workspace loaded")
        folder = state.current_path.parent
        images, truncated = scan_logos(folder, state.root)

        def as_image(source: str, base: Path) -> str:
            if source.startswith(("http://", "https://", "data:")):
                return source
            path = (base / source).resolve()
            if path.is_relative_to(state.root):
                return path.relative_to(state.root).as_posix()
            return source

        current: str | None = None
        rules = [
            style
            for style in workspace.views.configuration.styles.element_styles
            if style.tag == WORKSPACE_ICON_TAG
            and style.icon_source
            and style.color_scheme != ColorScheme.DARK
        ]
        if rules:
            files = [
                path
                for kind, tag, path, _ in style_locations(state.current_path)
                if kind == "element" and tag == WORKSPACE_ICON_TAG
            ]
            base = files[-1].parent if files else folder
            current = as_image(rules[-1].icon_source, base)
        drawn = bool(workspace_icon(workspace))
        branding = workspace.views.configuration.branding
        stale = branding.logo if branding and branding.logo and not drawn else ""
        return {
            "folder": _relative_or_name(folder, state.root),
            "brandFolder": BRAND_FOLDER,
            "maxBytes": MAX_ICON_BYTES,
            "truncated": truncated,
            "current": current,
            "fromTheme": drawn and current is None,
            "branding": as_image(stale, folder) if stale else None,
            "images": [
                {"path": image.path, "size": image.size, "suggested": image.suggested}
                for image in images
            ],
        }

    @app.get("/api/logos/aspect")
    def logo_aspect(path: str, state: AppState = Depends(_get_state)) -> dict[str, Any]:
        """Width over height of one image, for the picker's preview (PP-238).

        The title draws a logo at its proportions, which the browser cannot
        read from an SVG with only a ``viewBox``. ``None`` when the image
        cannot be read, and the title falls back to a square, as it does.
        """
        candidate = (state.root / path).resolve()
        if not candidate.is_relative_to(state.root):
            raise HTTPException(
                status_code=400, detail="Path escapes the root directory"
            )
        if candidate.suffix.lower() not in IMAGE_SUFFIXES or not candidate.is_file():
            raise HTTPException(status_code=404, detail="No such image")
        uri = file_data_uri(candidate)
        size = image_size(uri) if uri else None
        return {"aspect": round(size[0] / size[1], 4) if size else None}

    @app.post("/api/logos/copy")
    def copy_logo(
        body: LogoCopyRequest, state: AppState = Depends(_require_writable)
    ) -> dict[str, Any]:
        """Copy a picked file into the workspace's ``brand/`` folder (PP-238).

        The browser can hand over a file's bytes but never its path, and a
        logo outside the repository would not travel with it anyway. A file
        the workspace already holds, by content, is used where it is. With
        ``dry_run`` nothing is written: the answer is what the confirmation
        names. The logo itself is set by ``POST /api/style`` afterwards.
        """
        _require_workspace(state)
        if state.current_path is None:
            raise HTTPException(status_code=409, detail="No workspace loaded")
        folder = state.current_path.parent
        try:
            content = base64.b64decode(body.content, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise HTTPException(status_code=422, detail="Not base64") from exc
        images, _ = scan_logos(folder, state.root)
        try:
            target, existing = plan_copy(
                folder,
                body.name,
                content,
                [state.root / image.path for image in images],
            )
        except LogoCopyError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        if not target.resolve().is_relative_to(state.root):
            raise HTTPException(
                status_code=400, detail="Path escapes the root directory"
            )
        written = False
        if not existing and not body.dry_run:
            target.parent.mkdir(parents=True, exist_ok=True)
            # "x": never over a file that appeared since it was planned.
            try:
                with target.open("xb") as handle:
                    handle.write(content)
            except FileExistsError as exc:
                raise HTTPException(
                    status_code=409, detail=f"{target.name} appeared; try again"
                ) from exc
            written = True
        return {
            "path": target.relative_to(state.root).as_posix(),
            "existing": existing,
            "written": written,
        }

    @app.get("/api/file")
    def get_file(path: str, state: AppState = Depends(_get_state)) -> dict[str, Any]:
        """Read one source file under the root, loaded or not.

        ``GET /api/source`` serves the *loaded* workspace's files, which
        left reading as the only asymmetric operation: ``PUT /api/source``
        and ``POST /api/check`` both already take any path under the root,
        so a fragment belonging to some other workspace could be written
        and checked but never opened. This closes that.

        A read, so Viewer serves it too — the guarantee Viewer makes is
        about writes.
        """
        target = _safe_resolve(state.root, path)
        if not target.is_file():
            raise HTTPException(status_code=404, detail=f"No such file: {path}")
        try:
            content, editable = _read_source(target)
        except OSError as exc:
            raise HTTPException(
                status_code=404, detail=f"Cannot read {path}: {exc}"
            ) from exc
        return {
            "path": target.relative_to(state.root).as_posix(),
            "content": content,
            "fingerprint": _fingerprint(target),
            # As `/api/source` says it, so the editor offers no save that
            # would be refused.
            "editable": editable and not _calm_locked(target, content),
        }

    @app.post("/api/folder")
    def create_folder(
        body: FolderRequest, state: AppState = Depends(_require_writable)
    ) -> dict[str, str]:
        """Create an empty folder under the root.

        Creating a *file* needs no route of its own: ``PUT /api/source``
        with a null fingerprint asserts the file does not exist and makes
        its parent directories on the way. Only an empty folder — one with
        nothing to write into it yet — has nowhere else to come from.
        """
        target = _safe_resolve_dir(state.root, body.path)
        if target.exists():
            raise HTTPException(status_code=409, detail=f"{body.path} already exists")
        try:
            target.mkdir(parents=True)
        except OSError as exc:
            raise HTTPException(
                status_code=400, detail=f"Cannot create {body.path}: {exc}"
            ) from exc
        return {"path": target.relative_to(state.root).as_posix()}

    @app.post("/api/rename")
    @_locked
    def rename_source(
        body: RenameRequest, state: AppState = Depends(_require_writable)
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
        target = _safe_resolve(state.root, body.to)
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
        old_sidecar = _layout_sidecar(source)
        new_sidecar = _layout_sidecar(target)
        if old_sidecar.is_file() and not new_sidecar.exists():
            if _layout_shared(source):
                # `shop.dsl` and `shop.json` have one layout file between
                # them (PP-346), so the one that stays keeps it.
                shutil.copyfile(old_sidecar, new_sidecar)
            else:
                old_sidecar.rename(new_sidecar)
        _after_tree_change(state, source)
        return {
            "path": target.relative_to(state.root).as_posix(),
            "from": body.path,
        }

    @app.delete("/api/file")
    @_locked
    def delete_source(
        path: str, state: AppState = Depends(_require_writable)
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
            _layout_sidecar(target).unlink(missing_ok=True)
        _after_tree_change(state, target)
        return {"deleted": path}

    @app.delete("/api/folder")
    def delete_folder(
        path: str, state: AppState = Depends(_require_writable)
    ) -> dict[str, str]:
        """Remove an empty folder.

        Empty only. A recursive delete is the one operation here that could
        destroy work the user never named, and nothing in the UI needs it.
        """
        target = _safe_resolve_dir(state.root, path)
        if not target.is_dir():
            raise HTTPException(status_code=404, detail=f"No such folder: {path}")
        if any(target.iterdir()):
            raise HTTPException(
                status_code=409,
                detail=f"{path} is not empty; delete its contents first",
            )
        target.rmdir()
        return {"deleted": path}

    @app.get("/api/workspace")
    def get_workspace(state: AppState = Depends(_get_state)) -> dict[str, Any]:
        """Return the full loaded workspace as a JSON-safe dict.

        Memoised because ``asdict`` walks and copies the whole model. It is
        not the expense the roadmap assumed — 0.85 ms on a hedge_fund-sized
        workspace, and 47 ms at 11,400 elements where *parsing* the same
        file costs 340 ms — but it grows with the model, and the cache
        costs ten lines and is dropped wherever the graph cache is.
        """
        epoch = state.epoch
        workspace = _require_workspace(state)
        cached = state.workspace_cache
        if cached is not None:
            return cached
        data = dataclasses.asdict(workspace)
        # The logo the top bar shows (PP-237), resolved here so the
        # client need not repeat the theme-then-workspace style order.
        data["icon"] = workspace_icon(workspace) or None
        if epoch == state.epoch:
            state.workspace_cache = data
        return data

    @app.get("/api/views")
    def get_views(state: AppState = Depends(_get_state)) -> list[dict[str, Any]]:
        """Return the index of all views in the loaded workspace."""
        workspace = _require_workspace(state)
        return graph.views_index(workspace)

    @app.get("/api/model/graph")
    def get_model_graph(
        level: str = "containers", state: AppState = Depends(_get_state)
    ) -> dict[str, Any]:
        """Return the full-model explorer graph at the given level.

        ``level`` is one of ``systems``, ``containers`` or ``components``
        and controls how deep the element hierarchy is exploded. The
        payload also carries a flat element search index, the declared
        relationships and an element-to-view-keys membership map.
        """
        epoch = state.epoch
        workspace = _require_workspace(state)
        if level not in model_graph.LEVELS:
            raise HTTPException(
                status_code=400,
                detail=f"level must be one of {', '.join(model_graph.LEVELS)}",
            )
        cache_key: GraphKey = ("", (level,), ())
        cached = _cached_graph(state, cache_key)
        if cached is not None:
            return cached
        return _cache_graph(
            state, cache_key, model_graph.model_graph(workspace, level), epoch
        )

    @app.get("/api/views/{key}/graph")
    def get_view_graph(
        key: str,
        expand: Annotated[list[str] | None, Query()] = None,
        collapse: Annotated[list[str] | None, Query()] = None,
        state: AppState = Depends(_get_state),
    ) -> dict[str, Any]:
        """Return React Flow graph data for the view with ``key``.

        ``expand`` names an element to expand in place, and ``collapse`` a
        group node to collapse; each is repeated for several, since a
        group's name may hold a comma. Omitting a parameter (as opposed to sending it empty) applies the state saved
        in the layout sidecar, and the payload echoes what was applied as
        ``expandedIds``/``collapsedIds`` so clients can seed their toggles.
        """
        epoch = state.epoch
        workspace = _require_workspace(state)
        expand_ids = (
            set(state.expanded.get(key, []))
            if expand is None
            else {part for part in expand if part}
        )
        collapse_ids = (
            set(state.collapsed.get(key, []))
            if collapse is None
            else {part for part in collapse if part}
        )
        cache_key = (key, tuple(sorted(expand_ids)), tuple(sorted(collapse_ids)))
        cached = _cached_graph(state, cache_key)
        if cached is not None:
            return cached
        view = _find_view(workspace, key)
        data = graph.react_flow_graph(
            workspace, view, expand_ids or None, collapse_ids or None
        )
        _attach_waypoints(data, state.waypoints.get(key, {}))
        _attach_routing(data, state.routing.get(key, {}))
        _attach_sides(data, state.sides.get(key, {}))
        _attach_labels(data, state.labels.get(key, {}))
        # Dragged title/legend positions; absent chrome is placed by the
        # client's own computation.
        if state.chrome.get(key):
            data["chrome"] = {
                name: [int(x), int(y)] for name, (x, y) in state.chrome[key].items()
            }
        if key in state.line_styles:
            data["lineStyle"] = state.line_styles[key]
        data["expandedIds"] = sorted(expand_ids)
        data["collapsedIds"] = sorted(collapse_ids)
        return _cache_graph(state, cache_key, data, epoch)

    def _invalidate_view_cache(state: AppState, key: str) -> None:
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

    @app.post("/api/views/{key}/layout")
    @_locked
    def save_layout(
        key: str, body: LayoutRequest, state: AppState = Depends(_get_state)
    ) -> dict[str, str]:
        """Persist node positions for a view to the layout sidecar.

        The sidecar (``<source>.layout.json``) holds a compact
        ``{view_key: {element_id: [x, y]}}`` mapping, merged per view and
        re-applied whenever the workspace is (re)loaded.
        """
        workspace = _require_workspace(state)
        if state.current_path is None:
            raise HTTPException(status_code=409, detail="No source file loaded")
        view = _find_view(workspace, key)
        apply_positions(view, dict(body.positions))
        apply_sizes(view, dict(body.sizes))
        # The save is the whole view: a placed element sent without a size
        # is drawn at its text's size again (PP-224), as the sidecar it is
        # about to be written to says.
        for element_view in view.element_views:
            if element_view.id in body.positions and element_view.id not in body.sizes:
                element_view.width = element_view.height = None
        _invalidate_view_cache(state, key)

        saved = _read_layout_sidecar(state.current_path)
        entries: dict[str, list[int]] = {
            eid: [int(x), int(y)] for eid, (x, y) in body.positions.items()
        }
        for eid, (width, height) in body.sizes.items():
            if eid in entries:
                entries[eid] += [int(width), int(height)]
        saved[key] = entries

        # An edge sent with an empty list has had its bend points cleared,
        # so drop it rather than persisting an empty entry.
        bends = {
            edge_id: [[int(x), int(y)] for x, y in points]
            for edge_id, points in body.waypoints.items()
            if points
        }
        all_waypoints = _read_layout_waypoints(state.current_path)
        if bends:
            all_waypoints[key] = bends
        else:
            all_waypoints.pop(key, None)
        state.waypoints = all_waypoints

        # Same shape of rule: only re-routed edges are recorded.
        modes = {
            edge_id: mode
            for edge_id, mode in body.routing.items()
            if mode in _ROUTING_MODES
        }
        all_routing = _read_layout_routing(state.current_path)
        if modes:
            all_routing[key] = modes
        else:
            all_routing.pop(key, None)
        state.routing = all_routing

        # A pin only means something on a re-routed edge, so it is kept
        # for those alone.
        pins = {
            edge_id: ends
            for edge_id, ends in _clean_sides(body.sides).items()
            if edge_id in modes
        }
        all_sides = _read_layout_sides(state.current_path)
        if pins:
            all_sides[key] = pins
        else:
            all_sides.pop(key, None)
        state.sides = all_sides

        # A zero offset means "dragged back to default", so it is dropped
        # rather than stored — the sidecar records deviations only.
        offsets = {
            edge_id: [int(dx), int(dy)]
            for edge_id, (dx, dy) in body.labels.items()
            if dx or dy
        }
        all_labels = _read_layout_labels(state.current_path)
        if offsets:
            all_labels[key] = offsets
        else:
            all_labels.pop(key, None)
        state.labels = all_labels

        # Only chrome the user dragged arrives; an empty map means every
        # piece is back on (or never left) its computed placement.
        chrome_points = {name: [int(x), int(y)] for name, (x, y) in body.chrome.items()}
        if chrome_points:
            state.chrome[key] = chrome_points
        else:
            state.chrome.pop(key, None)

        sidecar = _write_layout_sidecar(
            state.current_path,
            saved,
            all_waypoints,
            all_labels,
            state.expanded,
            state.collapsed,
            state.chrome,
            all_routing,
            sides=all_sides,
        )
        return {"saved": str(sidecar)}

    @app.delete("/api/views/{key}/layout")
    @_locked
    def delete_layout(
        key: str, state: AppState = Depends(_get_state)
    ) -> dict[str, str]:
        """Discard saved positions for a view (back to auto-layout)."""
        workspace = _require_workspace(state)
        if state.current_path is None:
            raise HTTPException(status_code=409, detail="No source file loaded")
        view = _find_view(workspace, key)
        view.element_views = [
            ve
            for ve in view.element_views
            if ve.x is None and ve.y is None and ve.width is None and ve.height is None
        ]
        _invalidate_view_cache(state, key)

        saved = _read_layout_sidecar(state.current_path)
        all_waypoints = _read_layout_waypoints(state.current_path)
        all_labels = _read_layout_labels(state.current_path)
        all_routing = _read_layout_routing(state.current_path)
        all_sides = _read_layout_sides(state.current_path)
        # Reset means back to auto-layout: straight edges, labels at their
        # default place on the line, chrome at its computed placement, and
        # expansion state cleared.
        sections = (
            saved,
            all_waypoints,
            all_labels,
            state.expanded,
            state.collapsed,
            state.chrome,
            all_routing,
            all_sides,
        )
        if any(key in section for section in sections):
            for section in sections:
                section.pop(key, None)
            # The waypoint/label dicts were re-read from disk above; the
            # popped copies must replace the in-memory state or the next
            # graph request re-attaches what was just reset.
            state.waypoints = all_waypoints
            state.labels = all_labels
            state.routing = all_routing
            state.sides = all_sides
            _write_layout_sidecar(
                state.current_path,
                saved,
                all_waypoints,
                all_labels,
                state.expanded,
                state.collapsed,
                state.chrome,
                all_routing,
                sides=all_sides,
            )
        return {"reset": key}

    @app.put("/api/views/{key}/line-style")
    @_locked
    def save_line_style(
        key: str, body: LineStyleRequest, state: AppState = Depends(_get_state)
    ) -> dict[str, str]:
        """Save the view's line style, so ``c4 render`` draws it (PP-222).

        Allowed in Viewer mode, like every other layout write: it is how the
        diagram is drawn, never the model. Reset layout keeps it — that
        returns the arrangement to auto-layout, and the style is not part of
        the arrangement.
        """
        source = _layout_source(state, key)
        if body.style is not None and body.style not in _LINE_STYLES:
            raise HTTPException(
                status_code=422, detail=f"Unknown line style {body.style!r}"
            )
        styles = _read_layout_line_styles(source)
        if body.style is None:
            styles.pop(key, None)
        else:
            styles[key] = body.style
        state.line_styles = styles
        sidecar = _write_layout_sidecar(
            source,
            _read_layout_sidecar(source),
            _read_layout_waypoints(source),
            _read_layout_labels(source),
            state.expanded,
            state.collapsed,
            state.chrome,
            _read_layout_routing(source),
            line_styles=styles,
        )
        _invalidate_view_cache(state, key)
        return {"saved": str(sidecar)}

    @app.post("/api/views/{key}/expansion")
    @_locked
    def save_expansion(
        key: str, body: ExpansionRequest, state: AppState = Depends(_get_state)
    ) -> dict[str, str]:
        """Persist a view's expanded/collapsed ids to the layout sidecar.

        Sent whenever the user toggles an in-place expansion or collapses a
        group, so the state survives reloads. Empty lists clear the view's
        entry — the sidecar records deviations only.
        """
        _require_workspace(state)
        if state.current_path is None:
            raise HTTPException(status_code=409, detail="No source file loaded")
        if body.expanded:
            state.expanded[key] = list(dict.fromkeys(body.expanded))
        else:
            state.expanded.pop(key, None)
        if body.collapsed:
            state.collapsed[key] = list(dict.fromkeys(body.collapsed))
        else:
            state.collapsed.pop(key, None)
        _invalidate_view_cache(state, key)
        sidecar = _write_layout_sidecar(
            state.current_path,
            _read_layout_sidecar(state.current_path),
            _read_layout_waypoints(state.current_path),
            _read_layout_labels(state.current_path),
            state.expanded,
            state.collapsed,
            state.chrome,
            _read_layout_routing(state.current_path),
        )
        return {"saved": str(sidecar)}

    def _snapshot_name(name: str) -> str:
        """A layout name with its surrounding space removed, or 422."""
        cleaned = name.strip()
        if not cleaned or len(cleaned) > _SNAPSHOT_NAME_LIMIT:
            raise HTTPException(
                status_code=422,
                detail=f"A layout name needs 1-{_SNAPSHOT_NAME_LIMIT} characters",
            )
        return cleaned

    def _layout_source(state: AppState, key: str) -> Path:
        """The loaded source, after checking the view exists."""
        _find_view(_require_workspace(state), key)
        if state.current_path is None:
            raise HTTPException(status_code=409, detail="No source file loaded")
        return state.current_path

    def _snapshot_list(source: Path, key: str) -> dict[str, list[dict[str, str]]]:
        named = _read_layout_snapshots(source).get(key, {})
        return {
            "layouts": [
                {"name": name, "savedAt": str(named[name].get("savedAt", ""))}
                for name in sorted(named, key=str.casefold)
            ]
        }

    @app.get("/api/views/{key}/layouts")
    def list_snapshots(
        key: str, state: AppState = Depends(_get_state)
    ) -> dict[str, list[dict[str, str]]]:
        """List a view's named layouts, by name."""
        return _snapshot_list(_layout_source(state, key), key)

    @app.post("/api/views/{key}/layouts")
    @_locked
    def save_snapshot(
        key: str, body: SnapshotRequest, state: AppState = Depends(_get_state)
    ) -> dict[str, list[dict[str, str]]]:
        """Keep the view's working layout under a name (PP-197).

        Copies what the sidecar holds for the view now — the client saves
        the working layout first, so that is what is on screen. Allowed in
        Viewer mode, like every other layout write: it arranges the
        diagram, never the model.
        """
        source = _layout_source(state, key)
        name = _snapshot_name(body.name)
        document = _read_layout_document(source)
        snapshots = _read_layout_snapshots(source)
        named = snapshots.setdefault(key, {})
        if name in named and not body.overwrite:
            raise HTTPException(
                status_code=409, detail=f"A layout named {name!r} already exists"
            )
        snapshot: dict[str, Any] = {
            section: document[section][key]
            for section in _SNAPSHOT_SECTIONS
            if isinstance(document.get(section), dict) and key in document[section]
        }
        snapshot["savedAt"] = datetime.now(UTC).isoformat(timespec="seconds")
        named[name] = snapshot
        _write_snapshots(source, snapshots)
        return _snapshot_list(source, key)

    @app.post("/api/views/{key}/layouts/apply")
    @_locked
    def apply_snapshot(
        key: str, body: SnapshotNameRequest, state: AppState = Depends(_get_state)
    ) -> dict[str, str]:
        """Make a named layout the view's working layout.

        Every per-view section is replaced, not merged: a section the
        snapshot does not hold was empty when it was taken, so it is empty
        again. The snapshot itself is left as it was — loading a layout and
        rearranging it changes the working copy only, until saved again.
        """
        source = _layout_source(state, key)
        name = _snapshot_name(body.name)
        snapshot = _read_layout_snapshots(source).get(key, {}).get(name)
        if snapshot is None:
            raise HTTPException(status_code=404, detail=f"No layout named {name!r}")
        document = _read_layout_document(source)
        sections: dict[str, dict[str, Any]] = {}
        for section in _SNAPSHOT_SECTIONS:
            current = document.get(section)
            values = dict(current) if isinstance(current, dict) else {}
            if section in snapshot:
                values[key] = snapshot[section]
            else:
                values.pop(key, None)
            sections[section] = values
        _write_layout_sidecar(
            source,
            sections["views"],
            sections["edges"],
            sections["labels"],
            sections["expanded"],
            sections["collapsed"],
            sections["chrome"],
            sections["routing"],
            sides=sections["sides"],
            line_styles=sections["lineStyle"],
        )
        # Positions are applied to the view in place, so clear the old
        # ones first, exactly as a reset does, then reload every section
        # through the validating readers: the snapshot came from a file.
        view = _find_view(_require_workspace(state), key)
        view.element_views = [
            ve
            for ve in view.element_views
            if ve.x is None and ve.y is None and ve.width is None and ve.height is None
        ]
        _apply_saved_layout(state)
        _invalidate_view_cache(state, key)
        return {"applied": name}

    @app.post("/api/views/{key}/layouts/delete")
    @_locked
    def delete_snapshot(
        key: str, body: SnapshotNameRequest, state: AppState = Depends(_get_state)
    ) -> dict[str, list[dict[str, str]]]:
        """Forget a named layout. The working layout is untouched."""
        source = _layout_source(state, key)
        name = _snapshot_name(body.name)
        snapshots = _read_layout_snapshots(source)
        named = snapshots.get(key, {})
        if name not in named:
            raise HTTPException(status_code=404, detail=f"No layout named {name!r}")
        del named[name]
        if not named:
            snapshots.pop(key, None)
        _write_snapshots(source, snapshots)
        return _snapshot_list(source, key)

    _mount_static(app, static_dir)
    return app


def _mount_static(app: FastAPI, static_dir: Path | None) -> None:
    """Mount the built SPA, or expose a hint if it is not built yet.

    Args:
        app: The application to mount static assets on.
        static_dir: Directory holding the built SPA. When ``None`` the
            packaged ``c4studio/webapp/static`` directory is used.
    """
    if static_dir is None:
        static_dir = Path(str(importlib.resources.files("c4studio.webapp") / "static"))
    if static_dir.is_dir():
        app.mount(
            "/",
            StaticFiles(directory=str(static_dir), html=True),
            name="spa",
        )
    else:

        @app.get("/")
        def spa_not_built() -> dict[str, str]:
            """Explain that the frontend bundle is missing."""
            return {"detail": "frontend not built - run npm run build in frontend/"}


def run_server(
    root: Path,
    initial: Path | None,
    host: str,
    port: int,
    *,
    read_only: bool = False,
    assistant: bool = False,
    dynamic_perspectives: bool = False,
) -> None:
    """Run the web backend with uvicorn.

    Args:
        root: Directory sources are browsed and resolved within.
        initial: Optional source to load eagerly on startup.
        host: Interface to bind to.
        port: TCP port to listen on.
        read_only: Serve in Viewer mode (see :func:`create_app`).
        dynamic_perspectives: Let the server read perspective URLs (see
            :func:`create_app`). Off by default.
        assistant: Enable the assistant route (see :func:`create_app`).
    """
    import uvicorn

    uvicorn.run(
        create_app(
            root,
            initial,
            read_only=read_only,
            assistant=assistant,
            dynamic_perspectives=dynamic_perspectives,
            hosts=allowed_hosts(host),
        ),
        host=host,
        port=port,
        log_level="info",
    )
