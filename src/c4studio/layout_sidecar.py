"""Reading and writing the layout sidecar (PP-180).

``<workspace>.layout.json`` holds the arrangement a person made of their
diagrams: dragged positions, resized boundaries, edge waypoints, dragged
label offsets, expanded and collapsed groups, and moved title/legend
chrome. It is per-user UI state, gitignored, and written next to the
source file.

The reading lived inside ``webapp/server.py``, which is why ``c4 render``
knew nothing about any of it and drew a fresh auto-layout instead of the
diagram you arranged. It lives here so the server and the renderer share
one implementation rather than two that drift — the failure this
repository keeps meeting (``dsl.py`` and ``highlight.ts``, the committed
bundle and its source, the legend and the diagram).

**Sections are top-level and additive**, which is the compatibility
contract: a sidecar written by an older version simply has no ``labels``
or ``chrome`` key and still loads. Every reader here returns an empty
mapping for anything it cannot use, because a sidecar is disposable UI
state — a corrupt one must cost you your arrangement, never your render.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

from c4studio.atomic import atomic_write

#: Sections holding ``{view_key: [element_id, ...]}`` lists.
ID_SECTIONS = ("expanded", "collapsed")


def sidecar_path(source: Path) -> Path:
    """Path of the layout sidecar stored next to a workspace source.

    Args:
        source: The workspace's root source file.

    Returns:
        The sidecar path, which need not exist.
    """
    return source.with_name(f"{source.stem}.layout.json")


def read_document(source: Path) -> dict[str, Any]:
    """Read and parse the whole sidecar, or ``{}`` if it is unusable.

    Args:
        source: The workspace's root source file.

    Returns:
        The parsed document, or an empty dict when absent or malformed.
    """
    sidecar = sidecar_path(source)
    if not sidecar.is_file():
        return {}
    try:
        data = json.loads(sidecar.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _is_document(sidecar: Path) -> bool:
    """Whether the file holds a JSON object, whatever is in it."""
    try:
        return isinstance(json.loads(sidecar.read_text(encoding="utf-8")), dict)
    except (OSError, ValueError):
        return False


def _numbers(value: Any, *lengths: int) -> list[int] | None:
    """``value`` as whole numbers, or ``None`` unless it is a list of
    ``lengths`` finite numbers: a file may hold anything."""
    if not isinstance(value, list) or len(value) not in lengths:
        return None
    if not all(isinstance(n, int | float) and math.isfinite(n) for n in value):
        return None
    return [int(n) for n in value]


def read_positions(source: Path) -> dict[str, dict[str, list[int]]]:
    """Read ``{view_key: {element_id: [x, y] | [x, y, w, h]}}``."""
    return _read_points(source, "views", 2, 4, keep_empty=True)


def read_waypoints(source: Path) -> dict[str, dict[str, list[list[int]]]]:
    """Read ``{view_key: {edge_id: [[x, y], ...]}}`` bend points."""
    edges = read_document(source).get("edges")
    if not isinstance(edges, dict):
        return {}
    cleaned: dict[str, dict[str, list[list[int]]]] = {}
    for key, by_edge in edges.items():
        if not isinstance(by_edge, dict):
            continue
        points: dict[str, list[list[int]]] = {}
        for edge_id, pts in by_edge.items():
            if not isinstance(pts, list):
                continue
            bends = [point for p in pts if (point := _numbers(p, 2)) is not None]
            if len(bends) == len(pts):
                points[edge_id] = bends
        if points:
            cleaned[key] = points
    return cleaned


#: The routing modes the ``routing`` section may record. ``orthogonal``: the
#: edge was re-routed by hand (PP-196). ``elk``: it keeps the route the ELK
#: engine drew (PP-278), which the Studio drops when either end moves or a
#: line style is chosen. Both are drawn the same way, as an orthogonal route
#: through the edge's ``edges`` waypoints. An edge without an entry follows
#: the viewer's own line style.
ROUTING_MODES = frozenset({"orthogonal", "elk"})


#: The toolbar's line styles (PP-222), as the ``lineStyle`` section stores
#: them. ``diagram-core``'s ``LINE_STYLES`` is the same list.
LINE_STYLES = frozenset({"bezier", "straight", "step", "smoothstep"})


def read_line_styles(source: Path) -> dict[str, str]:
    """Read ``{view_key: style}``: the line style chosen for each view.

    Chosen in the Studio's toolbar (PP-222) and drawn by every renderer, so
    ``c4 render`` matches the canvas. A view without one is drawn in the
    viewer's own default. Unknown styles are dropped.
    """
    raw = read_document(source).get("lineStyle")
    if not isinstance(raw, dict):
        return {}
    return {
        key: style
        for key, style in raw.items()
        if isinstance(style, str) and style in LINE_STYLES
    }


def read_routing(source: Path) -> dict[str, dict[str, str]]:
    """Read ``{view_key: {edge_id: mode}}`` re-routed edges.

    An edge listed here was re-routed by dragging its segments (PP-196,
    ``"orthogonal"``) or keeps ELK's route (PP-278, ``"elk"``): its
    ``edges`` waypoints are the corners of an orthogonal route, and every
    renderer draws it that way whatever line style is selected.
    Unknown modes are dropped, like anything else a reader cannot use.
    """
    raw = read_document(source).get("routing")
    if not isinstance(raw, dict):
        return {}
    cleaned: dict[str, dict[str, str]] = {}
    for key, by_edge in raw.items():
        if not isinstance(by_edge, dict):
            continue
        modes = {
            edge_id: mode
            for edge_id, mode in by_edge.items()
            if isinstance(mode, str) and mode in ROUTING_MODES
        }
        if modes:
            cleaned[key] = modes
    return cleaned


#: The node sides a re-routed edge's ends may be pinned to (PP-201).
SIDES = frozenset({"top", "right", "bottom", "left"})

#: The ends of an edge a side may be pinned for.
EDGE_ENDS = ("source", "target")


def clean_sides(raw: Any) -> dict[str, dict[str, str]]:
    """Keep the usable part of one view's ``{edge_id: {end: side}}`` map.

    Shared by the reader and the server's save route, so a pin the
    renderer would ignore is never stored either.
    """
    if not isinstance(raw, dict):
        return {}
    cleaned: dict[str, dict[str, str]] = {}
    for edge_id, ends in raw.items():
        if not isinstance(edge_id, str) or not isinstance(ends, dict):
            continue
        pinned = {
            end: side
            for end, side in ends.items()
            if end in EDGE_ENDS and isinstance(side, str) and side in SIDES
        }
        if pinned:
            cleaned[edge_id] = pinned
    return cleaned


def read_sides(source: Path) -> dict[str, dict[str, dict[str, str]]]:
    """Read ``{view_key: {edge_id: {"source"|"target": side}}}`` pins.

    A pinned end of a re-routed edge leaves (or enters) its node through
    that side (PP-201). Only an orthogonally routed edge honours it.
    """
    raw = read_document(source).get("sides")
    if not isinstance(raw, dict):
        return {}
    cleaned: dict[str, dict[str, dict[str, str]]] = {}
    for key, by_edge in raw.items():
        pins = clean_sides(by_edge)
        if pins:
            cleaned[key] = pins
    return cleaned


def read_labels(source: Path) -> dict[str, dict[str, list[int]]]:
    """Read ``{view_key: {edge_id: [dx, dy]}}`` label offsets."""
    return _read_points(source, "labels")


def read_chrome(source: Path) -> dict[str, dict[str, list[int]]]:
    """Read ``{view_key: {"title" | "legend": [x, y]}}`` chrome positions."""
    return _read_points(source, "chrome")


def _read_points(
    source: Path, section: str, *lengths: int, keep_empty: bool = False
) -> dict[str, dict[str, list[int]]]:
    """Read a section of ``{view_key: {name: [x, y]}}`` numbers.

    ``lengths`` are the list lengths accepted, a pair unless given. A view
    left with nothing is dropped unless ``keep_empty``: for positions, an
    empty entry says the view was arranged.
    """
    raw = read_document(source).get(section)
    if not isinstance(raw, dict):
        return {}
    cleaned: dict[str, dict[str, list[int]]] = {}
    for key, by_name in raw.items():
        if not isinstance(by_name, dict):
            continue
        points = {
            name: numbers
            for name, point in by_name.items()
            if (numbers := _numbers(point, *(lengths or (2,)))) is not None
        }
        if points or keep_empty:
            cleaned[key] = points
    return cleaned


def read_ids(source: Path, section: str) -> dict[str, list[str]]:
    """Read a section of ``{view_key: [id, ...]}`` string lists.

    Backs ``expanded`` and ``collapsed``.

    Args:
        source: The workspace's root source file.
        section: The top-level section name.

    Returns:
        Per-view id lists, empty entries dropped.
    """
    raw = read_document(source).get(section)
    if not isinstance(raw, dict):
        return {}
    cleaned: dict[str, list[str]] = {}
    for key, ids in raw.items():
        if isinstance(ids, list):
            wanted = [i for i in ids if isinstance(i, str) and i]
            if wanted:
                cleaned[key] = wanted
    return cleaned


def saved_for[T](saved: dict[str, T], edge: dict[str, Any]) -> T | None:
    """The saved entry for an edge: under its id, else an id it once had.

    An edge whose id changed format (dynamic steps, PP-198) lists its old
    ids under ``previousIds``. Its layout reaches the client under the new
    id, and the client's next save writes it back that way, which is the
    whole migration.
    """
    found = saved.get(edge.get("id", ""))
    if found is not None:
        return found
    for previous in edge.get("previousIds", ()):
        found = saved.get(previous)
        if found is not None:
            return found
    return None


def attach_waypoints(
    data: dict[str, Any], waypoints: dict[str, list[list[int]]]
) -> None:
    """Add saved bend points onto matching edges of a graph payload.

    Edges whose id no longer appears in the view are simply skipped: the
    stale entry stays in the sidecar until that view's layout is saved
    again, and never reaches the client.
    """
    if not waypoints:
        return
    for edge in data.get("edges", []):
        points = saved_for(waypoints, edge)
        if points:
            edge["waypoints"] = [[int(x), int(y)] for x, y in points]


def attach_routing(data: dict[str, Any], routing: dict[str, str]) -> None:
    """Mark re-routed edges of a graph payload with their routing mode.

    Stale ids are skipped, as for waypoints.
    """
    if not routing:
        return
    for edge in data.get("edges", []):
        mode = saved_for(routing, edge)
        if mode in ROUTING_MODES:
            edge["routing"] = mode


def attach_sides(data: dict[str, Any], sides: dict[str, dict[str, str]]) -> None:
    """Add pinned sides onto matching edges of a graph payload.

    Stale ids are skipped, as for waypoints.
    """
    if not sides:
        return
    for edge in data.get("edges", []):
        pins = saved_for(sides, edge)
        if pins:
            edge["sides"] = dict(pins)


def attach_labels(data: dict[str, Any], labels: dict[str, list[int]]) -> None:
    """Add saved label offsets onto matching edges of a graph payload.

    Stale ids are skipped exactly as waypoints are: the entry stays in the
    sidecar until that view's layout is saved again, and never reaches the
    client.
    """
    if not labels:
        return
    for edge in data.get("edges", []):
        offset = saved_for(labels, edge)
        if offset:
            edge["labelOffset"] = [int(offset[0]), int(offset[1])]


#: The per-view sections a named layout (PP-197) captures. A snapshot holds
#: each one's value *for its view* under the same name, so applying it is a
#: copy back into the working sections and nothing needs translating.
SNAPSHOT_SECTIONS = (
    "views",
    "edges",
    "labels",
    "expanded",
    "collapsed",
    "chrome",
    "routing",
    "sides",
    "lineStyle",
)


def read_snapshots(source: Path) -> dict[str, dict[str, dict[str, Any]]]:
    """Read ``{view_key: {name: snapshot}}`` named layouts.

    A snapshot is ``{section: value, "savedAt": iso}`` for the sections in
    :data:`SNAPSHOT_SECTIONS`. Only the outer shape is checked here: what a
    snapshot holds is checked by the section readers once it is applied,
    because applying writes it into the working sections they read.

    Args:
        source: The workspace's root source file.

    Returns:
        Per-view named snapshots, unusable entries dropped.
    """
    raw = read_document(source).get("snapshots")
    if not isinstance(raw, dict):
        return {}
    cleaned: dict[str, dict[str, dict[str, Any]]] = {}
    for key, by_name in raw.items():
        if not isinstance(by_name, dict):
            continue
        named = {
            name: {
                field: value
                for field, value in snapshot.items()
                if field in SNAPSHOT_SECTIONS or field == "savedAt"
            }
            for name, snapshot in by_name.items()
            if isinstance(name, str) and name and isinstance(snapshot, dict)
        }
        if named:
            cleaned[key] = named
    return cleaned


def write_document(
    source: Path,
    views: dict[str, dict[str, list[int]]],
    waypoints: dict[str, dict[str, list[list[int]]]],
    labels: dict[str, dict[str, list[int]]] | None = None,
    expanded: dict[str, list[str]] | None = None,
    collapsed: dict[str, list[str]] | None = None,
    chrome: dict[str, dict[str, list[int]]] | None = None,
    routing: dict[str, dict[str, str]] | None = None,
    snapshots: dict[str, dict[str, dict[str, Any]]] | None = None,
    sides: dict[str, dict[str, dict[str, str]]] | None = None,
    line_styles: dict[str, str] | None = None,
) -> Path:
    """Write every sidecar section, removing the file when nothing is left.

    ``snapshots`` (named layouts, PP-197), ``sides`` and ``line_styles``
    are kept as they are on disk unless given: only their own routes change
    them, and threading a section through every other writer is how it gets
    dropped by the one that forgot.

    The write is atomic, but reading, changing and writing back is not:
    a caller that may run beside another holds a lock around all three. A
    file that cannot be read as a layout is kept as
    ``<stem>.broken.layout.json`` rather than replaced, since it may be
    somebody's arrangement with one bad character in it.
    """
    sidecar = sidecar_path(source)
    if sidecar.is_file() and not _is_document(sidecar):
        sidecar.replace(sidecar.with_name(f"{source.stem}.broken.layout.json"))
    if snapshots is None:
        snapshots = read_snapshots(source)
    if sides is None:
        sides = read_sides(source)
    if line_styles is None:
        line_styles = read_line_styles(source)
    document: dict[str, Any] = {"version": 1, "views": views}
    if waypoints:
        document["edges"] = waypoints
    if labels:
        document["labels"] = labels
    if expanded:
        document["expanded"] = expanded
    if collapsed:
        document["collapsed"] = collapsed
    if chrome:
        document["chrome"] = chrome
    if routing:
        document["routing"] = routing
    if snapshots:
        document["snapshots"] = snapshots
    if sides:
        document["sides"] = sides
    if line_styles:
        document["lineStyle"] = line_styles
    if not any(
        (
            views,
            waypoints,
            labels,
            expanded,
            collapsed,
            chrome,
            routing,
            snapshots,
            sides,
            line_styles,
        )
    ):
        sidecar.unlink(missing_ok=True)
        return sidecar
    atomic_write(sidecar, json.dumps(document, indent=2, sort_keys=True))
    return sidecar
