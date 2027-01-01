"""The views a CALM architecture gets (PP-288).

A CALM document has no views of its own, so c4studio creates the standard
C4 set from the model:

* the system landscape;
* a system context view per system, unless there is only one, when the
  landscape already is that view;
* a container view per system that has containers;
* a component view per container with at least two components;
* a deployment view, when anything is ``deployed-in`` anything;
* a dynamic view per flow.

What each view shows is left to the same rules as a DSL view with
``include *``. Keys are made from CALM ids but limited to
``[A-Za-z0-9_-]``: a key names a file (``c4 render`` writes ``<key>.svg``)
and a URL path, so an id such as ``../x`` must not become one. Keys are
stable as long as the ids are, which is what keeps a saved layout attached
to its view across edits.

An architecture can switch families off with :data:`VIEWS_KEY` in its
top-level metadata (PP-292), since a CALM document is read-only in the
Studio and its views cannot be deleted there: a list of the families to
create, from :data:`VIEW_FAMILIES`. It can define views of its own, for what
the standard set does not show, under :data:`OWN_VIEWS_KEY` (PP-410).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from c4studio.diagnostics import Diagnostic, Severity
from c4studio.languages.calm.document import CalmDocument
from c4studio.languages.calm.locator import Locator, dotted
from c4studio.languages.calm.project import (
    GROUP_SEPARATOR,
    IMPLICIT_SYSTEM_ID,
    Projection,
)
from c4studio.models import (
    AutomaticLayout,
    DeploymentNode,
    InfrastructureNode,
    Location,
    RankDirection,
    RelationshipView,
    View,
    ViewType,
    Workspace,
)
from c4studio.models.replication import replicated_relationships

_UNSAFE = re.compile(r"[^A-Za-z0-9_-]+")

#: The architecture metadata key listing the view families to create.
VIEWS_KEY = "c4studio.calm.viewFamilies"
#: Every family of created view, in the order they are made.
VIEW_FAMILIES = (
    "landscape",
    "context",
    "containers",
    "components",
    "deployment",
    "flows",
)


def slug(text: str) -> str:
    """``text`` reduced to ``[A-Za-z0-9_-]``, never empty."""
    return _UNSAFE.sub("-", text).strip("-") or "view"


class _Keys:
    """Hands out unique keys, the same ones for the same document."""

    def __init__(self) -> None:
        self.taken: set[str] = set()

    def __call__(self, base: str) -> str:
        key, n = slug(base), 2
        while key in self.taken:
            key, n = f"{slug(base)}-{n}", n + 1
        self.taken.add(key)
        return key


def add_views(
    projection: Projection,
    document: CalmDocument,
    *,
    path: Path | None = None,
    locator: Locator | None = None,
    families: frozenset[str] = frozenset(VIEW_FAMILIES),
) -> None:
    """Add the created views to ``projection.workspace``.

    Args:
        projection: The projected architecture; its workspace gains views.
        document: The CALM document, for its flows.
        path: The file, for diagnostics.
        locator: Lines for diagnostics.
        families: The view families to create (:data:`VIEW_FAMILIES`).
    """
    workspace = projection.workspace
    views = workspace.views
    keys = _Keys()
    systems = [
        s for s in workspace.software_systems if s.location is not Location.EXTERNAL
    ]
    if "landscape" in families and (workspace.people or workspace.software_systems):
        views.system_landscape_views.append(
            View(
                type=ViewType.SYSTEM_LANDSCAPE,
                key=keys("landscape"),
                title="System Landscape",
                include_all=True,
            )
        )
    if "context" in families and len(workspace.software_systems) > 1:
        for system in systems:
            views.system_context_views.append(
                View(
                    type=ViewType.SYSTEM_CONTEXT,
                    key=keys(f"context-{_short(system.id)}"),
                    element_id=system.id,
                    title=f"{system.name} - System Context",
                    include_all=True,
                )
            )
    for system in systems if "containers" in families else []:
        if system.containers:
            views.container_views.append(
                View(
                    type=ViewType.CONTAINER,
                    key=keys(f"containers-{_short(system.id)}"),
                    element_id=system.id,
                    title=f"{system.name} - Containers",
                    include_all=True,
                )
            )
    for system in systems if "components" in families else []:
        for container in system.containers:
            if len(container.components) >= 2:
                views.component_views.append(
                    View(
                        type=ViewType.COMPONENT,
                        key=keys(f"components-{container.id}"),
                        element_id=container.id,
                        container_id=container.id,
                        title=f"{container.name} - Components",
                        include_all=True,
                    )
                )
    if "deployment" in families and projection.environment is not None:
        views.deployment_views.append(
            View(
                type=ViewType.DEPLOYMENT,
                key=keys("deployment"),
                title=f"Deployment - {projection.environment}",
                environment=projection.environment,
                include_all=True,
            )
        )
    if "flows" in families:
        _flow_views(projection, document, keys, path, locator)


def _short(system_id: str) -> str:
    return "architecture" if system_id == IMPLICIT_SYSTEM_ID else system_id


def _flow_views(
    projection: Projection,
    document: CalmDocument,
    keys: _Keys,
    path: Path | None,
    locator: Locator | None,
) -> None:
    workspace = projection.workspace
    relationships = {r.unique_id: r for r in document.relationships}
    model = {r.id: r for r in workspace.relationships if r.id}
    static = {p.id for p in workspace.people}
    for system in workspace.software_systems:
        static.add(system.id)
        for container in system.containers:
            static.add(container.id)
            static.update(c.id for c in container.components)
    for flow in document.flows:
        view = View(
            type=ViewType.DYNAMIC,
            key=keys(f"flow-{flow.unique_id.removeprefix('flow-')}"),
            title=flow.name,
            description=flow.description,
        )
        for cid in flow.controls:
            view.properties[f"calm.control.{cid}"] = "true"
        for i, step in enumerate(flow.transitions):
            place = ("flows", flow.index, "transitions", i)
            calm = relationships[step.relationship_id]
            ids = projection.relationship_ids.get(step.relationship_id, [])
            on_static = all(
                model[r].source_id in static and model[r].destination_id in static
                for r in ids
            )
            if calm.kind not in ("connects", "interacts") or not ids or not on_static:
                if calm.kind not in ("connects", "interacts"):
                    why = f"a {calm.kind} relationship is structure, not a step"
                elif not ids:
                    why = "its relationship is not drawn"
                else:
                    why = "it involves a network, which is drawn only on the deployment view"
                _report(workspace, path, locator, place, f"step left out: {why}")
                continue
            for rid in ids:
                rel = model[rid]
                if step.direction == "destination-to-source":
                    view.relationship_views.append(
                        RelationshipView(
                            id=f"{rel.destination_id}__{rel.source_id}",
                            order=str(step.sequence_number),
                            description=step.description,
                            response=True,
                        )
                    )
                else:
                    view.relationship_views.append(
                        RelationshipView(
                            id=rid,
                            order=str(step.sequence_number),
                            description=step.description,
                        )
                    )
        workspace.views.dynamic_views.append(view)


def _report(
    workspace: Workspace,
    path: Path | None,
    locator: Locator | None,
    place: tuple[str | int, ...],
    message: str,
) -> None:
    found = locator.nearest(place) if locator is not None else None
    line, column = found if found is not None else (None, None)
    diagnostic = Diagnostic(
        message=f"{dotted(place)}: {message}",
        severity=Severity.WARNING,
        path=path,
        line=line,
        column=column,
        code="calm:flow-step",
    )
    workspace.diagnostics.append(diagnostic)
    workspace.parse_warnings.append(str(diagnostic))


# ----------------------------------------------------------------------
# Views the architecture defines (PP-410)
# ----------------------------------------------------------------------

#: What ``type`` may say, by the family it draws like.
_TYPES = {
    "landscape": ViewType.SYSTEM_LANDSCAPE,
    "context": ViewType.SYSTEM_CONTEXT,
    "containers": ViewType.CONTAINER,
    "components": ViewType.COMPONENT,
    "deployment": ViewType.DEPLOYMENT,
}
#: Structurizr's names for the same, for whoever knows those.
_TYPE_ALIASES = {
    "systemlandscape": "landscape",
    "systemcontext": "context",
    "container": "containers",
    "component": "components",
}
_DIRECTIONS = {
    "tb": RankDirection.TOP_BOTTOM,
    "bt": RankDirection.BOTTOM_TOP,
    "lr": RankDirection.LEFT_RIGHT,
    "rl": RankDirection.RIGHT_LEFT,
}
_FIELDS = (
    "key",
    "type",
    "scope",
    "include",
    "exclude",
    "title",
    "description",
    "direction",
    "properties",
)

#: Reports a problem at a place inside the definitions.
Report = Callable[[tuple[str | int, ...], str], None]


@dataclass
class _Node:
    """What a term in ``include`` can match a node by, and what it draws."""

    tags: set[str]
    group: str
    #: How far down it is: 1 for a person or system, 2 a container, 3 a
    #: component. A deployment view shows every level.
    level: int = 1
    #: The elements it is on a static view, and on the deployment view.
    static: list[str] = field(default_factory=list)
    deployed: list[str] = field(default_factory=list)


def _nodes(workspace: Workspace) -> dict[str, _Node]:
    """Every CALM node the model draws, by its id."""
    found: dict[str, _Node] = {}

    def add(element: Any, level: int = 1) -> None:
        found[element.id] = _Node(set(element.tags), element.group, level, [element.id])

    for person in workspace.people:
        add(person)
    for system in workspace.software_systems:
        add(system)
        for container in system.containers:
            add(container, 2)
            for component in container.components:
                add(component, 3)

    def deployed(
        nid: str, element: DeploymentNode | InfrastructureNode, drawn: str
    ) -> None:
        known = found.setdefault(nid, _Node(set(element.tags), element.group))
        known.deployed.append(drawn)

    def visit(node: DeploymentNode) -> None:
        deployed(node.id.removeprefix("deploy:"), node, node.id)
        for infra in node.infrastructure_nodes:
            deployed(infra.id, infra, infra.id)
        for container in node.container_instances:
            found[container.container_id].deployed.append(container.id)
        for system in node.software_system_instances:
            found[system.software_system_id].deployed.append(system.id)
        for child in node.children:
            visit(child)

    for node in workspace.deployment_nodes:
        visit(node)
    return found


#: The lowest level each kind of view shows.
_DEEPEST = {"landscape": 1, "context": 1, "containers": 2}


def _matches(term: str, kind_of_view: str, all_nodes: Mapping[str, _Node]) -> list[str]:
    """The nodes one term names: an id, ``tag:<tag>`` or ``group:<name>``.

    An id is taken at its word. The other two match only what the kind of
    view shows, so a landscape of everything tagged ``Payments`` does not
    also draw each system's containers beside it.
    """
    if term in all_nodes:
        return [term]
    deepest = _DEEPEST.get(kind_of_view, 3)
    nodes = {nid: node for nid, node in all_nodes.items() if node.level <= deepest}
    kind, _, name = (part.strip() for part in term.partition(":"))
    if kind == "tag" and name:
        return [nid for nid, node in nodes.items() if name in node.tags]
    if kind == "group" and name:
        inside = name + GROUP_SEPARATOR
        return [
            nid
            for nid, node in nodes.items()
            if (node.group + GROUP_SEPARATOR).startswith(inside)
        ]
    return []


def add_own_views(projection: Projection, written: Any, report: Report) -> None:
    """Add the views ``c4studio.calm.views`` defines.

    One with the key of a created view takes its place, so a standard view
    can be narrowed and keep its layout. A definition that cannot be drawn is
    reported and left out; the others still are drawn.

    Args:
        projection: The projected architecture, its created views added.
        written: The metadata value: a list of objects.
        report: Told of each problem, with its place inside ``written``.
    """
    if not isinstance(written, list):
        report((), "must be a list of views, each with a key and a type")
        return
    workspace = projection.workspace
    nodes = _nodes(workspace)
    seen: set[str] = set()
    for index, entry in enumerate(written):
        if not isinstance(entry, dict):
            report((index,), "must be an object with a key and a type")
            continue
        view = _own_view(entry, index, projection, nodes, report)
        if view is None:
            continue
        if view.key in seen:
            report((index, "key"), f"'{view.key}' is already used; left out")
            continue
        seen.add(view.key)
        _place(workspace, view)


def _lines(
    term: str, projection: Projection, all_nodes: Mapping[str, _Node]
) -> list[str]:
    """The model relationships one ``exclude`` term names (PP-430).

    A relationship's id, or ``tag:<tag>``. A node's id is the node, whose
    lines go with it.
    """
    if term in all_nodes:
        return []
    if term in projection.relationship_ids:
        return projection.relationship_ids[term]
    kind, _, name = (part.strip() for part in term.partition(":"))
    if kind != "tag" or not name:
        return []
    return [r.id for r in projection.workspace.relationships if r.id and name in r.tags]


def _instance_pairs(
    workspace: Workspace, environment: str, left_out: Collection[str]
) -> list[tuple[str, str]]:
    """The lines between deployed copies that go when ``left_out`` does.

    A deployment view draws one line between two instances however many
    relationships they have, so it goes only when all of them do.
    """
    pairs: dict[tuple[str, str], bool] = {}
    for copy in replicated_relationships(workspace, environment):
        gone = copy.relationship.id in left_out
        pairs[copy.pair] = pairs.get(copy.pair, True) and gone
    return [pair for pair, gone in pairs.items() if gone]


def _own_view(
    entry: dict[str, Any],
    index: int,
    projection: Projection,
    nodes: Mapping[str, _Node],
    report: Report,
) -> View | None:
    workspace = projection.workspace

    def text(name: str) -> str:
        value = entry.get(name, "")
        if isinstance(value, str):
            return value.strip()
        report((index, name), "must be text")
        return ""

    for name in entry:
        if name not in _FIELDS:
            report(
                (index, name),
                f"no such field; a view has {', '.join(_FIELDS)}",
            )
    key = text("key")
    if not key or slug(key) != key:
        report(
            (index, "key"),
            "a view needs a key of letters, digits, - and _; left out",
        )
        return None
    kind = text("type").replace("-", "").replace(" ", "").lower()
    kind = _TYPE_ALIASES.get(kind, kind)
    if kind not in _TYPES:
        report((index, "type"), f"must be one of {', '.join(_TYPES)}; left out")
        return None
    scope = _scope(kind, text("scope"), projection)
    if scope is None:
        needs = {
            "context": "a system",
            "containers": "a system that has containers",
            "components": "a container that has components",
            "deployment": "a system, or nothing, and something must be deployed",
            "landscape": "nothing",
        }[kind]
        report((index, "scope"), f"the scope of a {kind} view is {needs}; left out")
        return None
    view = View(
        type=_TYPES[kind],
        key=key,
        element_id=scope,
        container_id=scope if kind == "components" else "",
        title=text("title") or key,
        description=text("description"),
        environment=(projection.environment or "") if kind == "deployment" else "",
    )
    if "direction" in entry:
        direction = _DIRECTIONS.get(text("direction").lower())
        if direction is None:
            report((index, "direction"), f"must be one of {', '.join(_DIRECTIONS)}")
        else:
            view.auto_layout = AutomaticLayout(rank_direction=direction)
    properties = entry.get("properties", {})
    if isinstance(properties, dict):
        view.properties.update(
            {
                name: _property(value)
                for name, value in properties.items()
                if not isinstance(value, dict)
            }
        )
    else:
        report((index, "properties"), "must be an object")

    left_out_lines: dict[str, None] = {}

    def ids(name: str) -> tuple[bool, list[str]]:
        """Whether ``*`` is among the terms, and what the others draw."""
        terms = entry.get(name, [])
        terms = terms.split(",") if isinstance(terms, str) else terms
        if not isinstance(terms, list) or not all(isinstance(t, str) for t in terms):
            report((index, name), "must be a list of ids, tag:… and group:…")
            return False, []
        everything = False
        found: dict[str, None] = {}
        lines: list[str] = []
        for term in filter(None, map(str.strip, terms)):
            if term == "*":
                everything = True
                continue
            if name == "exclude":
                lines = _lines(term, projection, nodes)
                left_out_lines.update(dict.fromkeys(lines))
            elif term in projection.relationship_ids and term not in nodes:
                report(
                    (index, name),
                    f"'{term}' is a relationship; one is drawn when both its "
                    "ends are, so include those",
                )
                continue
            matched = [
                eid
                for nid in _matches(term, kind, nodes)
                for eid in (
                    nodes[nid].deployed if kind == "deployment" else nodes[nid].static
                )
            ]
            if not matched and not lines:
                report((index, name), f"'{term}' matches nothing this view can show")
            found.update(dict.fromkeys(matched))
        return everything, list(found)

    everything, view.included_ids = ids("include")
    view.include_all = everything or "include" not in entry
    if not view.include_all and not view.included_ids:
        report((index, "include"), "nothing to show; left out")
        return None
    left_out, view.excluded_ids = ids("exclude")
    if left_out:
        report((index, "exclude"), "'*' would leave nothing; ignored")
    view.excluded_relationship_ids = list(left_out_lines)
    if kind == "deployment" and left_out_lines:
        view.excluded_instance_pairs = _instance_pairs(
            workspace, view.environment, left_out_lines
        )
    return view


def _property(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return ", ".join(map(str, value))
    return str(value)


def _scope(kind: str, written: str, projection: Projection) -> str | None:
    """The element a view is of; empty for none, ``None`` if it cannot be.

    Left out, it is the only one it could be.
    """
    systems = projection.workspace.software_systems
    if kind == "landscape":
        return None if written else ""
    if kind == "deployment":
        fits = projection.environment is not None and (
            not written or any(s.id == written for s in systems)
        )
        return written if fits else None
    candidates = {
        "context": [s.id for s in systems],
        "containers": [s.id for s in systems if s.containers],
        "components": [c.id for s in systems for c in s.containers if c.components],
    }[kind]
    if not written and len(candidates) == 1:
        return candidates[0]
    return written if written in candidates else None


def _place(workspace: Workspace, view: View) -> None:
    """Put a view with its own type's, over a created one of the same key."""
    views = workspace.views
    home = {
        ViewType.SYSTEM_LANDSCAPE: views.system_landscape_views,
        ViewType.SYSTEM_CONTEXT: views.system_context_views,
        ViewType.CONTAINER: views.container_views,
        ViewType.COMPONENT: views.component_views,
        ViewType.DEPLOYMENT: views.deployment_views,
    }[view.type]
    for made in (
        views.system_landscape_views,
        views.system_context_views,
        views.container_views,
        views.component_views,
        views.deployment_views,
        views.dynamic_views,
    ):
        for at, other in enumerate(made):
            if other.key != view.key:
                continue
            if made is home:
                home[at] = view
                return
            del made[at]
            break
    home.append(view)
