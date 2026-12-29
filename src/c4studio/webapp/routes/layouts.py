"""How a view is arranged, which is all saved in the layout file."""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from c4studio import layout_sidecar
from c4studio.graph.view_graph import (
    apply_positions,
    apply_sizes,
    group_members,
)
from c4studio.models import View, Workspace
from c4studio.webapp.bodies import (
    ExpansionRequest,
    LayoutRequest,
    LineStyleRequest,
    SnapshotNameRequest,
    SnapshotRequest,
)
from c4studio.webapp.reload import apply_saved_layout
from c4studio.webapp.state import (
    AppState,
    find_view,
    get_state,
    invalidate_view_cache,
    locked,
    require_workspace,
)

router = APIRouter()


def _keep_collapsed(
    workspace: Workspace,
    view: View,
    expanded: set[str],
    collapsed: list[str],
    positions: dict[str, tuple[int, int]],
    sizes: dict[str, tuple[int, int]],
) -> None:
    """Add what collapsed groups hide to a save of the whole view (PP-417).

    The page sends what it draws, which leaves out a collapsed group's
    members and the size the group has when open. Both are kept from before,
    moved as far as the group was.
    """
    before = {ve.id: ve for ve in view.element_views}
    for group in collapsed:
        placed = positions.get(group)
        if placed is None:
            continue  # inside another collapsed group, which sees to it
        sizes.pop(group, None)
        was = before.get(group)
        dx = dy = 0
        if was is not None:
            if was.x is not None and was.y is not None:
                dx, dy = placed[0] - was.x, placed[1] - was.y
            if was.width and was.height:
                sizes[group] = (was.width, was.height)
        for member in group_members(workspace, view, expanded, group):
            at = before.get(member)
            if member in positions or at is None or at.x is None or at.y is None:
                continue
            positions[member] = (at.x + dx, at.y + dy)
            if at.width and at.height:
                sizes[member] = (at.width, at.height)


@router.post("/api/views/{key}/layout")
@locked
def save_layout(
    key: str, body: LayoutRequest, state: AppState = Depends(get_state)
) -> dict[str, str]:
    """Persist node positions for a view to the layout sidecar.

    The sidecar (``<source>.layout.json``) holds a compact
    ``{view_key: {element_id: [x, y]}}`` mapping, merged per view and
    re-applied whenever the workspace is (re)loaded.
    """
    workspace = require_workspace(state)
    if state.current_path is None:
        raise HTTPException(status_code=409, detail="No source file loaded")
    view = find_view(workspace, key)
    positions = dict(body.positions)
    sizes = dict(body.sizes)
    _keep_collapsed(
        workspace,
        view,
        set(state.expanded.get(key, [])),
        state.collapsed.get(key, []),
        positions,
        sizes,
    )
    apply_positions(view, positions)
    apply_sizes(view, sizes)
    # The save is the whole view: a placed element sent without a size
    # is drawn at its text's size again (PP-224), as the sidecar it is
    # about to be written to says.
    for element_view in view.element_views:
        if element_view.id in positions and element_view.id not in sizes:
            element_view.width = element_view.height = None
    invalidate_view_cache(state, key)

    saved = layout_sidecar.read_positions(state.current_path)
    entries: dict[str, list[int]] = {
        eid: [int(x), int(y)] for eid, (x, y) in positions.items()
    }
    for eid, (width, height) in sizes.items():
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
    all_waypoints = layout_sidecar.read_waypoints(state.current_path)
    if bends:
        all_waypoints[key] = bends
    else:
        all_waypoints.pop(key, None)
    state.waypoints = all_waypoints

    # Same shape of rule: only re-routed edges are recorded.
    modes = {
        edge_id: mode
        for edge_id, mode in body.routing.items()
        if mode in layout_sidecar.ROUTING_MODES
    }
    all_routing = layout_sidecar.read_routing(state.current_path)
    if modes:
        all_routing[key] = modes
    else:
        all_routing.pop(key, None)
    state.routing = all_routing

    # A pin only means something on a re-routed edge, so it is kept
    # for those alone.
    pins = {
        edge_id: ends
        for edge_id, ends in layout_sidecar.clean_sides(body.sides).items()
        if edge_id in modes
    }
    all_sides = layout_sidecar.read_sides(state.current_path)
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
    all_labels = layout_sidecar.read_labels(state.current_path)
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

    sidecar = layout_sidecar.write_document(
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


@router.delete("/api/views/{key}/layout")
@locked
def delete_layout(key: str, state: AppState = Depends(get_state)) -> dict[str, str]:
    """Discard saved positions for a view (back to auto-layout)."""
    workspace = require_workspace(state)
    if state.current_path is None:
        raise HTTPException(status_code=409, detail="No source file loaded")
    view = find_view(workspace, key)
    view.element_views = [
        ve
        for ve in view.element_views
        if ve.x is None and ve.y is None and ve.width is None and ve.height is None
    ]
    invalidate_view_cache(state, key)

    saved = layout_sidecar.read_positions(state.current_path)
    all_waypoints = layout_sidecar.read_waypoints(state.current_path)
    all_labels = layout_sidecar.read_labels(state.current_path)
    all_routing = layout_sidecar.read_routing(state.current_path)
    all_sides = layout_sidecar.read_sides(state.current_path)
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
        layout_sidecar.write_document(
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


@router.put("/api/views/{key}/line-style")
@locked
def save_line_style(
    key: str, body: LineStyleRequest, state: AppState = Depends(get_state)
) -> dict[str, str]:
    """Save the view's line style, so ``c4 render`` draws it (PP-222).

    Allowed in Viewer mode, like every other layout write: it is how the
    diagram is drawn, never the model. Reset layout keeps it — that
    returns the arrangement to auto-layout, and the style is not part of
    the arrangement.
    """
    source = _layout_source(state, key)
    if body.style is not None and body.style not in layout_sidecar.LINE_STYLES:
        raise HTTPException(
            status_code=422, detail=f"Unknown line style {body.style!r}"
        )
    styles = layout_sidecar.read_line_styles(source)
    if body.style is None:
        styles.pop(key, None)
    else:
        styles[key] = body.style
    state.line_styles = styles
    sidecar = layout_sidecar.write_document(
        source,
        layout_sidecar.read_positions(source),
        layout_sidecar.read_waypoints(source),
        layout_sidecar.read_labels(source),
        state.expanded,
        state.collapsed,
        state.chrome,
        layout_sidecar.read_routing(source),
        line_styles=styles,
    )
    invalidate_view_cache(state, key)
    return {"saved": str(sidecar)}


@router.post("/api/views/{key}/expansion")
@locked
def save_expansion(
    key: str, body: ExpansionRequest, state: AppState = Depends(get_state)
) -> dict[str, str]:
    """Persist a view's expanded/collapsed ids to the layout sidecar.

    Sent whenever the user toggles an in-place expansion or collapses a
    group, so the state survives reloads. Empty lists clear the view's
    entry — the sidecar records deviations only.
    """
    require_workspace(state)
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
    invalidate_view_cache(state, key)
    sidecar = layout_sidecar.write_document(
        state.current_path,
        layout_sidecar.read_positions(state.current_path),
        layout_sidecar.read_waypoints(state.current_path),
        layout_sidecar.read_labels(state.current_path),
        state.expanded,
        state.collapsed,
        state.chrome,
        layout_sidecar.read_routing(state.current_path),
    )
    return {"saved": str(sidecar)}


#: Longest name a saved layout may have; it is shown in a menu.
_SNAPSHOT_NAME_LIMIT = 80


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
    find_view(require_workspace(state), key)
    if state.current_path is None:
        raise HTTPException(status_code=409, detail="No source file loaded")
    return state.current_path


def _write_snapshots(
    source: Path, snapshots: dict[str, dict[str, dict[str, Any]]]
) -> None:
    """Rewrite the sidecar with new named layouts and every other section."""
    layout_sidecar.write_document(
        source,
        layout_sidecar.read_positions(source),
        layout_sidecar.read_waypoints(source),
        layout_sidecar.read_labels(source),
        layout_sidecar.read_ids(source, "expanded"),
        layout_sidecar.read_ids(source, "collapsed"),
        layout_sidecar.read_chrome(source),
        layout_sidecar.read_routing(source),
        snapshots,
    )


def _snapshot_list(source: Path, key: str) -> dict[str, list[dict[str, str]]]:
    named = layout_sidecar.read_snapshots(source).get(key, {})
    return {
        "layouts": [
            {"name": name, "savedAt": str(named[name].get("savedAt", ""))}
            for name in sorted(named, key=str.casefold)
        ]
    }


@router.get("/api/views/{key}/layouts")
def list_snapshots(
    key: str, state: AppState = Depends(get_state)
) -> dict[str, list[dict[str, str]]]:
    """List a view's named layouts, by name."""
    return _snapshot_list(_layout_source(state, key), key)


@router.post("/api/views/{key}/layouts")
@locked
def save_snapshot(
    key: str, body: SnapshotRequest, state: AppState = Depends(get_state)
) -> dict[str, list[dict[str, str]]]:
    """Keep the view's working layout under a name (PP-197).

    Copies what the sidecar holds for the view now — the client saves
    the working layout first, so that is what is on screen. Allowed in
    Viewer mode, like every other layout write: it arranges the
    diagram, never the model.
    """
    source = _layout_source(state, key)
    name = _snapshot_name(body.name)
    document = layout_sidecar.read_document(source)
    snapshots = layout_sidecar.read_snapshots(source)
    named = snapshots.setdefault(key, {})
    if name in named and not body.overwrite:
        raise HTTPException(
            status_code=409, detail=f"A layout named {name!r} already exists"
        )
    snapshot: dict[str, Any] = {
        section: document[section][key]
        for section in layout_sidecar.SNAPSHOT_SECTIONS
        if isinstance(document.get(section), dict) and key in document[section]
    }
    snapshot["savedAt"] = datetime.now(UTC).isoformat(timespec="seconds")
    named[name] = snapshot
    _write_snapshots(source, snapshots)
    return _snapshot_list(source, key)


@router.post("/api/views/{key}/layouts/apply")
@locked
def apply_snapshot(
    key: str, body: SnapshotNameRequest, state: AppState = Depends(get_state)
) -> dict[str, str]:
    """Make a named layout the view's working layout.

    Every per-view section is replaced, not merged: a section the
    snapshot does not hold was empty when it was taken, so it is empty
    again. The snapshot itself is left as it was — loading a layout and
    rearranging it changes the working copy only, until saved again.
    """
    source = _layout_source(state, key)
    name = _snapshot_name(body.name)
    snapshot = layout_sidecar.read_snapshots(source).get(key, {}).get(name)
    if snapshot is None:
        raise HTTPException(status_code=404, detail=f"No layout named {name!r}")
    document = layout_sidecar.read_document(source)
    sections: dict[str, dict[str, Any]] = {}
    for section in layout_sidecar.SNAPSHOT_SECTIONS:
        current = document.get(section)
        values = dict(current) if isinstance(current, dict) else {}
        if section in snapshot:
            values[key] = snapshot[section]
        else:
            values.pop(key, None)
        sections[section] = values
    layout_sidecar.write_document(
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
    view = find_view(require_workspace(state), key)
    view.element_views = [
        ve
        for ve in view.element_views
        if ve.x is None and ve.y is None and ve.width is None and ve.height is None
    ]
    apply_saved_layout(state)
    invalidate_view_cache(state, key)
    return {"applied": name}


@router.post("/api/views/{key}/layouts/delete")
@locked
def delete_snapshot(
    key: str, body: SnapshotNameRequest, state: AppState = Depends(get_state)
) -> dict[str, list[dict[str, str]]]:
    """Forget a named layout. The working layout is untouched."""
    source = _layout_source(state, key)
    name = _snapshot_name(body.name)
    snapshots = layout_sidecar.read_snapshots(source)
    named = snapshots.get(key, {})
    if name not in named:
        raise HTTPException(status_code=404, detail=f"No layout named {name!r}")
    del named[name]
    if not named:
        snapshots.pop(key, None)
    _write_snapshots(source, snapshots)
    return _snapshot_list(source, key)
