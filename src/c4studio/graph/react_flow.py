"""Adapt c4studio views into React Flow-shaped graph data.

The heavy lifting (deciding which elements are visible and collecting the
relationships between them) lives in
:mod:`c4studio.graph.view_graph`. This module re-shapes that graph output
into the node/edge structure the React Flow frontend expects.
"""

from __future__ import annotations

from typing import Any

from c4studio.graph.highlight import MUTED
from c4studio.graph.notation import MARKS, NOTATION
from c4studio.graph.tag_counts import element_tag_counts, relationship_tag_counts
from c4studio.graph.titles import shown_title
from c4studio.graph.view_graph import (
    KIND_COLOURS,
    PREVIOUS_IDS,
    build_view_graph,
    effective_layout,
    implicit_tag,
    layout_engine,
    perspective_names,
    rank_direction,
    shown_properties,
    workspace_icon,
)
from c4studio.icons.images import image_size
from c4studio.models import (
    Relationship,
    RelationshipView,
    View,
    ViewType,
    Workspace,
)

#: What the frontend laid out with before spacing was plumbed through, and
#: still the look of any view that declares no autoLayout.
DEFAULT_RANK_SEPARATION = 90
DEFAULT_NODE_SEPARATION = 60


ReactFlowNode = dict[str, Any]
ReactFlowEdge = dict[str, Any]
ReactFlowData = dict[str, Any]


_SUPPORTED_TYPES = frozenset(
    {
        ViewType.SYSTEM_LANDSCAPE,
        ViewType.SYSTEM_CONTEXT,
        ViewType.CONTAINER,
        ViewType.COMPONENT,
        ViewType.DYNAMIC,
        ViewType.DEPLOYMENT,
        ViewType.FILTERED,
    }
)


def _style_tag_counts(workspace: Workspace) -> dict[str, dict[str, int]]:
    """Model-wide tag counts, implicit tags included (PP-231)."""
    return {
        "element": dict(element_tag_counts(workspace)),
        "relationship": dict(relationship_tag_counts(workspace)),
    }


def is_supported(view: View) -> bool:
    """Return whether a view type produces a meaningful React Flow graph.

    Args:
        view: The view to check.

    Returns:
        ``True`` for ``systemLandscape``, ``systemContext``, ``container``,
        ``component``, ``dynamic``, ``deployment`` and ``filtered`` views;
        ``False`` otherwise.
    """
    return view.type in _SUPPORTED_TYPES


def views_index(workspace: Workspace) -> list[dict[str, Any]]:
    """Return the serialisable index of all views in ``workspace``.

    The DSL ``default`` view (when set) is flagged and listed first so a
    consumer's pick-the-first-view behaviour opens it initially.

    Lives here rather than in ``server.py`` because it is not web-specific:
    ``c4 list-views --json`` serves the VS Code extension from the same
    function, so the CLI and the API cannot drift into disagreeing about
    which view is the default or which types are renderable.
    """
    default_key = workspace.views.configuration.default_view
    entries: list[dict[str, Any]] = [
        {
            "key": view.key,
            "type": view.type.value,
            "title": shown_title(workspace, view),
            "element_id": view.element_id,
            "supported": is_supported(view),
            "default": bool(default_key) and view.key == default_key,
        }
        for view in workspace.views
    ]
    if default_key:
        entries.sort(key=lambda entry: not entry["default"])
    return entries


def _relationship_for(
    workspace: Workspace, source: str, target: str, label: str
) -> Relationship | None:
    """The one declared relationship an edge draws, if it draws exactly one.

    By endpoints, since an unaliased relationship has no id. ``None`` for a
    lifted edge — drawn between ancestors, so no relationship has those
    endpoints — and for one that two relationships share and its label
    cannot tell apart.
    """
    candidates = [
        rel
        for rel in workspace.relationships
        if not rel.linked_relationship_id
        and (rel.source_id, rel.destination_id) == (source, target)
    ]
    if len(candidates) > 1:
        candidates = [rel for rel in candidates if rel.description == label]
    return candidates[0] if len(candidates) == 1 else None


def _edge_for_vertices(
    workspace: Workspace, view: View, rv: RelationshipView, edges: list[ReactFlowEdge]
) -> ReactFlowEdge | None:
    """The one edge a relationship view's bend points belong to, if any.

    A dynamic view's steps are matched by their order. Otherwise by id, and
    failing that by endpoints: a relationship view may name an implied
    relationship, which the graph never draws under its own id but whose
    endpoints are those of the lifted edge that stands in for it. A match
    that is not unique is no match.
    """
    if view.type == ViewType.DYNAMIC:
        if not rv.order.isdigit():
            return None
        found = [edge for edge in edges if edge.get("order") == int(rv.order)]
    else:
        found = [edge for edge in edges if edge["id"] == rv.id]
        if not found:
            rel = next((r for r in workspace.relationships if r.id == rv.id), None)
            if rel is None:
                return None
            pair = (rel.source_id, rel.destination_id)
            found = [edge for edge in edges if (edge["source"], edge["target"]) == pair]
    return found[0] if len(found) == 1 else None


def _attach_vertices(
    workspace: Workspace, view: View, edges: list[ReactFlowEdge]
) -> None:
    """Draw the bend points a workspace JSON stores for a view's lines (PP-220).

    Structurizr keeps them as ``relationships[].vertices`` beside the element
    positions this payload already honours. They become ``waypoints``, the
    same field the layout sidecar fills, and the sidecar is applied after
    this, so a line re-arranged in the Studio keeps that arrangement.
    """
    # Bend points are coordinates in the same layout as the elements: on a
    # view laid out afresh they would bend lines towards nothing.
    if not any(ve.x is not None for ve in view.element_views):
        return
    for rv in view.relationship_views:
        if not rv.vertices:
            continue
        edge = _edge_for_vertices(workspace, view, rv, edges)
        if edge is not None:
            edge["waypoints"] = [[vertex.x, vertex.y] for vertex in rv.vertices]


def _workspace_icon_payload(workspace: Workspace) -> dict[str, Any]:
    """The logo drawn beside the title (PP-237), with its proportions.

    ``aspect`` is width over height, read from the image itself: the
    headless renderer has no DOM to measure it with. Absent when it cannot
    be read (a theme's URL, until ``c4 render`` embeds it), and the
    renderers fall back to a square.
    """
    icon = workspace_icon(workspace)
    if not icon:
        return {}
    logo: dict[str, Any] = {"src": icon}
    size = image_size(icon)
    if size is not None:
        logo["aspect"] = round(size[0] / size[1], 4)
    return {"workspaceIcon": logo}


def react_flow_graph(
    workspace: Workspace,
    view: View,
    expand: set[str] | None = None,
    collapse: set[str] | None = None,
) -> ReactFlowData:
    """Build React Flow ``{nodes, edges}`` data for ``view``.

    Node ``data`` carries everything the graph builder emitted (label, kind,
    technology, description, tags, boundary/expansion flags) plus the kind's
    palette ``color``. Nodes nested inside a boundary group node carry a
    top-level ``parentId``. A ``position`` is included only when the
    underlying view element has stored coordinates; otherwise it is omitted
    so the frontend can run its own auto-layout.

    Args:
        workspace: The workspace the view belongs to.
        view: The view to render.
        expand: For container views, ids of containers to expand in place.
        collapse: Ids of group boundary nodes to collapse to a single node.

    Returns:
        A dict with ``nodes`` and ``edges`` lists in React Flow shape.
    """
    graph_data = build_view_graph(workspace, view, expand, collapse)
    # Element sizes come from a JSON layout (PP-220) or from resizing a box
    # in the Studio (PP-224); boundary sizes already reach the graph's style.
    element_sizes = {
        ve.id: (ve.width, ve.height)
        for ve in view.element_views
        if ve.width is not None and ve.height is not None
    }
    # Structurizr's text size, for the elements a JSON layout placed (PP-228).
    font_sizes = {ve.id: ve.font_size for ve in view.element_views if ve.font_size}

    nodes: list[ReactFlowNode] = []
    for graph_node in graph_data["nodes"]:
        data = dict(graph_node.get("data", {}))
        # Tag-based style backgrounds win over the built-in kind palette.
        data["color"] = data.get("background") or KIND_COLOURS.get(data.get("kind", ""))
        # The tag a style for "all of this kind" names, for the details card
        # when no more specific rule matched (PP-231).
        kind_tag = implicit_tag(data.get("kind", ""))
        if kind_tag:
            data["kindTag"] = kind_tag
        # For the details card (PP-205); only when there are any, so a
        # view without properties sends what it always did.
        element = workspace.find_element(graph_node["id"])
        shown = shown_properties(getattr(element, "properties", {}))
        if shown:
            data["properties"] = shown
        node: ReactFlowNode = {"id": graph_node["id"], "data": data}
        if "parentId" in graph_node:
            node["parentId"] = graph_node["parentId"]
        style = graph_node.get("style")
        if style is not None and "x" in style and "y" in style:
            node["position"] = {"x": style["x"], "y": style["y"]}
        if style is not None and "width" in style and "height" in style:
            node["size"] = {"width": style["width"], "height": style["height"]}
        elif (
            data.get("kind") != "boundary"
            # A collapsed group's stored size is the open box's (PP-417).
            and not data.get("collapsedGroup")
            and graph_node["id"] in element_sizes
        ):
            width, height = element_sizes[graph_node["id"]]
            node["size"] = {"width": width, "height": height}
            if graph_node["id"] in font_sizes:
                data["fontSize"] = font_sizes[graph_node["id"]]
        nodes.append(node)

    edges: list[ReactFlowEdge] = []
    for graph_edge in graph_data["edges"]:
        edge_data = graph_edge.get("data", {})
        edge: ReactFlowEdge = {
            "id": graph_edge["id"],
            "source": graph_edge["source"],
            "target": graph_edge["target"],
            "label": edge_data.get("label", ""),
        }
        if "order" in edge_data:
            edge["order"] = edge_data["order"]
        # Older ids the sidecar may still hold this edge's layout under
        # (PP-198); read by layout_sidecar.saved_for, ignored by the client.
        if PREVIOUS_IDS in graph_edge:
            edge[PREVIOUS_IDS] = graph_edge[PREVIOUS_IDS]
        # Resolved relationship-style paint; absent fields mean "use the
        # renderer's default" (dashed, per upstream Structurizr).
        for field in (
            "color",
            "lineStyle",
            "thickness",
            "opacity",
            "styleRouting",
            NOTATION,
            MARKS,
            MUTED,
        ):
            if field in edge_data:
                edge[field] = edge_data[field]
        if "perspectives" in edge_data:
            edge["perspectives"] = edge_data["perspectives"]
        # The style rules that paint the line, for the details card (PP-230).
        if "matchedStyles" in edge_data:
            edge["matchedStyles"] = edge_data["matchedStyles"]
        if "styleOrigins" in edge_data:
            edge["styleOrigins"] = edge_data["styleOrigins"]
        # Which of ``notes`` a merged line's marker refers to (PP-229).
        if "note" in edge_data:
            edge["note"] = edge_data["note"]
        # What the details card shows for a selected line (PP-205). Absent
        # when the line stands for no single relationship.
        rel = _relationship_for(
            workspace, edge["source"], edge["target"], edge_data.get("label", "")
        )
        if rel is not None:
            edge["relationship"] = {
                "description": rel.description,
                "technology": rel.technology,
                "properties": shown_properties(rel.properties),
            }
        edges.append(edge)
    _attach_vertices(workspace, view, edges)

    # Filtered views carry no layout of their own; inherit the base view's.
    # Spacing a view declares is honoured; a view that declares no
    # autoLayout keeps the viewer's own defaults, so diagrams that never
    # asked for anything do not shift (PP-102).
    layout = effective_layout(workspace, view)
    direction = rank_direction(workspace, view)
    rank_separation = (
        layout.rank_separation if layout is not None else DEFAULT_RANK_SEPARATION
    )
    node_separation = (
        layout.node_separation if layout is not None else DEFAULT_NODE_SEPARATION
    )

    return {
        "nodes": nodes,
        "edges": edges,
        # Derived once in the graph layer so the viewer, the toolbar export
        # and headless render all show the same legend (PP-99).
        "legend": graph_data.get("legend", []),
        # What each merged line's ``[n]`` stands for, keyed in the legend
        # so an exported image can be read without a hover (PP-229).
        "notes": graph_data.get("notes", []),
        # How many elements and lines across the model carry each tag this
        # view's styles matched, so the details card can say how far a
        # recolour reaches before it is made (PP-231).
        "styleTagCounts": _style_tag_counts(workspace),
        # Every name in the model, not just this view's, so the picker
        # offers the same list on every view (PP-173).
        "perspectives": perspective_names(workspace),
        **_workspace_icon_payload(workspace),
        "rankDirection": direction,
        "rankSeparation": rank_separation,
        "nodeSeparation": node_separation,
        # Which engine lays out what has no stored position (PP-277).
        "layoutEngine": layout_engine(workspace, view),
    }
