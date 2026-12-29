"""What is drawn: the workspace, its views and their graphs."""

from __future__ import annotations

import dataclasses
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query

from c4studio import layout_sidecar
from c4studio.graph import react_flow
from c4studio.graph.view_graph import (
    workspace_icon,
)
from c4studio.impact import analyse as analyse_impact
from c4studio.impact import family as impact_family
from c4studio.impact import to_dict as impact_to_dict
from c4studio.webapp import model_graph
from c4studio.webapp.paths import relative_or_name
from c4studio.webapp.perspectives import refresh_values
from c4studio.webapp.state import (
    AppState,
    GraphKey,
    cache_graph,
    cached_graph,
    find_view,
    get_state,
    require_workspace,
)

router = APIRouter()


@router.get("/api/workspace")
def get_workspace(state: AppState = Depends(get_state)) -> dict[str, Any]:
    """Return the full loaded workspace as a JSON-safe dict.

    Memoised because ``asdict`` walks and copies the whole model. It is
    not the expense the roadmap assumed — 0.85 ms on a hedge_fund-sized
    workspace, and 47 ms at 11,400 elements where *parsing* the same
    file costs 340 ms — but it grows with the model, and the cache
    costs ten lines and is dropped wherever the graph cache is.
    """
    epoch = state.epoch
    workspace = require_workspace(state)
    cached = state.workspace_cache
    if cached is not None:
        return cached
    data = dataclasses.asdict(workspace)
    _show_folders(data, state.root)
    # The logo the top bar shows (PP-237), resolved here so the
    # client need not repeat the theme-then-workspace style order.
    data["icon"] = workspace_icon(workspace) or None
    if epoch == state.epoch:
        state.workspace_cache = data
    return data


def _show_folders(holder: dict[str, Any], root: Path) -> None:
    """Give each document's folder as the client names it: from the served
    folder, or empty when it is outside, where no image is served from."""
    documentation = holder.get("documentation") or {}
    for kind in ("sections", "decisions"):
        for entry in documentation.get(kind, ()):
            if not entry["folder"]:
                continue
            folder = Path(entry["folder"])
            entry["folder"] = (
                relative_or_name(folder, root) if folder.is_relative_to(root) else ""
            )
    for kind in ("software_systems", "containers", "components"):
        for child in holder.get(kind, ()):
            _show_folders(child, root)


@router.get("/api/views")
def get_views(state: AppState = Depends(get_state)) -> list[dict[str, Any]]:
    """Return the index of all views in the loaded workspace."""
    workspace = require_workspace(state)
    return react_flow.views_index(workspace)


@router.get("/api/model/graph")
def get_model_graph(
    level: str = "containers", state: AppState = Depends(get_state)
) -> dict[str, Any]:
    """Return the full-model explorer graph at the given level.

    ``level`` is one of ``systems``, ``containers`` or ``components``
    and controls how deep the element hierarchy is exploded. The
    payload also carries a flat element search index, the declared
    relationships and an element-to-view-keys membership map.
    """
    epoch = state.epoch
    workspace = require_workspace(state)
    if level not in model_graph.LEVELS:
        raise HTTPException(
            status_code=400,
            detail=f"level must be one of {', '.join(model_graph.LEVELS)}",
        )
    cache_key: GraphKey = ("", (level,), ())
    cached = cached_graph(state, cache_key)
    if cached is not None:
        return cached
    return cache_graph(
        state, cache_key, model_graph.model_graph(workspace, level), epoch
    )


@router.get("/api/views/{key}/graph")
def get_view_graph(
    key: str,
    expand: Annotated[list[str] | None, Query()] = None,
    collapse: Annotated[list[str] | None, Query()] = None,
    state: AppState = Depends(get_state),
) -> dict[str, Any]:
    """Return React Flow graph data for the view with ``key``.

    ``expand`` names an element to expand in place, and ``collapse`` a
    group node to collapse; each is repeated for several, since a
    group's name may hold a comma. Omitting a parameter (as opposed to sending it empty) applies the state saved
    in the layout sidecar, and the payload echoes what was applied as
    ``expandedIds``/``collapsedIds`` so clients can seed their toggles.
    """
    epoch = state.epoch
    workspace = require_workspace(state)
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
    cached = cached_graph(state, cache_key)
    if cached is not None:
        return cached
    view = find_view(workspace, key)
    data = react_flow.react_flow_graph(
        workspace, view, expand_ids or None, collapse_ids or None
    )
    layout_sidecar.attach_waypoints(data, state.waypoints.get(key, {}))
    layout_sidecar.attach_routing(data, state.routing.get(key, {}))
    layout_sidecar.attach_sides(data, state.sides.get(key, {}))
    layout_sidecar.attach_labels(data, state.labels.get(key, {}))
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
    return cache_graph(state, cache_key, data, epoch)


@router.get("/api/impact/{element_id}")
def element_impact(
    element_id: str,
    depth: int | None = None,
    state: AppState = Depends(get_state),
) -> dict[str, Any]:
    """What else is involved when ``element_id`` changes (PP-193).

    The same answer as ``c4 impact --json``, plus the element's
    ``family`` — what contains it and what it contains — so the page
    can mark whatever a view draws in its place. A read, so Viewer
    may ask too.
    """
    workspace = require_workspace(state)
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


@router.get("/api/perspectives/{name}/values")
async def perspective_values(
    name: str, state: AppState = Depends(get_state)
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
    workspace = require_workspace(state)
    return {"values": await refresh_values(workspace, name)}
