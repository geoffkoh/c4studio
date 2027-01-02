"""Translate a c4studio View into graph data for the web frontend.

Visibility follows Structurizr view semantics: each view type exposes only
the elements at its abstraction level (a system context view never shows
containers), scoped to the view's subject element. Relationships whose
endpoints are not directly visible are "lifted" to their nearest visible
ancestor so, for example, a ``person -> container`` relationship still
produces a ``person -> system`` edge on a context diagram.

For container and component views the scoped element is emitted as a
``boundary`` group node and its direct children carry a ``parentId`` so the
frontend can nest them inside the boundary, matching C4 rendering
conventions.
"""

from __future__ import annotations

import re
from collections.abc import Collection, Iterable, Mapping
from typing import Any

from c4studio.graph.highlight import highlight
from c4studio.graph.notation import (
    BADGES,
    BADGES_COLOUR,
    BADGES_STYLE,
    BOUNDARY_TYPE,
    ELEMENT_MARKS,
    ELEMENT_STYLE,
    FILL_PATTERN,
    GLYPH,
    GLYPHS_HIDE,
    HIGHLIGHT,
    LEGEND_MODE,
    MARKS,
    NOTATION,
    RELATIONSHIP_MARKS,
    RELATIONSHIP_STYLE,
    TAGS_PROTECTED,
    TAGS_SHOW,
    TYPE,
    VIEW_SETTINGS,
    WORKSPACE_SETTINGS,
    apply_style,
    badge_look,
    over_sign,
    read_settings,
    tags_shown,
    with_identifier,
)
from c4studio.icons.images import paints_in_current_color
from c4studio.models import (
    AutomaticLayout,
    ColorScheme,
    Component,
    Container,
    CustomElement,
    DeploymentNode,
    ElementStyle,
    FilterMode,
    IconPosition,
    Location,
    Person,
    Perspective,
    RankDirection,
    Relationship,
    RelationshipStyle,
    Routing,
    SoftwareSystem,
    View,
    ViewElement,
    ViewType,
    Workspace,
    endpoint_group,
    step_ends,
)
from c4studio.models.replication import replicated_relationships
from c4studio.themes import theme_styles

# Rank direction as dagre and Mermaid both spell it.
_RANK_DIRECTIONS: dict[RankDirection, str] = {
    RankDirection.TOP_BOTTOM: "TB",
    RankDirection.BOTTOM_TOP: "BT",
    RankDirection.LEFT_RIGHT: "LR",
    RankDirection.RIGHT_LEFT: "RL",
}


GraphNode = dict[str, Any]
GraphEdge = dict[str, Any]
GraphData = dict[str, list[Any]]

_Element = Person | SoftwareSystem | Container | Component | CustomElement


# Element-kind palette. Kept in Python so the JS bridge stays a thin shell
# and so tests can assert against it.
KIND_COLOURS: dict[str, str] = {
    "person": "#0d47a1",
    "person-external": "#546e7a",
    "system": "#1976d2",
    "system-external": "#90a4ae",
    "container": "#43a047",
    "component": "#fb8c00",
    "custom": "#7b1fa2",
    "boundary": "#90a4ae",
    "group": "#78909c",
    "infrastructure": "#607d8b",
    "container-instance": "#43a047",
    "system-instance": "#1976d2",
}


def _is_external(location: Location, tags: list[str]) -> bool:
    """Whether an element is external, via location or an "external" tag.

    Structurizr models commonly mark externals with a tag such as
    ``External System`` rather than the ``location`` property, so both are
    honoured.
    """
    if location == Location.EXTERNAL:
        return True
    return any("external" in tag.lower() for tag in tags)


def _person_kind(p: Person) -> str:
    return "person-external" if _is_external(p.location, p.tags) else "person"


def _system_kind(s: SoftwareSystem) -> str:
    return "system-external" if _is_external(s.location, s.tags) else "system"


def _parent_ids(workspace: Workspace) -> dict[str, str]:
    """Map each container/component id to its parent element's id."""
    parents: dict[str, str] = {}
    for s in workspace.software_systems:
        for c in s.containers:
            parents[c.id] = s.id
            for comp in c.components:
                parents[comp.id] = c.id
    return parents


def _ancestry(eid: str, parents: dict[str, str]) -> list[str]:
    """Return ``eid`` followed by its ancestors, innermost first.

    Stops at an element already met: imported JSON may give two elements
    one id, which can make an element its own ancestor (PP-344).
    """
    chain = [eid]
    while (parent := parents.get(chain[-1])) is not None and parent not in chain:
        chain.append(parent)
    return chain


def _lift_to(eid: str, allowed: set[str], parents: dict[str, str]) -> str | None:
    """Return the most specific ancestor of ``eid`` present in ``allowed``."""
    for ancestor in _ancestry(eid, parents):
        if ancestor in allowed:
            return ancestor
    return None


def _related_peers(
    workspace: Workspace,
    scope_id: str,
    allowed: Iterable[str],
    parents: dict[str, str],
    include_scope_level: bool,
) -> set[str]:
    """Return peers outside the scope that relate to elements inside it.

    For each relationship crossing the scope boundary, the outside endpoint
    is lifted to the most specific allowed element and only that element is
    added — so a relationship declared against a container surfaces that
    container, not additionally its parent system (which would float
    unconnected once edges attach to the container).

    Args:
        workspace: The workspace being rendered.
        scope_id: The view's subject element.
        allowed: Ids of elements permitted to appear as peers in this view.
        parents: Child-to-parent id mapping.
        include_scope_level: Whether relationships declared against the
            scope element itself (rather than a descendant) count. True for
            context views, where the scope is itself a node; False where
            the scope renders as a boundary and such edges cannot attach.
    """
    allowed_set = set(allowed)
    peers: set[str] = set()
    for rel in workspace.relationships:
        endpoints = (
            (rel.source_id, rel.destination_id),
            (rel.destination_id, rel.source_id),
        )
        for inner, outer in endpoints:
            if scope_id not in _ancestry(inner, parents):
                continue
            if not include_scope_level and inner == scope_id:
                continue
            if scope_id in _ancestry(outer, parents):
                continue
            lifted = _lift_to(outer, allowed_set, parents)
            if lifted is not None:
                peers.add(lifted)
    return peers


def _default_ids(workspace: Workspace, view: View, parents: dict[str, str]) -> set[str]:
    """Return the default visible ids for a view (``include *`` semantics).

    Each view type exposes only the elements at its abstraction level; when
    the view has a scope element, peers are those with a relationship into
    the scope, surfaced at the level the relationship was declared.
    """
    scope = view.element_id
    people = [p.id for p in workspace.people]
    systems = [s.id for s in workspace.software_systems]

    if view.type == ViewType.SYSTEM_LANDSCAPE:
        return set(people) | set(systems)

    if view.type == ViewType.SYSTEM_CONTEXT:
        allowed = people + [sid for sid in systems if sid != scope]
        if not scope:
            return set(allowed)
        ids = _related_peers(
            workspace, scope, allowed, parents, include_scope_level=True
        )
        ids.add(scope)
        return ids

    if view.type == ViewType.CONTAINER:
        ids = set()
        for s in workspace.software_systems:
            if s.id == scope:
                ids.update(c.id for c in s.containers)
        allowed = people + [sid for sid in systems if sid != scope]
        if scope:
            ids |= _related_peers(
                workspace, scope, allowed, parents, include_scope_level=False
            )
        else:
            ids.update(allowed)
        return ids

    if view.type == ViewType.COMPONENT:
        ids = set()
        parent_system_id = parents.get(scope, "")
        allowed = list(people)
        for s in workspace.software_systems:
            if s.id != parent_system_id:
                allowed.append(s.id)
            for c in s.containers:
                if c.id == scope:
                    ids.update(comp.id for comp in c.components)
                else:
                    allowed.append(c.id)
        if scope:
            ids |= _related_peers(
                workspace, scope, allowed, parents, include_scope_level=False
            )
        else:
            ids.update(allowed)
        return ids

    if view.type == ViewType.CUSTOM:
        return {c.id for c in workspace.custom_elements}

    return set()


def _visible_ids(workspace: Workspace, view: View) -> set[str]:
    """Return the ids of elements visible in ``view``.

    ``include *`` means the view type's defaults, and naming elements beside
    it adds them, as upstream's ``StaticViewContentParser`` does. Elements
    named on their own are the whole view; a view that includes nothing
    falls back to the defaults. Exclusions always apply last.

    A custom view holds custom elements only, whatever it names, as
    upstream's ``CustomView.checkElementCanBeAdded`` has it. Any other view
    holds the custom elements it names; ``include *`` adds none there.
    """
    visible = set(view.included_ids)
    if view.include_all or not visible:
        visible |= _default_ids(workspace, view, _parent_ids(workspace))
    if view.type == ViewType.CUSTOM:
        visible &= {c.id for c in workspace.custom_elements}
    return visible - set(view.excluded_ids)


def _lift(eid: str, visible: set[str], parents: dict[str, str]) -> str | None:
    """Return the nearest visible ancestor of ``eid`` (or ``eid`` itself)."""
    for ancestor in _ancestry(eid, parents):
        if ancestor in visible:
            return ancestor
    return None


def _node(
    eid: str,
    element: _Element,
    kind: str,
    x: int | None = None,
    y: int | None = None,
    parent_id: str | None = None,
) -> GraphNode:
    """Build a graph node descriptor.

    Positions are stored under ``style.x``/``style.y``; when absent the
    frontend layout engine places the node. ``parentId`` marks the node as a
    child of a boundary group node.

    A custom element's ``metadata`` travels as its ``technology``: it is the
    bracketed line, where the others have their kind and technology.
    """
    node: GraphNode = {
        "id": eid,
        "data": {
            "label": element.name,
            "kind": kind,
            "technology": (
                element.metadata
                if isinstance(element, CustomElement)
                else getattr(element, "technology", "")
            ),
            "description": element.description,
            "tags": list(element.tags),
        },
    }
    if parent_id is not None:
        node["parentId"] = parent_id
    if x is not None and y is not None:
        node["style"] = {"x": x, "y": y}
    return node


def _boundary_scope(
    workspace: Workspace, view: View
) -> tuple[str, SoftwareSystem | Container] | None:
    """Return the (id, element) rendered as this view's boundary, if any."""
    if view.type == ViewType.CONTAINER:
        for s in workspace.software_systems:
            if s.id == view.element_id:
                return s.id, s
    elif view.type == ViewType.COMPONENT:
        for s in workspace.software_systems:
            for c in s.containers:
                if c.id == view.element_id:
                    return c.id, c
    return None


def _group_ends(nodes: list[GraphNode]) -> tuple[dict[str, str], dict[str, str]]:
    """Group boundary node per group path, and every node's parent.

    A path drawn under more than one parent (the same group name in two
    systems) resolves to the first, in node order.
    """
    groups: dict[str, str] = {}
    node_parents: dict[str, str] = {}
    for node in nodes:
        if node.get("parentId"):
            node_parents[node["id"]] = node["parentId"]
        path = node["data"].get("groupPath")
        if isinstance(path, str):
            groups.setdefault(path, node["id"])
    return groups, node_parents


def _lift_group(path: str, groups: dict[str, str]) -> str | None:
    """The boundary a group end is drawn to: the group's own, or the
    nearest enclosing group's when the view does not draw it."""
    while True:
        if path in groups:
            return groups[path]
        if "/" not in path:
            return None
        path = path.rsplit("/", 1)[0]


def _edges(
    workspace: Workspace,
    visible: set[str],
    parents: dict[str, str],
    excluded_relationship_ids: set[str] | None = None,
    nodes: list[GraphNode] | None = None,
) -> list[GraphEdge]:
    """Build edges between visible nodes, lifting endpoints to ancestors.

    Lifted duplicates collapse into a single implied edge per (source,
    target) pair; distinct direct relationships between the same pair are
    kept (e.g. separate "Reads" and "Writes" relationships).

    A ``group:<path>`` end (PP-289) is drawn to that group's boundary in
    ``nodes``, or the nearest enclosing group's, and left out when the
    view draws neither, or when the other end sits inside that boundary.
    """
    groups, node_parents = _group_ends(nodes or [])

    def end(eid: str) -> str | None:
        path = endpoint_group(eid)
        if path is None:
            return _lift(eid, visible, parents)
        return _lift_group(path, groups)

    def inside(eid: str, boundary: str) -> bool:
        at: str | None = eid
        while at is not None:
            if at == boundary:
                return True
            at = node_parents.get(at)
        return False

    excluded = excluded_relationship_ids or set()
    styles = _relationship_styles(workspace)
    edges: list[GraphEdge] = []
    seen_pairs: set[tuple[str, str]] = set()
    seen_direct: set[tuple[str, str, str]] = set()
    pair_counts: dict[tuple[str, str], int] = {}
    for rel in workspace.relationships:
        # Implied (linked) relationships duplicate what endpoint lifting
        # already infers; rendering both would double the edge.
        if rel.linked_relationship_id:
            continue
        if rel.id and rel.id in excluded:
            continue
        src = end(rel.source_id)
        dst = end(rel.destination_id)
        if src is None or dst is None or src == dst:
            continue
        to_group = endpoint_group(rel.source_id) or endpoint_group(rel.destination_id)
        if to_group is not None and (inside(src, dst) or inside(dst, src)):
            continue
        lifted = src != rel.source_id or dst != rel.destination_id
        if lifted:
            if (src, dst) in seen_pairs:
                continue
        else:
            key = (src, dst, rel.description)
            if key in seen_direct:
                continue
            seen_direct.add(key)
        seen_pairs.add((src, dst))
        label, technology = _edge_text(styles, rel)
        edges.append(
            {
                "id": rel.id or _pair_edge_id(src, dst, pair_counts),
                "source": src,
                "target": dst,
                "data": {
                    "label": label,
                    "technology": technology,
                    **_edge_paint(styles, rel),
                    **({} if lifted else _edge_facts(rel)),
                },
            }
        )
    return edges


#: Edge key listing ids the same edge was saved under by older versions,
#: so a layout sidecar keyed by one still applies; the next save rewrites
#: it under the current id (``layout_sidecar.saved_for``).
PREVIOUS_IDS = "previousIds"


def _pair_edge_id(src: str, dst: str, counts: dict[tuple[str, str], int]) -> str:
    """Stable id for an edge that has no relationship id of its own.

    Numbered per endpoint pair rather than by position in the edge list, so
    an unrelated relationship appearing elsewhere in the view does not
    renumber this edge. Persisted layout (waypoints) is keyed by edge id,
    so the id has to survive edits that do not touch this pair.
    """
    index = counts.get((src, dst), 0)
    counts[(src, dst)] = index + 1
    return f"{src}__{dst}__{index}"


def _stored_positions(view: View) -> dict[str, tuple[int, int]]:
    """Positions persisted on the view's ViewElements, keyed by element id."""
    return {
        ve.id: (ve.x, ve.y)
        for ve in view.element_views
        if ve.x is not None and ve.y is not None
    }


# Implicit Structurizr tag per node kind, used for tag-based style matching.
_IMPLICIT_TAGS: dict[str, str] = {
    "person": "Person",
    "person-external": "Person",
    "system": "Software System",
    "system-external": "Software System",
    "container": "Container",
    "component": "Component",
    "infrastructure": "Infrastructure Node",
    "container-instance": "Container Instance",
    "system-instance": "Software System Instance",
}


#: The implicit tag of what an instance instantiates. Upstream's renderer
#: styles an instance with that element's tags as well as its own
#: (``getAllTagsForElement`` in structurizr-workspace.js), so
#: ``element "Container"`` paints container instances too (PP-268). The
#: custom tags already travel in the node's ``tags``; only the implicit one,
#: never stored, has to be added here. Styling only: filtered views and the
#: details card keep reading the instance's real tags.
_INSTANCE_BASE_TAGS: dict[str, tuple[str, ...]] = {
    "container-instance": ("Container",),
    "system-instance": ("Software System",),
}


#: The element style upstream takes the workspace logo from: no element
#: carries the tag, the style exists only for its ``icon`` (PP-237).
#: structurizr-application 2026.02.01 replaced ``branding { logo }`` with it.
WORKSPACE_ICON_TAG = "Workspace:Icon"


def workspace_icon(workspace: Workspace) -> str:
    """The workspace's logo: the ``Workspace:Icon`` style's icon, or ``""``.

    Resolved as any style is: theme rules first, then the workspace's own,
    the last to set an icon winning; ``dark`` variants are skipped, as the
    viewer paints one scheme. A file is already a ``data:`` URI (PP-232).
    """
    styles = [
        *theme_styles(workspace).element_styles,
        *workspace.views.configuration.styles.element_styles,
    ]
    icon = ""
    for style in styles:
        if (
            style.tag == WORKSPACE_ICON_TAG
            and style.icon
            and style.color_scheme != ColorScheme.DARK
        ):
            icon = style.icon
    return icon


def implicit_tag(kind: str) -> str | None:
    """The tag every element of a graph node ``kind`` carries implicitly."""
    return _IMPLICIT_TAGS.get(kind)


def boundary_tags(data: Mapping[str, Any]) -> list[str]:
    """The tags whose rules style a boundary, weakest first (PP-364).

    Structurizr's own names: ``Group`` and ``Group:<name>`` for a group,
    ``Boundary`` and ``Boundary:<type>`` for the rest, over the element's
    own written tags, as ``createBoundary`` in its diagram code has it. A
    deployment node, which Structurizr styles as an element, has only its
    own tags. Unlike upstream, ``Element`` and a kind's rules are left out:
    they are written for boxes, and would fill every boundary with a box's
    colour.
    """
    kind = str(data.get("boundaryLabel", ""))
    if kind == "Group":
        names = dict.fromkeys([str(data["label"]), str(data.get("groupPath", ""))])
        return ["Group", *(f"Group:{name}" for name in names if name)]
    written = [str(tag) for tag in data.get("tags", [])]
    if kind == "Deployment Node":
        return written
    return [*written, "Boundary", f"Boundary:{kind.replace(' ', '')}"]


_GROUP_TAG = "Group:"


def group_wildcard_matches(rule: str, tag: str) -> bool:
    """Whether ``rule`` is ``Group:<start>*`` and ``tag`` a group it covers.

    For groups named by a scheme, such as every ``BA-PRC-…`` process
    (PP-411). Only groups have it: no element's tag is matched in part.
    """
    return (
        rule.startswith(_GROUP_TAG)
        and rule.endswith("*")
        and tag.startswith(_GROUP_TAG)
        and tag.startswith(rule[:-1])
    )


def _with_wildcards(tags: list[str], rules: Iterable[str]) -> list[str]:
    """A boundary's tags with the wildcard rules that cover it.

    Over ``Group`` and under the group's own name, the closest match last.
    """
    if tags[:1] != ["Group"]:
        return tags
    found = {
        rule for rule in rules for tag in tags if group_wildcard_matches(rule, tag)
    }
    return [tags[0], *sorted(found - set(tags), key=lambda r: (len(r), r)), *tags[1:]]


#: Of the shapes `c4studio.shape` names, the one that can hold others.
_BOUNDARY_SHAPE = "Node"


def _keep_boundary_shape(drawn: dict[str, Any]) -> None:
    """Drop a shape meant for a box: an expanded pill is a plain boundary."""
    drawn.pop("shape", None)
    notation = {
        k: v
        for k, v in drawn.pop(NOTATION, {}).items()
        if k != "shape" or v == _BOUNDARY_SHAPE
    }
    if notation:
        drawn[NOTATION] = notation


def _apply_boundary_styles(
    data: dict[str, Any],
    by_tag: Mapping[str, list[tuple[int, ElementStyle]]],
    themes: int,
) -> None:
    """Style one boundary, in place; one no rule reaches is left alone."""
    drawn: dict[str, Any] = {}
    label = ""
    matched: list[str] = []
    origins: dict[str, dict[str, Any]] = {}
    for tag in _with_wildcards(boundary_tags(data), by_tag):
        for index, style in by_tag.get(tag, ()):
            before = dict(drawn)
            given = {
                "background": style.background,
                "textColor": style.color,
                "stroke": style.stroke,
                "border": style.border.value if style.border else None,
                "strokeWidth": style.stroke_width,
                "opacity": style.opacity,
            }
            drawn.update({k: v for k, v in given.items() if v not in (None, "")})
            apply_style(
                drawn,
                ELEMENT_STYLE,
                style.properties,
                {"strokeWidth": style.stroke_width, "shape": style.shape},
            )
            _keep_boundary_shape(drawn)
            if drawn == before:
                continue
            matched.append(tag)
            label = style.properties.get(LEGEND_LABEL_PROPERTY, "") or label
            origin = {"tag": tag, "theme": index < themes}
            for prop, value in (
                ("background", style.background),
                ("color", style.color),
                ("stroke", style.stroke),
            ):
                if value:
                    origins[prop] = origin
    if not matched:
        return
    data.update(drawn)
    data["matchedStyles"] = list(dict.fromkeys(matched))
    data["styleTag"] = matched[-1]
    if label:
        data["styleLabel"] = label
    if origins:
        data["styleOrigins"] = origins


def _apply_styles(workspace: Workspace, nodes: list[GraphNode]) -> None:
    """Overlay tag-based element styles onto node data, in place.

    Mirrors Structurizr style resolution (``Styles.findElementStyle`` in
    structurizr-core, ``structurizr-ui.js`` in the web UI): an element's
    tags are taken **in order** — ``Element``, its kind, then its own tags
    as written — and for each tag every rule for it is applied, theme rules
    before the workspace's, later ones overriding earlier ones. So a
    ``Database`` style beats ``Container`` wherever the two rules are
    declared (PP-331; this used to follow declaration order). An instance
    takes its element's tags before its own, as upstream's
    ``getAllTagsForElement`` does; c4studio's ``Container Instance`` and
    ``Software System Instance`` tags, which upstream lacks, follow the
    kind and precede every written tag. Applied properties land in node data as ``background``,
    ``textColor``, ``shape`` and ``icon``.

    ``metadata`` and ``description`` are visibility switches rather than
    appearance: a suppressed field is blanked here so every renderer drops
    it without knowing the rule. The metadata *line* is composed by each
    renderer from the element kind, though, so suppressing it also needs
    the explicit ``showMetadata`` flag.
    """
    themed = theme_styles(workspace).element_styles
    styles = [*themed, *workspace.views.configuration.styles.element_styles]
    if not styles:
        return
    # Each tag's rules in declaration order, themes first. One scheme is
    # painted, as for lines: a `dark` variant must not win over the colour
    # the rule itself sets.
    by_tag: dict[str, list[tuple[int, ElementStyle]]] = {}
    for index, style in enumerate(styles):
        if style.color_scheme != ColorScheme.DARK:
            by_tag.setdefault(style.tag, []).append((index, style))
    for node in nodes:
        data = node["data"]
        if data.get("kind") == "boundary":
            _apply_boundary_styles(data, by_tag, len(themed))
            continue
        implicit = _IMPLICIT_TAGS.get(data.get("kind", ""))
        # A custom element has no tag for its kind, only `Element`.
        if implicit is None and data.get("kind") != "custom":
            continue
        base = _INSTANCE_BASE_TAGS.get(data.get("kind", ""), ())
        ordered = [
            "Element",
            *base,
            *((implicit,) if implicit else ()),
            *data.get("tags", []),
        ]
        show_metadata = True
        show_description = True
        # Every rule that matched, in resolution order, for the details
        # card to name and jump to (PP-230).
        matched: list[str] = []
        # Which rule set each colour the card edits (PP-231), so it can say
        # "from Database" or "theme", and edit the rule that actually wins.
        origins: dict[str, dict[str, Any]] = {}
        # `c4studio.iconTint` as the last rule that set it wrote it; read
        # once every rule has applied, since `true` means the final text
        # colour (PP-234).
        icon_tint = ""
        icon_position: IconPosition | None = None
        size: dict[str, int] = {}
        applied = [pair for tag in ordered for pair in by_tag.get(tag, ())]
        for index, style in applied:
            if style.tag not in matched:
                matched.append(style.tag)
            origin = {"tag": style.tag, "theme": index < len(themed)}
            for prop, value in (
                ("background", style.background),
                ("color", style.color),
                ("stroke", style.stroke),
                ("icon", style.icon),
                ("iconPosition", style.icon_position),
            ):
                if value:
                    origins[prop] = origin
            # Remember the most specific rule that matched, so the legend
            # can name the style ("Datastore") rather than the C4 kind
            # ("Container"). `Element` is the catch-all and names nothing.
            if style.tag != "Element":
                data["styleTag"] = style.tag
            # A caption set by the *last* matching style wins, as its paint
            # does; `Element` may carry one, since it is a real style even
            # though it names nothing.
            caption = style.properties.get(LEGEND_LABEL_PROPERTY, "")
            if caption:
                data["styleLabel"] = caption
            badge = style.properties.get(BADGE_COLOUR_PROPERTY, "")
            if HEX_COLOUR.fullmatch(badge):
                data["badgeColor"] = badge
            tint = style.properties.get(ICON_TINT_PROPERTY, "").strip()
            if tint:
                icon_tint = tint
            if style.background:
                data["background"] = style.background
            if style.color:
                data["textColor"] = style.color
            if style.shape is not None:
                data["shape"] = style.shape.value
            sides = {"width": style.width, "height": style.height}
            size.update({side: n for side, n in sides.items() if n and n > 0})
            if style.font_size and style.font_size > 0:
                data["styleFontSize"] = style.font_size
            if style.icon:
                data["icon"] = style.icon
                # The path as written, for the details card (PP-232): what
                # is drawn is the embedded image. A theme's icon has none.
                if style.icon_source:
                    data["iconSource"] = style.icon_source
                else:
                    data.pop("iconSource", None)
            icon_position = style.icon_position or icon_position
            # Outline properties. `border dashed` is the conventional way to
            # mark something as planned or new, so dropping these made the
            # legend claim a distinction the diagram never drew (PP-107).
            if style.border is not None:
                data["border"] = style.border.value
            if style.stroke:
                data["stroke"] = style.stroke
            if style.stroke_width is not None:
                data["strokeWidth"] = style.stroke_width
            if style.opacity is not None:
                data["opacity"] = style.opacity
            apply_style(
                data,
                ELEMENT_STYLE,
                style.properties,
                {"strokeWidth": style.stroke_width},
            )
            if style.metadata is not None:
                show_metadata = style.metadata
            if style.description is not None:
                show_description = style.description
        if matched:
            data["matchedStyles"] = matched
        # As written, like `styleFontSize`: what they come to on the canvas
        # is `nodeMetrics.ts`'s to say, once for every renderer (PP-436).
        if size:
            data["styleSize"] = size
        if origins:
            data["styleOrigins"] = origins
        # An icon drawn in `currentColor` asks for the colour around it,
        # which no `<img>` gives it (PP-239); `false` still says no.
        if not icon_tint and paints_in_current_color(data.get("icon", "")):
            icon_tint = "true"
        tint_colour = _icon_tint_colour(icon_tint, data.get("textColor"))
        if tint_colour and data.get("icon"):
            data["iconTint"] = tint_colour
        # `Top` is where an icon is when no rule says; Structurizr's own
        # default is `Bottom`, which would move every icon (PP-235).
        if data.get("icon") and icon_position not in (None, IconPosition.TOP):
            data["iconPosition"] = icon_position.value
        if not show_metadata:
            data["showMetadata"] = False
            data["technology"] = ""
        if not show_description:
            data["description"] = ""


#: Human-readable name per element kind, for legend entries that no
#: tag-based style claimed. Externals are called out because they carry a
#: different colour and would otherwise duplicate the internal entry.
_KIND_NAMES: dict[str, str] = {
    "person": "Person",
    "person-external": "Person (external)",
    "system": "Software System",
    "system-external": "Software System (external)",
    "container": "Container",
    "component": "Component",
    "custom": "Custom Element",
    "infrastructure": "Infrastructure Node",
    "container-instance": "Container Instance",
    "system-instance": "Software System Instance",
    "group": "Group (collapsed)",
}

#: What a boundary looks like, for the one entry that explains the dashed
#: outline rather than a fill colour.
BOUNDARY_LEGEND: dict[str, str] = {
    "label": "Boundary",
    "colour": KIND_COLOURS["boundary"],
    "shape": "Boundary",
    # Boundaries are always drawn dashed; saying so keeps every entry the
    # same shape rather than leaving this one short a key.
    "border": "Dashed",
}


#: What an unstyled relationship is called. Upstream resolves every drawn
#: relationship to a style, so a plain one lands under the implicit
#: ``Relationship`` tag and the default dashed line still gets explained.
DEFAULT_RELATIONSHIP_LABEL = "Relationship"


def legend_entries(
    nodes: list[GraphNode], edges: list[GraphEdge] | None = None
) -> list[dict[str, Any]]:
    """Distinct styles used by ``nodes`` and ``edges``, first-appearance order.

    One entry per visually distinct combination. An element row is labelled
    by the style tag that produced it when there was one and by the C4 kind
    otherwise; a relationship row by every tag whose style matched, joined
    as upstream's ``createTagsList`` joins them, and by ``Relationship``
    when only the implicit tag did. Order follows the node and edge lists
    rather than a set, so repeated renders stay byte-identical — committed
    diagrams must not churn.

    A caption written with ``c4studio.legend`` has one row for a look, not
    one for each shape or dash pattern another rule gave it (PP-396).

    Relationship rows carry only what a style actually set: the defaults
    live in the renderers (``edgeDefaults.ts``), so a row for an unstyled
    relationship draws whatever the renderer draws for one.

    Args:
        nodes: Graph nodes, after styles have been applied.
        edges: Graph edges, after paint has been resolved. Omitted for a
            node-only legend.

    Returns:
        Entries carrying ``kind`` — ``"element"`` or ``"relationship"``.
        Element entries add ``label``, ``colour``, ``shape`` and ``border``;
        a single boundary entry is appended when the view draws any.
        Relationship entries add ``label`` and any of ``colour``,
        ``lineStyle`` and ``thickness`` that a style set.
    """
    entries: list[dict[str, Any]] = []
    seen: set[tuple[str, ...]] = set()
    captioned: dict[tuple[str, ...], dict[str, Any]] = {}
    boundaries: list[dict[str, Any]] = []
    for node in nodes:
        data = node["data"]
        kind = str(data.get("kind", ""))
        if kind == "boundary":
            entry = _boundary_legend_entry(data)
            if entry not in boundaries:
                boundaries.append(entry)
            continue
        if kind not in _KIND_NAMES:
            continue
        label = str(data.get("styleLabel") or data.get("styleTag") or _KIND_NAMES[kind])
        colour = str(data.get("background") or KIND_COLOURS.get(kind, ""))
        default_shape = "Person" if kind.startswith("person") else "RoundedBox"
        shape = str(data.get("shape") or default_shape)
        # The outline is part of what makes an entry visually distinct, so it
        # belongs in the key as well as the swatch: two tags that differ only
        # by `border dashed` are two rows, and each row draws its own outline
        # rather than two identical ones (PP-107).
        border = str(data.get("border") or "")
        pattern = data.get(NOTATION, {}).get(FILL_PATTERN.field)
        hatch = "hatch" if pattern == "hatch" else ""
        key = (label, colour, shape, border, hatch)
        if key in seen:
            continue
        seen.add(key)
        entry = {
            "kind": "element",
            "label": label,
            "colour": colour,
            "shape": shape,
            "border": border,
            **({NOTATION: {FILL_PATTERN.field: hatch}} if hatch else {}),
        }
        if data.get("styleLabel"):
            look = (label, colour, border, hatch)
            if look in captioned:
                # The caption is about none of its shapes: a plain box.
                captioned[look]["shape"] = "RoundedBox"
                continue
            captioned[look] = entry
        entries.append(entry)
    entries.extend(boundaries)
    entries.extend(_relationship_legend_entries(edges or []))
    return entries


def _split_sign(
    row: dict[str, Any], hidden: Collection[str]
) -> tuple[dict[str, Any], dict[str, str]]:
    """A key row without its sign, and the sign, less what a view hides."""
    notation = dict(row.get(NOTATION, {}))
    sign = _shown(notation.pop(GLYPH.field, {}), hidden)
    rest = {k: v for k, v in row.items() if k != NOTATION}
    return {**rest, NOTATION: notation} if notation else rest, sign


def _cue_entries(
    workspace: Workspace, data: GraphData, hidden: Collection[str] = ()
) -> list[dict[str, Any]]:
    """One row per captioned style rule in use, showing only what it sets.

    For a notation built of independent cues, where a box can be new, in
    scope and a third party's at once: a row per combination repeats every
    caption, and none says which part of the box it is about (PP-383).
    Rules for one tag, a theme's and the workspace's, are one row. In the
    order they are declared, so the key reads as the theme does.
    """
    used = {
        kind: {tag for item in items for tag in item["data"].get("matchedStyles", ())}
        for kind, items in (("element", data["nodes"]), ("line", data["edges"]))
    }
    theme = theme_styles(workspace)
    own = workspace.views.configuration.styles
    elements: dict[str, dict[str, Any]] = {}
    for style in [*theme.element_styles, *own.element_styles]:
        if style.tag not in used["element"] or style.color_scheme == ColorScheme.DARK:
            continue
        row = elements.setdefault(style.tag, {})
        given = {
            "label": style.properties.get(LEGEND_LABEL_PROPERTY),
            "colour": style.background,
            "textColour": style.color,
            "stroke": style.stroke,
            "border": style.border.value if style.border else None,
            "strokeWidth": style.stroke_width,
            "opacity": style.opacity,
            "shape": style.shape.value if style.shape else None,
        }
        row.update({k: v for k, v in given.items() if v not in (None, "")})
        standard = {"strokeWidth": style.stroke_width, "shape": style.shape}
        apply_style(row, ELEMENT_STYLE, style.properties, standard)
    lines: dict[str, dict[str, Any]] = {}
    for line in [*theme.relationship_styles, *own.relationship_styles]:
        if line.tag not in used["line"] or line.color_scheme == ColorScheme.DARK:
            continue
        row = lines.setdefault(line.tag, {})
        pattern = (
            line.style.value.lower()
            if line.style is not None
            else None
            if line.dashed is None
            else ("dashed" if line.dashed else "solid")
        )
        given = {
            "label": line.properties.get(LEGEND_LABEL_PROPERTY),
            "colour": line.color,
            "lineStyle": pattern,
            "thickness": line.thickness,
            "opacity": line.opacity,
        }
        row.update({k: v for k, v in given.items() if v not in (None, "")})
        standard = {"thickness": line.thickness}
        apply_style(row, RELATIONSHIP_STYLE, line.properties, standard)
    # A sign has a swatch beside its rule's box or line, or in their place
    # when it is all the rule gives.
    signs: list[dict[str, Any]] = []
    for found in (elements, lines):
        for tag, row in list(found.items()):
            found[tag], sign = _split_sign(row, hidden)
            alone = not found[tag].keys() - {"label"}
            if alone and GLYPH.field in row.get(NOTATION, {}):
                if sign and found is elements:
                    # Kept where its rule is among the others.
                    found[tag] = {**row, NOTATION: {GLYPH.field: sign}}
                    continue
                del found[tag]
            if sign and row.get("label"):
                swatch = {"kind": "element", "cue": True, "label": row["label"]}
                signs.append({**swatch, NOTATION: {GLYPH.field: sign}})
    boundary = {"shape": "Boundary", "stroke": KIND_COLOURS["boundary"]}
    rows = [
        *(
            {
                "kind": "element",
                "cue": True,
                **(boundary if _BOUNDARY_TAG.match(tag) else {}),
                **row,
            }
            for tag, row in elements.items()
            if row.get("label")
        ),
        *(
            # A plain line, but for what the rule says of it.
            {
                "kind": "relationship",
                "lineStyle": "solid",
                "thickness": 1.5,
                **row,
                NOTATION: {"arrowhead": "none", **row.get(NOTATION, {})},
            }
            for row in lines.values()
            if row.get("label")
        ),
    ]
    return _one_row_a_caption([*rows, *signs])


def _one_row_a_caption(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Rows with one label made into one, showing every rule's swatch.

    A box and a line can both be "In scope": two rows that say so read as a
    mistake (PP-406). ``also`` holds the swatches after the first.
    """
    merged: dict[str, dict[str, Any]] = {}
    for row in rows:
        first = merged.setdefault(row["label"], row)
        if first is row:
            continue
        swatch = {k: v for k, v in row.items() if k != "label"}
        shown = [{k: v for k, v in first.items() if k not in ("label", "also")}]
        if swatch not in [*shown, *first.get("also", ())]:
            first.setdefault("also", []).append(swatch)
    return list(merged.values())


#: The tags only a boundary's rule can have (see `boundary_tags`).
_BOUNDARY_TAG = re.compile(r"(Boundary|Group)(:|$)")


def _boundary_legend_entry(data: Mapping[str, Any]) -> dict[str, Any]:
    """The row for one boundary: ``Boundary``, or the style that draws it."""
    drawn = ("stroke", "background", "border", "strokeWidth")
    # What is written on it, and in what colour, says nothing about the box.
    words = {s.field for s in (BADGES_COLOUR, BADGES_STYLE, BOUNDARY_TYPE, GLYPH, TYPE)}
    notation = {k: v for k, v in data.get(NOTATION, {}).items() if k not in words}
    if not notation and not any(data.get(field) for field in drawn):
        return {"kind": "element", **BOUNDARY_LEGEND}
    entry: dict[str, Any] = {
        "kind": "element",
        "label": str(data.get("styleLabel") or data.get("styleTag")),
        "colour": str(data.get("background") or ""),
        "shape": "Boundary",
        "border": str(data.get("border") or "Solid"),
        "stroke": str(data.get("stroke") or KIND_COLOURS["boundary"]),
    }
    if "strokeWidth" in data:
        entry["strokeWidth"] = data["strokeWidth"]
    if notation:
        entry[NOTATION] = notation
    return entry


def _relationship_legend_entries(edges: list[GraphEdge]) -> list[dict[str, Any]]:
    """One row per distinct relationship style drawn, in edge order.

    As for elements, lines that share a written caption and differ only in
    dash pattern or arrowhead are one row, without what they differ in.
    """
    entries: list[dict[str, Any]] = []
    seen: set[tuple[str, ...]] = set()
    captioned: dict[tuple[str, ...], dict[str, Any]] = {}
    for edge in edges:
        data = edge.get("data", {})
        label = str(
            data.get("styleLabel") or data.get("styleTag") or DEFAULT_RELATIONSHIP_LABEL
        )
        colour = str(data.get("color", ""))
        line_style = str(data.get("lineStyle", ""))
        thickness = data.get("thickness")
        notation = data.get(NOTATION)
        key = (label, colour, line_style, str(thickness), str(notation))
        if key in seen:
            continue
        seen.add(key)
        entry: dict[str, Any] = {"kind": "relationship", "label": label}
        if colour:
            entry["colour"] = colour
        if line_style:
            entry["lineStyle"] = line_style
        if thickness is not None:
            entry["thickness"] = thickness
        if notation:
            entry[NOTATION] = notation
        if data.get("styleLabel"):
            rest = {k: v for k, v in (notation or {}).items() if k != "arrowhead"}
            look = (label, colour, str(thickness), str(rest))
            if first := captioned.get(look):
                if first.get("lineStyle") != entry.get("lineStyle"):
                    first["lineStyle"] = "solid"
                heads = [
                    row.get(NOTATION, {}).get("arrowhead") for row in (first, entry)
                ]
                if heads[0] != heads[1]:
                    first[NOTATION] = {**rest, "arrowhead": "none"}
                continue
            captioned[look] = entry
        entries.append(entry)
    return entries


def _relationship_styles(workspace: Workspace) -> list[RelationshipStyle]:
    """Relationship styles in resolution order: theme styles first."""
    return [
        *theme_styles(workspace).relationship_styles,
        *workspace.views.configuration.styles.relationship_styles,
    ]


def _in_tag_order(
    styles: list[RelationshipStyle], tags: list[str]
) -> list[RelationshipStyle]:
    """The rules for ``tags``, tag by tag, each tag's in declaration order.

    Upstream's ``Styles.findRelationshipStyle`` walks a relationship's tags
    in order (``Relationship`` first) rather than the rules (PP-331).
    """
    by_tag: dict[str, list[RelationshipStyle]] = {}
    for style in styles:
        by_tag.setdefault(style.tag, []).append(style)
    return [style for tag in dict.fromkeys(tags) for style in by_tag.get(tag, ())]


def _edge_paint(styles: list[RelationshipStyle], rel: Relationship) -> dict[str, Any]:
    """Resolved paint for a relationship's edge: only what a style set.

    Mirrors ``_edge_text`` and upstream resolution: every relationship
    implicitly carries the ``Relationship`` tag, first, then its own tags in
    order; each tag's rules apply (theme first, so workspace styles win) and
    each property is copied only when specified, so the last tag with a
    rule wins wherever the rules are declared (PP-331). The newer ``style`` line-style property
    beats the legacy ``dashed`` boolean when a rule sets both. Dark-scheme
    variants are skipped — the viewer paints one scheme. Defaults live in
    the renderers, so an unstyled edge contributes nothing here.
    """
    paint: dict[str, Any] = {}
    if not styles:
        return paint
    matched: list[str] = []
    # Every rule that matched, `Relationship` included, for the details
    # card (PP-230); `matched` names the legend row and leaves it out.
    applied: list[str] = []
    # Which rule set the colour and the dash pattern (PP-231). Whether it
    # came from a theme is the details card's to work out: the rules here
    # arrive already merged.
    origins: dict[str, str] = {}
    routing: Routing | None = None
    for style in _in_tag_order(styles, ["Relationship", *rel.tags]):
        if style.color_scheme == ColorScheme.DARK:
            continue
        if style.tag not in applied:
            applied.append(style.tag)
        if style.color:
            origins["color"] = style.tag
        if style.style is not None or style.dashed is not None:
            origins["style"] = style.tag
        # What the legend row is called. Upstream's `createTagsList` joins
        # every matched tag, dropping the implicit `Relationship` — a
        # relationship styled as both `Async` and `New` gets one row saying
        # so, rather than a row per tag or a silent pick between them.
        if style.tag != "Relationship" and style.tag not in matched:
            matched.append(style.tag)
        caption = style.properties.get(LEGEND_LABEL_PROPERTY, "")
        if caption:
            paint["styleLabel"] = caption
        if style.color:
            paint["color"] = style.color
        if style.thickness is not None:
            paint["thickness"] = style.thickness
        if style.opacity is not None:
            paint["opacity"] = style.opacity
        if style.font_size and style.font_size > 0:
            paint["styleFontSize"] = style.font_size
        if style.width and style.width > 0:
            paint["styleWidth"] = style.width
        if style.style is not None:
            paint["lineStyle"] = style.style.value.lower()
        elif style.dashed is not None:
            paint["lineStyle"] = "dashed" if style.dashed else "solid"
        apply_style(
            paint,
            RELATIONSHIP_STYLE,
            style.properties,
            {"thickness": style.thickness},
        )
        if style.routing is not None:
            routing = style.routing
    # `routing Orthogonal` draws the line with the step router (PP-209).
    # Its own key, not `routing`: that one is the sidecar's record of a
    # line the user re-routed, which Reset route clears and a save writes
    # back, and neither should touch what the model says. A later
    # `Direct` or `Curved` rule overrides an earlier `Orthogonal`; those
    # two are not painted, the toolbar's line style draws them.
    if routing == Routing.ORTHOGONAL:
        paint["styleRouting"] = "orthogonal"
    if matched:
        paint["styleTag"] = ", ".join(matched)
    if applied:
        paint["matchedStyles"] = applied
    if origins:
        paint["styleOrigins"] = origins
    return paint


#: Style property that names a legend row, when the tag is not wording
#: enough. A style is a ``PropertyHolder`` upstream (``AbstractStyle``), so
#: this is valid Structurizr DSL that upstream simply ignores — the same
#: escape hatch as ``structurizr.perspective.interval`` (PP-175).
LEGEND_LABEL_PROPERTY = "c4studio.legend"

#: Element style property that colours the properties badge (PP-208), for
#: boxes the automatic chip — the element's text colour — does not suit.
#: A hex colour, as Structurizr writes colours; anything else is ignored
#: here and reported by ``c4 lint`` (``invalid-badge-colour``).
BADGE_COLOUR_PROPERTY = "c4studio.badge"
HEX_COLOUR = re.compile(r"#(?:[0-9A-Fa-f]{3}|[0-9A-Fa-f]{6})")

#: Element style property that draws the icon in one colour (PP-234), for
#: one-colour glyphs (Tabler, Font Awesome) that would otherwise stay
#: black on a dark box. ``true`` paints it in the element's text colour, a
#: hex colour in that colour, ``false`` turns a broader rule's tint off.
#: Opt-in rather than guessed: cloud vendors' icons are multi-colour, and
#: tinting one would flatten it to a silhouette. Upstream never tints. The
#: one exception is an SVG that paints only in ``currentColor``, which is
#: an icon asking to be tinted (PP-239).
ICON_TINT_PROPERTY = "c4studio.iconTint"

#: Text colour when no style sets one; both renderers draw white.
DEFAULT_TEXT_COLOUR = "#ffffff"


def _icon_tint_colour(value: str, text_colour: str | None) -> str:
    """The colour a ``c4studio.iconTint`` value paints, or ``""`` for none.

    Anything but ``true``, ``false`` or a hex colour paints nothing here and
    is reported by ``c4 lint`` (``invalid-icon-tint``).
    """
    if value.lower() == "true":
        return text_colour or DEFAULT_TEXT_COLOUR
    if HEX_COLOUR.fullmatch(value):
        return value
    return ""


def icon_tint_is_valid(value: str) -> bool:
    """Whether ``value`` is a ``c4studio.iconTint`` the renderers understand."""
    stripped = value.strip()
    return stripped.lower() in {"true", "false"} or bool(HEX_COLOUR.fullmatch(stripped))


#: Style tag prefix that paints an active perspective, upstream
#: ``structurizr-ui.js``: ``Perspective:<name>`` for every item carrying the
#: perspective, ``Perspective:<name>[value==<value>]`` for one value of it.
PERSPECTIVE_STYLE_PREFIX = "Perspective:"


def _perspective_entries(perspectives: Iterable[Perspective]) -> list[dict[str, str]]:
    """Serialisable perspectives, first occurrence of each name winning."""
    entries: list[dict[str, str]] = []
    seen: set[str] = set()
    for perspective in perspectives:
        name = perspective.name.strip()
        if name in seen:
            continue
        seen.add(name)
        entry = {
            "name": name,
            "description": perspective.description,
            "value": perspective.value,
        }
        # A URL marks the perspective as dynamic: the value on screen is
        # whatever the server last read from it (PP-179). Carried so the
        # client knows which items to refresh, never fetched here.
        if perspective.url:
            entry["url"] = perspective.url
        entries.append(entry)
    return entries


def _edge_facts(rel: Relationship) -> dict[str, Any]:
    """The relationship's perspectives and marks as edge data, if any.

    Only for an edge that *is* this relationship (or a deployment replica
    of it). A lifted edge stands for however many relationships were
    lifted onto it, so it carries none — as upstream, where implied
    relationships are created without perspectives.
    """
    entries = _perspective_entries(rel.perspectives)
    marks = read_settings(RELATIONSHIP_MARKS, rel.properties)
    return {
        # For a highlight; the payload does not carry them.
        **({"tags": list(rel.tags)} if rel.tags else {}),
        **({"perspectives": entries} if entries else {}),
        **({MARKS: marks} if marks else {}),
        # For the key, where a numbered line's facts are listed (PP-382).
        **({_REF_FACTS: _key_facts(rel.properties)} if "ref" in marks else {}),
    }


#: On an edge with a reference number until `_key_references` reads it.
_REF_FACTS = "refFacts"


def _key_facts(properties: Mapping[str, str]) -> dict[str, str]:
    """What the key says of a numbered line: what the model's author wrote.

    A CALM relationship also carries what kind it is and its id, which the
    details card shows and which would drown the key; its own metadata goes
    by the names it was given.
    """
    return {
        key.removeprefix("calm.metadata."): value
        for key, value in shown_properties(properties).items()
        if key not in ("calm.relationship-id", "calm.relationship-type")
    }


def _key_references(data: GraphData) -> None:
    """List in ``data["notes"]`` what each line's reference number says.

    Before the merged lines' markers, which count on from the highest one
    (PP-382). Lines that share a number are listed under it together.
    """
    names = {node["id"]: str(node["data"].get("label", "")) for node in data["nodes"]}
    listed: dict[int, list[dict[str, Any]]] = {}
    for edge in data["edges"]:
        facts = edge["data"].pop(_REF_FACTS, {})
        number = edge["data"].get(MARKS, {}).get("ref")
        if number is None:
            continue
        entry = {
            "source": names.get(edge["source"], edge["source"]),
            "target": names.get(edge["target"], edge["target"]),
            "description": str(edge["data"].get("label", "")),
            "technology": str(edge["data"].get("technology", "")),
            **({"properties": facts} if facts else {}),
        }
        entries = listed.setdefault(number, [])
        if entry not in entries:
            entries.append(entry)
    if listed:
        data["notes"] = [
            {"marker": number, "reference": True, "relationships": listed[number]}
            for number in sorted(listed)
        ] + data.get("notes", [])


def perspective_names(workspace: Workspace) -> list[str]:
    """Every perspective name used anywhere in the model, sorted.

    Workspace-wide rather than per view, as upstream offers them: picking a
    perspective no element in this view carries dims the whole view, which
    is itself the answer to "does anything here have one?".

    Args:
        workspace: The workspace to scan.

    Returns:
        Distinct, stripped perspective names in sorted order.
    """
    names = {
        p.name.strip()
        for perspectives in perspectives_by_element(workspace).values()
        for p in perspectives
    }
    names.update(
        p.name.strip() for r in workspace.relationships for p in r.perspectives
    )
    return sorted(names)


def perspectives_by_element(workspace: Workspace) -> dict[str, list[Perspective]]:
    """Perspectives per element id, instances inheriting their element's.

    Upstream ``getPerspectiveForElement`` falls back from a software system
    or container instance to the element it instantiates; an instance's own
    perspective of the same name wins.
    """
    index: dict[str, list[Perspective]] = {}
    for person in workspace.model.people:
        index[person.id] = person.perspectives
    for custom in workspace.model.custom_elements:
        index[custom.id] = custom.perspectives
    for system in workspace.model.software_systems:
        index[system.id] = system.perspectives
        for container in system.containers:
            index[container.id] = container.perspectives
            for component in container.components:
                index[component.id] = component.perspectives

    def walk(node: DeploymentNode) -> None:
        index[node.id] = node.perspectives
        for infra in node.infrastructure_nodes:
            index[infra.id] = infra.perspectives
        for ssi in node.software_system_instances:
            inherited = index.get(ssi.software_system_id, [])
            index[ssi.id] = [*ssi.perspectives, *inherited]
        for ci in node.container_instances:
            inherited = index.get(ci.container_id, [])
            index[ci.id] = [*ci.perspectives, *inherited]
        for child in node.children:
            walk(child)

    for node in workspace.model.deployment_nodes:
        walk(node)
    return index


def _perspective_style[S: (ElementStyle, RelationshipStyle)](
    styles: list[S], name: str, value: str
) -> S | None:
    """The style painting ``name`` at ``value``, per upstream resolution.

    Mirrors ``findStyleForPerspective``: the last plain ``Perspective:<name>``
    style, replaced by the last ``Perspective:<name>[value==<value>]`` that
    matches. The whole style is chosen, not merged. Upstream matches the tag
    by prefix, so ``Perspective:Sec`` would also paint ``Security``; the name
    is matched exactly here. Dark-scheme variants are skipped, as for every
    other style the viewer resolves.
    """
    base = PERSPECTIVE_STYLE_PREFIX + name
    chosen: S | None = None
    for style in styles:
        if style.tag == base and style.color_scheme != ColorScheme.DARK:
            chosen = style
    for style in styles:
        if (
            style.tag == f"{base}[value=={value}]"
            and style.color_scheme != ColorScheme.DARK
        ):
            chosen = style
    return chosen


def _attach_perspectives(workspace: Workspace, data: GraphData) -> None:
    """Put perspectives, and the paint each one gets, on nodes and edges.

    Node perspectives are looked up by element id here; edge perspectives
    were attached where each edge was built, because only that code knows
    whether the edge is a relationship or a lift of several. Each entry
    carries the resolved ``Perspective:`` style fields — ``background``,
    ``textColor`` and ``stroke`` for elements, ``color`` for relationships
    — so every renderer paints a perspective without re-implementing style
    resolution. Idempotent: a filtered view runs it over its base's graph
    a second time.
    """
    element_styles = [
        *theme_styles(workspace).element_styles,
        *workspace.views.configuration.styles.element_styles,
    ]
    relationship_styles = _relationship_styles(workspace)
    by_element = perspectives_by_element(workspace)

    for node in data["nodes"]:
        entries = _perspective_entries(by_element.get(node["id"], []))
        if not entries:
            node["data"].pop("perspectives", None)
            continue
        for entry in entries:
            element_style = _perspective_style(
                element_styles, entry["name"], entry["value"]
            )
            if element_style is None:
                continue
            for field, attribute in (
                ("background", "background"),
                ("textColor", "color"),
                ("stroke", "stroke"),
            ):
                if getattr(element_style, attribute):
                    entry[field] = getattr(element_style, attribute)
        node["data"]["perspectives"] = entries

    for edge in data["edges"]:
        for entry in edge["data"].get("perspectives", []):
            relationship_style = _perspective_style(
                relationship_styles, entry["name"], entry["value"]
            )
            if relationship_style is not None and relationship_style.color:
                entry["color"] = relationship_style.color


def _properties_by_element(workspace: Workspace) -> dict[str, Mapping[str, str]]:
    """Properties per element id; an instance's are laid over its element's."""
    model = workspace.model
    index: dict[str, Mapping[str, str]] = {}
    for person in model.people:
        index[person.id] = with_identifier(person.properties, person.id)
    for custom in model.custom_elements:
        index[custom.id] = with_identifier(custom.properties, custom.id)
    for system in model.software_systems:
        index[system.id] = with_identifier(system.properties, system.id)
        for container in system.containers:
            index[container.id] = with_identifier(container.properties, container.id)
            for component in container.components:
                index[component.id] = with_identifier(
                    component.properties, component.id
                )

    nodes = list(model.deployment_nodes)
    while nodes:
        node = nodes.pop()
        nodes.extend(node.children)
        index[node.id] = with_identifier(node.properties, node.id)
        for infra in node.infrastructure_nodes:
            index[infra.id] = with_identifier(infra.properties, infra.id)
        for ssi in node.software_system_instances:
            index[ssi.id] = {
                **index.get(ssi.software_system_id, {}),
                **with_identifier(ssi.properties, ssi.id),
            }
        for ci in node.container_instances:
            index[ci.id] = {
                **index.get(ci.container_id, {}),
                **with_identifier(ci.properties, ci.id),
            }
    return index


def _attach_marks(workspace: Workspace, nodes: list[GraphNode]) -> None:
    """Put what each element's own ``c4studio.*`` properties draw on its node.

    An instance shows its element's, its own winning (PP-367).
    """
    index = _properties_by_element(workspace)
    settings = read_settings(WORKSPACE_SETTINGS, workspace.properties)
    protected = settings.get(TAGS_PROTECTED.field, [])
    for node in nodes:
        found = read_settings(ELEMENT_MARKS, index.get(node["id"], {}))
        asked = found.pop(TAGS_SHOW.field, [])
        if node["data"].get("kind") != "boundary":
            carried = node["data"].get("tags", [])
            found[TAGS_SHOW.field], _ = tags_shown(asked, carried, protected)
        # What is switched off is not there; a sign's `none` also undoes a
        # style's, which `_settle_marks` sees to.
        marks = {k: v for k, v in found.items() if v or k == GLYPH.field}
        if marks:
            node["data"][MARKS] = marks


def _attach_badge_looks(workspace: Workspace, nodes: list[GraphNode]) -> None:
    """Draw a boundary's badges as the same element's box has them (PP-416).

    The rules for ``Element`` and for a kind do not reach a boundary, whose
    fill is not a box's (see `boundary_tags`), but a record's badge is the
    same badge wherever the element is drawn.
    """
    badged = [
        node["data"]
        for node in nodes
        if node["data"].get("kind") == "boundary"
        and node["data"].get(MARKS, {}).get(BADGES.field)
    ]
    if not badged:
        return
    styles = [
        *theme_styles(workspace).element_styles,
        *workspace.views.configuration.styles.element_styles,
    ]
    for data in badged:
        look: dict[str, Any] = {}
        for tag in ("Element", str(data.get("boundaryLabel", ""))):
            for style in styles:
                if style.tag == tag and style.color_scheme != ColorScheme.DARK:
                    own = read_settings((BADGES_COLOUR, BADGES_STYLE), style.properties)
                    look = badge_look(look, own)
        if notation := badge_look(look, data.get(NOTATION, {})):
            data[NOTATION] = notation


def _shown(sign: Mapping[str, str], hidden: Collection[str]) -> dict[str, str]:
    return {corner: name for corner, name in sign.items() if name not in hidden}


def _settle_marks(data: GraphData, hidden: Collection[str]) -> None:
    """Move the signs and types styles give to the marks, under the item's own.

    Both ways of asking for one then draw the same thing (PP-403), less the
    ``hidden`` ones (PP-404).
    """
    for item in (*data["nodes"], *data["edges"]):
        facts = item["data"]
        styled = facts.get(NOTATION, {}).pop(GLYPH.field, None)
        words = facts.get(NOTATION, {}).pop(TYPE.field, None)
        if not facts.get(NOTATION, True):
            del facts[NOTATION]
        marks = facts.get(MARKS, {})
        own = marks.pop(GLYPH.field, None)
        sign = _shown((styled or {}) if own is None else over_sign(styled, own), hidden)
        if sign:
            marks[GLYPH.field] = sign
        if words:
            marks.setdefault(TYPE.field, words)
        if marks:
            facts[MARKS] = marks
        else:
            facts.pop(MARKS, None)


def _edge_text(styles: list[RelationshipStyle], rel: Relationship) -> tuple[str, str]:
    """Return the (description, technology) an edge should show.

    Structurizr's ``description`` and ``metadata`` relationship-style
    properties hide the label and the technology respectively; every
    relationship implicitly carries the ``Relationship`` tag. Blanking the
    text here keeps the rule in one place — renderers print what they are
    given.
    """
    if not styles:
        return rel.description, rel.technology
    show_description = True
    show_metadata = True
    for style in _in_tag_order(styles, ["Relationship", *rel.tags]):
        if style.description is not None:
            show_description = style.description
        if style.metadata is not None:
            show_metadata = style.metadata
    return (
        rel.description if show_description else "",
        rel.technology if show_metadata else "",
    )


def _deployment_data(workspace: Workspace, view: View) -> GraphData:
    """Build graph data for a deployment view.

    Deployment nodes render as (arbitrarily) nested boundary group nodes;
    infrastructure nodes and container/system instances are their leaves.
    Branches containing no instance relevant to the view's scope/environment
    are pruned. Edges come from relationships declared directly between
    deployment elements plus relationships derived from the model: when two
    deployed elements' underlying model elements are related, their
    instances are too.
    """
    env = view.environment
    scope = view.element_id
    systems = {s.id: s for s in workspace.software_systems}
    container_system: dict[str, SoftwareSystem] = {}
    containers: dict[str, Container] = {}
    for s in workspace.software_systems:
        for c in s.containers:
            containers[c.id] = c
            container_system[c.id] = s

    def relevant_container(inst_container_id: str) -> bool:
        if not scope:
            return True
        s = container_system.get(inst_container_id)
        return s is not None and s.id == scope

    def relevant_system(system_id: str) -> bool:
        # Upstream refuses an instance of the scoped system itself ("The
        # software system in scope cannot be added to a deployment view"):
        # the scope is drawn as its container instances. Every *other*
        # system's instance belongs — it is what the scope talks to.
        return system_id != scope

    included = set(view.included_ids)
    excluded = set(view.excluded_ids)
    # `include *` (or no include at all) means upstream's default set;
    # only a view naming its elements narrows it.
    explicit = bool(included) and not view.include_all

    def selected(eid: str, chain: tuple[str, ...]) -> bool:
        """Whether a leaf survives the view's own include/exclude lines.

        Naming a deployment node includes or excludes its whole subtree,
        as upstream's DeploymentView.add/remove(DeploymentNode) do.
        """
        if eid in excluded or excluded.intersection(chain):
            return False
        return not explicit or eid in included or bool(included.intersection(chain))

    def subtree_relevant(dn: DeploymentNode, chain: tuple[str, ...] = ()) -> bool:
        # Upstream's addElementInstancesAndDeploymentNodesAndInfrastructureNodes:
        # a branch is kept for an infrastructure node as much as for an
        # instance, so a DMZ holding only a firewall still draws.
        chain = (*chain, dn.id)
        if any(selected(i.id, chain) for i in dn.infrastructure_nodes):
            return True
        if any(
            relevant_container(i.container_id) and selected(i.id, chain)
            for i in dn.container_instances
        ):
            return True
        if any(
            relevant_system(i.software_system_id) and selected(i.id, chain)
            for i in dn.software_system_instances
        ):
            return True
        return any(subtree_relevant(child, chain) for child in dn.children)

    nodes: list[GraphNode] = []
    instance_ids: set[str] = set()
    leaf_ids: set[str] = set()
    positions = _stored_positions(view)

    def place(node: GraphNode) -> GraphNode:
        xy = positions.get(node["id"])
        if xy is not None:
            node["style"] = {"x": xy[0], "y": xy[1]}
        return node

    def leaf(
        eid: str,
        label: str,
        kind: str,
        technology: str,
        description: str,
        tags: list[str],
        parent_id: str,
    ) -> None:
        nodes.append(
            place(
                {
                    "id": eid,
                    "parentId": parent_id,
                    "data": {
                        "label": label,
                        "kind": kind,
                        "technology": technology,
                        "description": description,
                        "tags": tags,
                    },
                }
            )
        )
        leaf_ids.add(eid)

    def emit(
        dn: DeploymentNode, parent_id: str | None, chain: tuple[str, ...] = ()
    ) -> None:
        if env and dn.environment and dn.environment != env:
            return
        if not subtree_relevant(dn, chain):
            return
        chain = (*chain, dn.id)
        boundary: GraphNode = {
            "id": dn.id,
            "data": {
                "label": dn.name,
                "kind": "boundary",
                "technology": dn.technology,
                "description": dn.description,
                "tags": list(dn.tags),
                "boundaryLabel": "Deployment Node",
            },
        }
        if parent_id is not None:
            boundary["parentId"] = parent_id
        nodes.append(place(boundary))
        for infra in dn.infrastructure_nodes:
            if not selected(infra.id, chain):
                continue
            leaf(
                infra.id,
                infra.name,
                "infrastructure",
                infra.technology,
                infra.description,
                list(infra.tags),
                dn.id,
            )
        for ssi in dn.software_system_instances:
            if relevant_system(ssi.software_system_id) and selected(ssi.id, chain):
                s = systems.get(ssi.software_system_id)
                leaf(
                    ssi.id,
                    s.name if s else ssi.software_system_id,
                    "system-instance",
                    "",
                    s.description if s else "",
                    # The system's tags first, as upstream orders them.
                    (list(s.tags) if s else []) + list(ssi.tags),
                    dn.id,
                )
                instance_ids.add(ssi.id)
        for ci in dn.container_instances:
            if relevant_container(ci.container_id) and selected(ci.id, chain):
                c = containers.get(ci.container_id)
                leaf(
                    ci.id,
                    c.name if c else ci.container_id,
                    "container-instance",
                    c.technology if c else "",
                    c.description if c else "",
                    (list(c.tags) if c else []) + list(ci.tags),
                    dn.id,
                )
                instance_ids.add(ci.id)
        for child in dn.children:
            emit(child, dn.id, chain)

    for dn in workspace.deployment_nodes:
        emit(dn, None)
    # A custom element is drawn beside them when the view names it.
    for custom in workspace.custom_elements:
        if custom.id in included - excluded:
            nodes.append(place(_node(custom.id, custom, "custom")))
            leaf_ids.add(custom.id)

    edges: list[GraphEdge] = []
    seen: set[tuple[str, str]] = set()

    pair_counts: dict[tuple[str, str], int] = {}

    rel_styles = _relationship_styles(workspace)
    excluded_rels = set(view.excluded_relationship_ids)
    excluded_pairs = {tuple(p) for p in view.excluded_instance_pairs}

    def add_edge(src: str, dst: str, rel: Relationship) -> None:
        if src == dst or (src, dst) in seen:
            return
        seen.add((src, dst))
        label, technology = _edge_text(rel_styles, rel)
        edges.append(
            {
                "id": _pair_edge_id(src, dst, pair_counts),
                "source": src,
                "target": dst,
                "data": {
                    "label": label,
                    "technology": technology,
                    **_edge_paint(rel_styles, rel),
                    **_edge_facts(rel),
                },
            }
        )

    # Relationships declared directly between deployment elements.
    for rel in workspace.relationships:
        if rel.id and rel.id in excluded_rels:
            continue
        if rel.source_id in leaf_ids and rel.destination_id in leaf_ids:
            add_edge(rel.source_id, rel.destination_id, rel)
    # Model relationships replicated onto every pair of instances (shared
    # with the parser, which matched the view's excludes against them).
    for inst_rel in replicated_relationships(workspace, env, instance_ids):
        if inst_rel.pair not in excluded_pairs:
            add_edge(inst_rel.source_id, inst_rel.destination_id, inst_rel.relationship)

    _apply_styles(workspace, nodes)
    return {"nodes": nodes, "edges": edges}


def _element_kind(element: object) -> str:
    """Node kind for any static-structure element instance."""
    if isinstance(element, Person):
        return _person_kind(element)
    if isinstance(element, SoftwareSystem):
        return _system_kind(element)
    if isinstance(element, Container):
        return "container"
    if isinstance(element, CustomElement):
        return "custom"
    return "component"


def _dynamic_data(workspace: Workspace, view: View) -> GraphData:
    """Build graph data for a dynamic view.

    Steps come from the view's ordered RelationshipViews; each becomes an
    edge labelled "<order>. <description>" carrying its numeric order so
    the frontend can animate the sequence. Nodes are the elements the
    steps reference, rendered flat (no boundaries). Step ids encode their
    endpoints as ``src__dst`` (see the DSL parser); ids that instead match
    a model relationship are resolved through it.
    """
    rel_styles = _relationship_styles(workspace)
    rel_by_id = {rel.id: rel for rel in workspace.relationships if rel.id}
    rel_by_pair: dict[tuple[str, str], Relationship] = {}
    for rel in workspace.relationships:
        rel_by_pair.setdefault((rel.source_id, rel.destination_id), rel)

    nodes: list[GraphNode] = []
    seen_nodes: set[str] = set()
    edges: list[GraphEdge] = []
    pair_counts: dict[tuple[str, str], int] = {}

    positions = _stored_positions(view)

    def add_node(eid: str) -> bool:
        if eid in seen_nodes:
            return True
        element = workspace.find_element(eid)
        if element is None or not isinstance(
            element, Person | SoftwareSystem | Container | Component | CustomElement
        ):
            return False
        seen_nodes.add(eid)
        x, y = positions.get(eid, (None, None))
        nodes.append(_node(eid, element, _element_kind(element), x, y))
        return True

    steps = sorted(
        view.relationship_views,
        key=lambda rv: int(rv.order) if rv.order.isdigit() else 0,
    )
    for index, rv in enumerate(steps, start=1):
        if rv.id in rel_by_id:
            rel = rel_by_id[rv.id]
            src, dst = rel.source_id, rel.destination_id
        else:
            ends = step_ends(rv.id, lambda eid: workspace.find_element(eid) is not None)
            if ends is None:
                continue
            src, dst = ends
        if not add_node(src) or not add_node(dst):
            continue
        order = int(rv.order) if rv.order.isdigit() else index
        model_rel = rel_by_pair.get((src, dst))
        description = rv.description or (model_rel.description if model_rel else "")
        technology = model_rel.technology if model_rel else ""
        if model_rel is not None:
            # A suppressed description leaves the step numbered but unlabelled.
            styled_description, technology = _edge_text(rel_styles, model_rel)
            if not styled_description:
                description = ""
        edges.append(
            {
                # Keyed by endpoints and occurrence, not by step number, so
                # renumbering the steps keeps their saved layout (PP-198);
                # the number also failed to tell parallel steps apart.
                "id": f"step-{_pair_edge_id(src, dst, pair_counts)}",
                # What layout written before PP-198 is keyed by.
                PREVIOUS_IDS: [f"step-{order}-{src}__{dst}"],
                "source": src,
                "target": dst,
                "data": {
                    "label": f"{order}. {description}" if description else str(order),
                    "technology": technology,
                    "order": order,
                    **(
                        _edge_paint(rel_styles, model_rel)
                        if model_rel is not None
                        else {}
                    ),
                    **(_edge_facts(model_rel) if model_rel is not None else {}),
                },
            }
        )

    _apply_styles(workspace, nodes)
    _attach_stored_sizes(view, nodes)
    return {"nodes": nodes, "edges": edges}


def base_view(workspace: Workspace, view: View) -> View | None:
    """Resolve a filtered view's base view by key.

    A base can be any non-filtered view; chaining filtered views is not
    supported (as in Structurizr).
    """
    for candidate in workspace.views:
        if candidate.key == view.base_view_key and candidate.type != ViewType.FILTERED:
            return candidate
    return None


def effective_layout(workspace: Workspace, view: View) -> AutomaticLayout | None:
    """The view's automatic layout, or its base view's when filtered.

    Filtered views carry no layout of their own, so they inherit the base
    view's — otherwise a filtered landscape would silently flip back to
    top-to-bottom.
    """
    if view.auto_layout is not None:
        return view.auto_layout
    if view.type == ViewType.FILTERED:
        base = base_view(workspace, view)
        if base is not None:
            return base.auto_layout
    return None


def rank_direction(workspace: Workspace, view: View) -> str:
    """Layout direction for ``view`` as ``TB``, ``BT``, ``LR`` or ``RL``."""
    layout = effective_layout(workspace, view)
    if layout is None:
        return "TB"
    return _RANK_DIRECTIONS.get(layout.rank_direction, "TB")


#: Chooses the auto-layout engine (PP-277): in a view's ``properties`` for
#: that view, in the workspace's for every view. A c4studio extension —
#: upstream's ``autoLayout`` has no engine argument — so it lives in a
#: property, which upstream ignores and the JSON round trip keeps.
LAYOUT_ENGINE_PROPERTY = "c4studio.layout.engine"

#: The engines the layout code knows.
LAYOUT_ENGINES = ("dagre", "elk")

#: The engine for a view nothing chooses one for (PP-305; dagre before).
#: ELK lays out the whole hierarchy at once and leaves room for labels,
#: which reads better on most real models than dagre's level by level.
DEFAULT_LAYOUT_ENGINE = "elk"


def declared_layout_engine(workspace: Workspace, view: View) -> tuple[str, str] | None:
    """Where ``view``'s engine is declared, and the raw value declared.

    The view's own property wins, then (for a filtered view) its base
    view's, then the workspace's.

    Returns:
        ``(scope, value)`` with scope ``"view"`` or ``"workspace"``, or
        ``None`` when nothing declares one.
    """
    candidates = [view]
    if view.type == ViewType.FILTERED:
        base = base_view(workspace, view)
        if base is not None:
            candidates.append(base)
    for candidate in candidates:
        raw = candidate.properties.get(LAYOUT_ENGINE_PROPERTY)
        if raw is not None:
            return "view", raw
    raw = workspace.properties.get(LAYOUT_ENGINE_PROPERTY)
    if raw is not None:
        return "workspace", raw
    return None


def layout_engine(workspace: Workspace, view: View) -> str:
    """The auto-layout engine for ``view``: ``dagre`` or ``elk``.

    An unrecognised value falls back to the default rather than failing
    the render; ``c4 lint`` reports it (``invalid-layout-engine``).
    """
    declared = declared_layout_engine(workspace, view)
    if declared is None:
        return DEFAULT_LAYOUT_ENGINE
    value = declared[1].strip().lower()
    return value if value in LAYOUT_ENGINES else DEFAULT_LAYOUT_ENGINE


def _filtered_data(
    workspace: Workspace, view: View, expand: set[str] | None
) -> GraphData:
    """Build graph data for a filtered view: the base view minus/plus tags.

    ``include`` mode keeps elements carrying at least one of the filter
    tags, ``exclude`` mode removes them; implicit tags (``Element``,
    ``Person``, ``Software System``, ...) participate, matching Structurizr
    semantics. Boundaries survive the tag filter but are pruned once they
    contain nothing; edges survive only if both endpoints do.
    """
    base = base_view(workspace, view)
    if base is None:
        return {"nodes": [], "edges": []}
    data = build_view_graph(workspace, base, expand)
    include = view.filter_mode != FilterMode.EXCLUDE
    wanted = set(view.filter_tags)

    def matches(node_data: dict[str, Any]) -> bool:
        implicit = _IMPLICIT_TAGS.get(node_data.get("kind", ""))
        tags = {
            "Element",
            *((implicit,) if implicit else ()),
            *node_data.get("tags", []),
        }
        return bool(tags & wanted)

    kept = [
        node
        for node in data["nodes"]
        if node["data"].get("kind") == "boundary" or matches(node["data"]) == include
    ]

    # Boundaries left with no children (transitively) disappear too.
    while True:
        occupied = {node.get("parentId") for node in kept}
        empties = {
            node["id"]
            for node in kept
            if node["data"].get("kind") == "boundary" and node["id"] not in occupied
        }
        if not empties:
            break
        kept = [node for node in kept if node["id"] not in empties]

    ids = {node["id"] for node in kept}
    edges = [
        edge
        for edge in data["edges"]
        if edge["source"] in ids and edge["target"] in ids
    ]
    return {"nodes": kept, "edges": edges}


def build_view_graph(
    workspace: Workspace,
    view: View,
    expand: set[str] | None = None,
    collapse: set[str] | None = None,
) -> GraphData:
    """Return graph data ``{nodes, edges}`` for the given view.

    Boundary group nodes always precede their children in the node list so
    the frontend can render parents behind children. Stored ViewElement
    positions are applied when available so previously persisted layouts
    survive a re-render.

    Args:
        workspace: The workspace to render from.
        view: The view to render.
        expand: Ids of elements to expand in place — a software system
            becomes a nested boundary holding its containers, a container
            one holding its components. Expansion cascades, so a container
            inside an expanded system can itself be expanded.
        collapse: Ids of ``__group__…`` boundary nodes to collapse to a
            single node, with member edges lifted to it and deduplicated.
    """
    data = _view_graph_data(workspace, view, expand)
    if collapse:
        _collapse_group_nodes(data, collapse)
        data["legend"] = legend_entries(data["nodes"], data["edges"])
    _attach_perspectives(workspace, data)
    _attach_marks(workspace, data["nodes"])
    _attach_badge_looks(workspace, data["nodes"])
    _key_references(data)
    settings = read_settings(VIEW_SETTINGS, {**workspace.properties, **view.properties})
    hidden = settings.get(GLYPHS_HIDE.field, ())
    _settle_marks(data, hidden)
    if settings.get(LEGEND_MODE.field) == "cues":
        data["legend"] = _cue_entries(workspace, data, hidden)
    if HIGHLIGHT.field in settings:
        highlight(workspace, data, settings[HIGHLIGHT.field])
    _attach_layout_hints(workspace, view, data)
    return data


#: Properties under this prefix are settings c4studio reads (the layout
#: and legend hints below), not facts about the model.
OWN_PROPERTY_PREFIX = "c4studio."


def shown_properties(properties: Mapping[str, str]) -> dict[str, str]:
    """An element's or relationship's properties as a reader should see them.

    In source order, without the ``c4studio.*`` settings: those configure
    how the diagram is drawn, and listing them beside an owner or a
    runbook would read as model data (PP-203).
    """
    return {
        key: value
        for key, value in properties.items()
        if not key.startswith(OWN_PROPERTY_PREFIX)
    }


#: The property that lets a boundary override the view's rank direction for
#: its own children. On an element: ``properties { "c4studio.autolayout"
#: "lr" }``. Groups cannot carry properties, so their hint lives on the view:
#: ``properties { "c4studio.autolayout.<group name>" "lr" }``. Properties
#: round-trip through Structurizr tooling untouched, which is why the hint
#: is a property and not a DSL extension.
LAYOUT_HINT_PROPERTY = "c4studio.autolayout"

_HINT_DIRECTIONS = {"tb": "TB", "bt": "BT", "lr": "LR", "rl": "RL"}


def _attach_layout_hints(workspace: Workspace, view: View, data: GraphData) -> None:
    """Copy ``c4studio.autolayout`` hints onto boundary nodes, in place.

    The layout engine lays out each boundary's children as its own dagre
    level, so a per-boundary ``rankDirection`` on the node data is all it
    needs. Unrecognised hint values are ignored — a property is free-form
    text and must never break a render.
    """
    for node in data["nodes"]:
        if node["data"].get("kind") != "boundary":
            continue
        if node["id"].startswith("__group__"):
            # Synthetic group boundaries: the hint is keyed by group name
            # on the view, since a `group` has no properties of its own.
            raw = view.properties.get(
                f"{LAYOUT_HINT_PROPERTY}.{node['data'].get('label', '')}", ""
            )
        else:
            element = workspace.find_element(node["id"])
            raw = (
                getattr(element, "properties", {}).get(LAYOUT_HINT_PROPERTY, "")
                if element is not None
                else ""
            )
        hint = _HINT_DIRECTIONS.get(raw.strip().lower())
        if hint is not None:
            node["data"]["rankDirection"] = hint


def group_members(
    workspace: Workspace, view: View, expand: set[str] | None, group_id: str
) -> set[str]:
    """Every node the open group ``group_id`` holds, at any depth."""
    found = {group_id}
    # A boundary comes before what it holds.
    for node in _view_graph_data(workspace, view, expand)["nodes"]:
        if node.get("parentId") in found:
            found.add(node["id"])
    return found - {group_id}


def _collapse_group_nodes(data: GraphData, collapse: set[str]) -> None:
    """Collapse the requested group boundaries in place.

    Each collapsed group boundary becomes a plain node (kind ``group``)
    standing in for its members; members — including nested groups — are
    removed, and edges touching a member are lifted to the outermost
    collapsed ancestor. Lifted edges that end up parallel merge into one,
    keeping the first edge's id so persisted waypoints and label offsets
    stay attached to something real. When the merged labels disagree the
    line reads as a count with a numbered marker, ``3 relationships [1]``,
    and ``data["notes"]`` holds what each number stands for (PP-229): an
    exported image has no hover or details card to say it otherwise.
    """
    nodes = data["nodes"]
    group_ids = {
        n["id"]
        for n in nodes
        if n["id"] in collapse and n["data"].get("boundaryLabel") == "Group"
    }
    if not group_ids:
        return

    parent_of = {n["id"]: n.get("parentId") for n in nodes}

    def outermost_collapsed(node_id: str) -> str | None:
        """The outermost collapsed group among ``node_id``'s ancestors."""
        found: str | None = None
        current = parent_of.get(node_id)
        while current is not None:
            if current in group_ids:
                found = current
            current = parent_of.get(current)
        return found

    swallowed: dict[str, str] = {}
    member_counts: dict[str, int] = dict.fromkeys(group_ids, 0)
    for node in nodes:
        ancestor = outermost_collapsed(node["id"])
        if ancestor is None:
            continue
        swallowed[node["id"]] = ancestor
        if node["data"].get("kind") != "boundary":
            member_counts[ancestor] += 1

    kept: list[GraphNode] = []
    for node in nodes:
        node_id = node["id"]
        if node_id in swallowed:
            continue
        if node_id in group_ids:
            count = member_counts[node_id]
            node["data"]["kind"] = "group"
            node["data"]["collapsedGroup"] = True
            node["data"]["expandable"] = True
            node["data"]["description"] = f"{count} element{'s' if count != 1 else ''}"
            # A boundary's persisted size would render the stand-in at the
            # size of the box it replaced; standard element size reads
            # better and the position (if stored) still applies.
            style = node.get("style")
            if style is not None:
                style.pop("width", None)
                style.pop("height", None)
        kept.append(node)
    data["nodes"] = kept

    # Names before the members go: a note says which element each merged
    # relationship really runs between.
    names = {node["id"]: str(node["data"].get("label", "")) for node in nodes}
    merged: dict[tuple[str, str], GraphEdge] = {}
    members: dict[tuple[str, str], list[dict[str, str]]] = {}
    edges: list[GraphEdge] = []
    for edge in data["edges"]:
        source = swallowed.get(edge["source"], edge["source"])
        target = swallowed.get(edge["target"], edge["target"])
        if source == target and source in group_ids:
            continue  # internal to a collapsed group
        key = (source, target)
        members.setdefault(key, []).append(
            {
                "source": names.get(edge["source"], edge["source"]),
                "target": names.get(edge["target"], edge["target"]),
                "description": str(edge["data"].get("label", "")),
                "technology": str(edge["data"].get("technology", "")),
            }
        )
        if key in merged:
            continue
        if (source, target) != (edge["source"], edge["target"]):
            # Now a lift onto the group: it stands for its members'
            # relationships, not one of them (see _edge_facts).
            edge["data"].pop("perspectives", None)
            edge["data"].pop(MARKS, None)
            edge["data"].pop(_REF_FACTS, None)
        edge["source"] = source
        edge["target"] = target
        merged[key] = edge
        edges.append(edge)
    data["edges"] = edges

    notes: list[dict[str, Any]] = []
    # A line's own reference number is never used again for a merged one.
    taken = max((e["data"].get(MARKS, {}).get("ref", 0) for e in edges), default=0)
    for edge in edges:
        relationships = members[(edge["source"], edge["target"])]
        if len({r["description"] for r in relationships}) <= 1:
            continue  # one label says it all
        marker = taken + len(notes) + 1
        edge["data"]["label"] = f"{len(relationships)} relationships [{marker}]"
        edge["data"]["note"] = marker
        notes.append({"marker": marker, "relationships": relationships})
    data["notes"] = notes


def _view_graph_data(
    workspace: Workspace, view: View, expand: set[str] | None = None
) -> GraphData:
    """Build the uncollapsed graph for ``view`` (see ``build_view_graph``)."""
    if view.type == ViewType.DEPLOYMENT:
        return _with_legend(_deployment_data(workspace, view))
    if view.type == ViewType.DYNAMIC:
        return _with_legend(_dynamic_data(workspace, view))
    if view.type == ViewType.FILTERED:
        return _with_legend(_filtered_data(workspace, view, expand))

    parents = _parent_ids(workspace)
    visible = _visible_ids(workspace, view)
    positions = _stored_positions(view)

    def pos(eid: str) -> tuple[int | None, int | None]:
        xy = positions.get(eid)
        return xy if xy is not None else (None, None)

    # Any requested element with children expands into a nested boundary:
    # systems into their containers, containers into their components.
    # Expansion cascades (fixpoint) so children of an expanded element can
    # themselves be expanded, nesting arbitrarily deep.
    systems_by_id = {s.id: s for s in workspace.software_systems}
    containers_by_id = {
        c.id: c for s in workspace.software_systems for c in s.containers
    }

    def children_of(eid: str) -> list[str]:
        if eid in systems_by_id:
            return [c.id for c in systems_by_id[eid].containers]
        if eid in containers_by_id:
            return [comp.id for comp in containers_by_id[eid].components]
        return []

    expanded: set[str] = set()
    if expand:
        changed = True
        while changed:
            changed = False
            for eid in expand:
                if eid in expanded or not children_of(eid):
                    continue
                if eid in visible or parents.get(eid) in expanded:
                    expanded.add(eid)
                    changed = True
        visible -= expanded
        for eid in expanded:
            visible.update(child for child in children_of(eid) if child not in expanded)

    nodes: list[GraphNode] = []

    # Landscape views group internal elements inside the enterprise
    # boundary when one is defined.
    enterprise_id: str | None = None
    if view.type == ViewType.SYSTEM_LANDSCAPE and workspace.enterprise is not None:
        enterprise_id = "__enterprise__"
        enterprise_node: GraphNode = {
            "id": enterprise_id,
            "data": {
                "label": workspace.enterprise.name,
                "kind": "boundary",
                "technology": "",
                "description": "",
                "tags": [],
                "boundaryLabel": "Enterprise",
            },
        }
        xy = positions.get(enterprise_id)
        if xy is not None:
            enterprise_node["style"] = {"x": xy[0], "y": xy[1]}
        nodes.append(enterprise_node)

    boundary_id: str | None = None
    scope = _boundary_scope(workspace, view)
    if scope is not None:
        boundary_id, boundary_element = scope
        # The scoped element is the boundary, never a leaf peer.
        visible.discard(boundary_id)
        x, y = pos(boundary_id)
        boundary_node = _node(boundary_id, boundary_element, "boundary", x, y)
        boundary_node["data"]["boundaryLabel"] = (
            "Container" if view.type == ViewType.COMPONENT else "Software System"
        )
        nodes.append(boundary_node)

    def child_of(eid: str) -> str | None:
        parent = parents.get(eid)
        if parent == boundary_id:
            return boundary_id
        if parent in expanded:
            return parent
        return None

    def enterprise_parent(kind: str) -> str | None:
        if enterprise_id is not None and not kind.endswith("-external"):
            return enterprise_id
        return None

    for p in workspace.people:
        if p.id in visible:
            x, y = pos(p.id)
            kind = _person_kind(p)
            nodes.append(_node(p.id, p, kind, x, y, enterprise_parent(kind)))

    for s in workspace.software_systems:
        if s.id in expanded:
            x, y = pos(s.id)
            kind = _system_kind(s)
            group = _node(s.id, s, "boundary", x, y, enterprise_parent(kind))
            group["data"]["boundaryLabel"] = "Software System"
            group["data"]["expanded"] = True
            nodes.append(group)
        elif s.id in visible:
            x, y = pos(s.id)
            kind = _system_kind(s)
            node = _node(s.id, s, kind, x, y, enterprise_parent(kind))
            if s.containers:
                node["data"]["expandable"] = True
            nodes.append(node)
        for c in s.containers:
            if c.id in expanded:
                x, y = pos(c.id)
                group = _node(c.id, c, "boundary", x, y, child_of(c.id))
                group["data"]["boundaryLabel"] = "Container"
                group["data"]["expanded"] = True
                nodes.append(group)
            elif c.id in visible:
                x, y = pos(c.id)
                node = _node(c.id, c, "container", x, y, child_of(c.id))
                if c.components:
                    node["data"]["expandable"] = True
                nodes.append(node)
            for comp in c.components:
                if comp.id in visible:
                    x, y = pos(comp.id)
                    nodes.append(
                        _node(comp.id, comp, "component", x, y, child_of(comp.id))
                    )

    for custom in workspace.custom_elements:
        if custom.id in visible:
            x, y = pos(custom.id)
            nodes.append(_node(custom.id, custom, "custom", x, y))

    nodes = _insert_group_boundaries(workspace, nodes)
    _apply_styles(workspace, nodes)
    _attach_stored_sizes(view, nodes)
    return _with_legend(
        {
            "nodes": nodes,
            "edges": _edges(
                workspace,
                visible,
                parents,
                set(view.excluded_relationship_ids),
                nodes,
            ),
        }
    )


def _with_legend(data: GraphData) -> GraphData:
    """Attach legend entries to finished graph data, in place."""
    data["legend"] = legend_entries(data["nodes"], data["edges"])
    return data


def _insert_group_boundaries(
    workspace: Workspace, nodes: list[GraphNode]
) -> list[GraphNode]:
    """Wrap grouped elements in synthetic group boundary nodes.

    Elements whose model ``group`` is set are re-parented into a chain of
    boundary nodes, one per group path segment. Group node ids embed the
    original parent id so identically named groups under different parents
    stay separate, and stay stable across renders so persisted layout
    sizes/positions keyed by id survive.
    """
    group_paths: dict[str, str] = {}
    for node in nodes:
        if node["data"].get("kind") == "boundary":
            continue
        element = workspace.find_element(node["id"])
        group = getattr(element, "group", "") if element is not None else ""
        if group:
            group_paths[node["id"]] = group
    if not group_paths:
        return nodes

    result: list[GraphNode] = []
    created: set[str] = set()
    for node in nodes:
        path = group_paths.get(node["id"])
        if path is None:
            result.append(node)
            continue
        parent = node.get("parentId")
        prefix = ""
        for segment in path.split("/"):
            prefix = f"{prefix}/{segment}" if prefix else segment
            gid = f"__group__{parent or ''}__{segment}"
            if gid not in created:
                group_node: GraphNode = {
                    "id": gid,
                    "data": {
                        "label": segment,
                        "kind": "boundary",
                        "technology": "",
                        "description": "",
                        "tags": [],
                        "boundaryLabel": "Group",
                        "groupPath": prefix,
                    },
                }
                if parent is not None:
                    group_node["parentId"] = parent
                created.add(gid)
                result.append(group_node)
            parent = gid
        node["parentId"] = parent
        result.append(node)
    return result


def apply_sizes(view: View, sizes: dict[str, tuple[int, int]]) -> None:
    """Update view.element_views with the given id → (width, height) sizes.

    Adds a ViewElement for any id not already present; used for resized
    boundaries and elements, whose dimensions are persisted alongside
    positions.
    """
    existing = {ve.id: ve for ve in view.element_views}
    for eid, (width, height) in sizes.items():
        ve = existing.get(eid)
        if ve is None:
            ve = ViewElement(id=eid, width=width, height=height)
            view.element_views.append(ve)
            existing[eid] = ve
        else:
            ve.width = width
            ve.height = height


def _attach_stored_sizes(view: View, nodes: list[GraphNode]) -> None:
    """Overlay persisted geometry onto boundary nodes, in place.

    Positions as well as sizes, and the positions are the reason this runs
    after ``_insert_group_boundaries``: a group boundary is synthesised
    there, so it never passed through the placement every other node gets.
    It was left with a size and no position — and since both renderers
    re-run auto-layout when *any* node lacks one, every view containing a
    group silently discarded its saved arrangement on reload (PP-181).
    """
    positions = _stored_positions(view)
    sizes = {
        ve.id: (ve.width, ve.height)
        for ve in view.element_views
        if ve.width is not None and ve.height is not None
    }
    if not sizes and not positions:
        return
    for node in nodes:
        if node["data"].get("kind") != "boundary":
            continue
        size = sizes.get(node["id"])
        if size is not None:
            style = node.setdefault("style", {})
            style["width"], style["height"] = size
        xy = positions.get(node["id"])
        if xy is not None and "x" not in node.get("style", {}):
            style = node.setdefault("style", {})
            style["x"], style["y"] = xy


def apply_positions(view: View, positions: dict[str, tuple[int, int]]) -> None:
    """Update view.element_views with the given id → (x, y) positions.

    Adds a ViewElement for any id not already present. Existing entries
    are updated in place to preserve any other fields the user set.
    """
    existing = {ve.id: ve for ve in view.element_views}
    for eid, (x, y) in positions.items():
        ve = existing.get(eid)
        if ve is None:
            view.element_views.append(ViewElement(id=eid, x=x, y=y))
        else:
            ve.x = x
            ve.y = y
