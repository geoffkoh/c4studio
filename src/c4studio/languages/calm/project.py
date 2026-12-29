"""A CALM architecture as a c4studio workspace (PP-288).

The C4 shape follows FINOS's own projection (``calm docify``'s
``c4-diagram`` widget), so a document draws the same here as in FINOS's
tools:

* a node's C4 kind comes from the mapping (:mod:`c4studio.languages.calm.mapping`);
  a type the mapping does not name is a software system, or one level
  below its parent;
* only ``composed-of`` builds the hierarchy. A node inside a parent of the
  same or a lower level is shown one level below it ("demote");
* containers that no system holds go into one implicit system, named after
  the architecture;
* ``connects`` and ``interacts`` become relationships; ``deployed-in``
  becomes a deployment environment.

Where c4studio's model cannot hold what CALM says, the projection keeps
what it can and says so in a diagnostic: nothing is dropped silently. The
choices are written down in ``docs/calm-plan.md`` and listed against the
FINOS projection in ``docs/structurizr-parity.md``.

Ids are CALM's ``unique-id`` unchanged, except:

* ``calm:architecture``, the implicit system;
* ``deploy:<id>``, a deployment node for a node that is also drawn on the
  static views (a system something is deployed in);
* ``<child>@<host>``, an instance of a container or system on a host;
* ``<relationship>/<node>``, one relationship per target of an
  ``interacts`` with more than one.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from c4studio.diagnostics import Diagnostic, Severity
from c4studio.languages.calm.document import CalmDocument, CalmNode, CalmRelationship
from c4studio.languages.calm.locator import Locator, dotted
from c4studio.languages.calm.mapping import C4Kind, C4Mapping, default_mapping
from c4studio.languages.shared.implied import apply_implied_relationships
from c4studio.models import (
    Component,
    Container,
    ContainerInstance,
    DeploymentNode,
    InfrastructureNode,
    Location,
    Person,
    Perspective,
    Relationship,
    SoftwareSystem,
    SoftwareSystemInstance,
    Workspace,
    group_endpoint,
)

IMPLICIT_SYSTEM_ID = "calm:architecture"
DEFAULT_ENVIRONMENT = "Default"
GROUP_SEPARATOR = "/"

_LEVEL: dict[str, int] = {"software-system": 1, "container": 2, "component": 3}
_KIND_AT_LEVEL: dict[int, C4Kind] = {
    1: "software-system",
    2: "container",
    3: "component",
}
_NOT_A_PARENT = {"enterprise-boundary", "deployment-node", "hidden", "person"}
_DRAWN = {"person", "software-system", "container", "component"}


@dataclass
class _Element:
    """A node's place in C4, before it becomes a model object."""

    node: CalmNode
    kind: C4Kind
    parent: str | None = None
    external: bool = False
    group: list[str] = field(default_factory=list)
    composed_in: str | None = None


@dataclass
class Projection:
    """The workspace, and what the projection decided along the way.

    Attributes:
        workspace: The model and its views.
        kinds: Each node's C4 kind, by node id.
        relationship_ids: Each CALM relationship's model relationship ids,
            more than one for an ``interacts`` with several targets, none
            for one that is not drawn.
        environment: The deployment environment's name, when there is one.
    """

    workspace: Workspace
    kinds: dict[str, str] = field(default_factory=dict)
    relationship_ids: dict[str, list[str]] = field(default_factory=dict)
    environment: str | None = None


def project(
    document: CalmDocument,
    *,
    name: str,
    path: Path | None = None,
    locator: Locator | None = None,
    mapping: C4Mapping | None = None,
) -> Projection:
    """Build the workspace a CALM architecture describes.

    Args:
        document: The architecture, as the reader accepted it.
        name: What to call it when its metadata gives no name; usually the
            file's stem.
        path: The file, named in every diagnostic.
        locator: Positions in the file's text, for the diagnostics.
        mapping: The C4 mapping; FINOS's default when omitted.

    Returns:
        The projection. Its workspace has no views; see
        :mod:`c4studio.languages.calm.views`.
    """
    return _Projector(document, name, path, locator, mapping or default_mapping()).run()


class _Projector:
    def __init__(
        self,
        document: CalmDocument,
        name: str,
        path: Path | None,
        locator: Locator | None,
        mapping: C4Mapping,
    ) -> None:
        self.doc = document
        self.path = path
        self.locator = locator
        self.mapping = mapping
        self.nodes = {n.unique_id: n for n in document.nodes}
        metadata = _metadata(document.metadata)
        self.name = metadata.get("name") or name
        self.workspace = Workspace(
            name=self.name, description=metadata.get("description", "")
        )
        self.diagnostics = self.workspace.diagnostics
        self.parent: dict[str, str] = {}
        self.deployed_in: dict[str, str] = {}
        self.elements: dict[str, _Element] = {}
        # Node id → the deployment elements it is drawn as.
        self.deployed: dict[str, list[str]] = {}
        self.result = Projection(self.workspace)

    # ------------------------------------------------------------------
    # Reporting
    # ------------------------------------------------------------------

    def report(
        self,
        place: Sequence[str | int],
        message: str,
        code: str,
        element_id: str | None = None,
        severity: Severity = Severity.WARNING,
    ) -> None:
        found = self.locator.nearest(place) if self.locator is not None else None
        line, column = found if found is not None else (None, None)
        diagnostic = Diagnostic(
            message=f"{dotted(place)}: {message}",
            severity=severity,
            path=self.path,
            line=line,
            column=column,
            code=f"calm:{code}",
            element_id=element_id,
        )
        self.diagnostics.append(diagnostic)
        self.workspace.parse_warnings.append(str(diagnostic))

    # ------------------------------------------------------------------
    # The run
    # ------------------------------------------------------------------

    def run(self) -> Projection:
        self.hierarchy()
        for node in self.doc.nodes:
            self.resolve(node.unique_id)
        self.implicit_system()
        self.enterprise()
        self.build_static()
        self.build_deployment()
        self.build_relationships()
        self.workspace_properties()
        apply_implied_relationships(self.workspace)
        self.collisions()
        self.result.kinds = {i: e.kind for i, e in self.elements.items()}
        return self.result

    def collisions(self) -> None:
        """An id the projection made up must not be one the document uses."""
        model = self.workspace.model
        ids = [p.id for p in model.people]
        for system in model.software_systems:
            ids.append(system.id)
            for container in system.containers:
                ids.append(container.id)
                ids += [c.id for c in container.components]
        stack = list(model.deployment_nodes)
        while stack:
            dn = stack.pop()
            stack += dn.children
            ids.append(dn.id)
            ids += [i.id for i in dn.infrastructure_nodes]
            ids += [i.id for i in dn.container_instances]
            ids += [i.id for i in dn.software_system_instances]
        ids += [r.id for r in model.relationships if r.id]
        seen: set[str] = set()
        for made in ids:
            if made in seen:
                self.report(
                    (),
                    f"the id '{made}' is used twice once CALM is drawn as C4; "
                    "rename the node or relationship that uses it",
                    "id-collision",
                    made,
                    Severity.ERROR,
                )
            seen.add(made)

    # ------------------------------------------------------------------
    # Structure
    # ------------------------------------------------------------------

    def hierarchy(self) -> None:
        """``composed-of`` parents and ``deployed-in`` hosts; first wins."""
        for rel in self.doc.relationships:
            if rel.kind not in ("composed-of", "deployed-in") or rel.container is None:
                continue
            table = self.parent if rel.kind == "composed-of" else self.deployed_in
            for i, child in enumerate(rel.nodes):
                place = (
                    "relationships",
                    rel.index,
                    "relationship-type",
                    rel.kind,
                    "nodes",
                    i,
                )
                if child in table:
                    self.report(
                        place,
                        f"'{child}' is already {rel.kind} '{table[child]}'; "
                        "the first one is used",
                        "conflict",
                        child,
                    )
                elif rel.kind == "composed-of" and self.is_ancestor_or_self(
                    child, rel.container
                ):
                    self.report(
                        place,
                        f"'{child}' already holds '{rel.container}', so it cannot "
                        "be composed into it",
                        "composed-of-cycle",
                        child,
                    )
                else:
                    table[child] = rel.container

    def is_ancestor_or_self(self, candidate: str, of: str) -> bool:
        current: str | None = of
        seen: set[str] = set()
        while current is not None and current not in seen:
            if current == candidate:
                return True
            seen.add(current)
            current = self.parent.get(current)
        return False

    def ancestors(self, node_id: str) -> list[str]:
        chain: list[str] = []
        seen = {node_id}
        current = self.parent.get(node_id)
        while current is not None and current not in seen:
            chain.append(current)
            seen.add(current)
            current = self.parent.get(current)
        return chain

    def mapped(self, node_id: str) -> C4Kind | None:
        entry = self.mapping.node_types.get(self.nodes[node_id].node_type)
        return entry.kind if entry else None

    def resolve(self, node_id: str) -> _Element:
        """The node's C4 kind and parent, as FINOS's projection decides."""
        if node_id in self.elements:
            return self.elements[node_id]
        node = self.nodes[node_id]
        chain = self.ancestors(node_id)
        parent_index = next(
            (i for i, a in enumerate(chain) if self.mapped(a) not in _NOT_A_PARENT),
            -1,
        )
        parent_id = chain[parent_index] if parent_index >= 0 else None
        entry = self.mapping.node_types.get(node.node_type)
        element = _Element(
            node,
            kind=entry.kind if entry else "software-system",
            external=bool(entry and entry.external),
            # Ecosystems between the node and its C4 parent are its groups.
            group=[
                self.nodes[a].name
                for a in reversed(chain[: parent_index if parent_index >= 0 else None])
                if self.mapped(a) == "enterprise-boundary"
            ]
            + _own_group(node.metadata),
        )
        self.elements[node_id] = element
        parent = self.resolve(parent_id) if parent_id is not None else None
        parent_level = _LEVEL.get(parent.kind, 0) if parent else 0
        level = _LEVEL.get(element.kind)
        place = ("nodes", node.index)
        if entry is None:
            if parent_level > 0:
                element.kind = _KIND_AT_LEVEL[min(parent_level + 1, 3)]
        elif level is not None and parent is not None and level <= parent_level:
            shown = _KIND_AT_LEVEL[min(parent_level + 1, 3)]
            if self.mapping.nesting == "strict":
                self.report(
                    place,
                    f"mapped as {entry.kind}, but it is inside the {parent.kind} "
                    f"'{parent.node.name}'; shown as a {shown}",
                    "strict-nesting",
                    node_id,
                )
            element.kind = shown
        element.parent = parent_id
        if element.kind == "person" and parent is not None:
            self.report(
                place,
                f"a person cannot be inside the {parent.kind} '{parent.node.name}'; "
                "it is drawn on its own",
                "person-inside",
                node_id,
            )
            element.parent = None
        if parent is not None and parent.kind == "component" and element.kind in _LEVEL:
            # C4 stops at components: flatten into the component's container.
            element.kind = "component"
            element.composed_in = parent_id
            element.parent = parent.parent
            self.report(
                place,
                f"inside the component '{parent.node.name}'; C4 has no level below "
                "components, so it is drawn beside it",
                "inside-component",
                node_id,
            )
        if element.kind == "component" and (
            element.parent is None or self.resolve(element.parent).kind != "container"
        ):
            self.report(
                place,
                "a component with no container above it is drawn as a container",
                "component-without-container",
                node_id,
            )
            element.kind = "container"
        if (
            element.kind == "container"
            and element.parent is not None
            and self.resolve(element.parent).kind != "software-system"
        ):
            element.parent = None
        return element

    def implicit_system(self) -> None:
        orphans = [
            e for e in self.elements.values() if e.kind == "container" and not e.parent
        ]
        if not orphans:
            return
        for orphan in orphans:
            orphan.parent = IMPLICIT_SYSTEM_ID
        self.implicit = SoftwareSystem(
            id=IMPLICIT_SYSTEM_ID,
            name=self.name,
            description="The containers that no software system in the "
            "architecture holds",
            tags=["CALM:implicit-system"],
        )

    def enterprise(self) -> None:
        """With any ecosystem, what is outside every ecosystem is external."""
        if not any(e.kind == "enterprise-boundary" for e in self.elements.values()):
            return
        for node_id, element in self.elements.items():
            if element.kind not in _DRAWN:
                continue
            if not any(
                self.mapped(a) == "enterprise-boundary" for a in self.ancestors(node_id)
            ):
                element.external = True

    # ------------------------------------------------------------------
    # Model objects
    # ------------------------------------------------------------------

    def build_static(self) -> None:
        model = self.workspace.model
        systems: dict[str, SoftwareSystem] = {}
        ordered_systems: list[SoftwareSystem] = []
        containers: dict[str, Container] = {}
        implicit = getattr(self, "implicit", None)
        if implicit is not None:
            systems[IMPLICIT_SYSTEM_ID] = implicit
            ordered_systems.append(implicit)
        ordered = list(self.elements.values())
        for level in ("person", "software-system", "container", "component"):
            for element in ordered:
                if element.kind != level:
                    continue
                node = element.node
                common: dict[str, Any] = {
                    "id": node.unique_id,
                    "name": node.name,
                    "description": node.description,
                    "tags": self.tags(node, element),
                    "properties": self.properties(node, element),
                    "perspectives": _perspectives(node.controls),
                    "group": GROUP_SEPARATOR.join(element.group),
                }
                if level == "person":
                    model.people.append(Person(**common, location=_location(element)))
                elif level == "software-system":
                    system = SoftwareSystem(**common, location=_location(element))
                    # setdefault: a clash with the implicit system is kept
                    # for collisions() to report, not silently replaced.
                    systems.setdefault(system.id, system)
                    ordered_systems.append(system)
                elif level == "container":
                    container = Container(
                        **common,
                        technology=_technology(node.metadata),
                        parent_id=element.parent or "",
                    )
                    containers[container.id] = container
                    systems[element.parent or IMPLICIT_SYSTEM_ID].containers.append(
                        container
                    )
                else:
                    containers[element.parent or ""].components.append(
                        Component(
                            **common,
                            technology=_technology(node.metadata),
                            parent_id=element.parent or "",
                        )
                    )
        # Systems in document order, the implicit one first: it holds the
        # containers nothing else does, which is usually most of them.
        model.software_systems.extend(ordered_systems)
        grouped = any(e.group for e in self.elements.values())
        if len(model.software_systems) > 1 or self.parent or grouped:
            model.properties["structurizr.groupSeparator"] = GROUP_SEPARATOR

    def tags(self, node: CalmNode, element: _Element) -> list[str]:
        tags = [f"CALM:{node.node_type}"]
        tags += [f"CALM:control:{cid}" for cid in node.controls]
        if element.external and element.kind in ("container", "component"):
            tags.append("External")
        return [*tags, *_own_tags(node.metadata)]

    def properties(self, node: CalmNode, element: _Element) -> dict[str, str]:
        props = {"calm.node-type": node.node_type}
        props.update(_metadata_properties(node.metadata))
        for interface in node.interfaces:
            iid = interface.get("unique-id")
            if isinstance(iid, str):
                props.update(
                    _flatten(
                        f"calm.interface.{_key(iid)}",
                        {k: v for k, v in interface.items() if k != "unique-id"},
                    )
                )
        props.update(_control_properties(node.controls))
        for key in ("detailed-architecture", "required-pattern"):
            value = node.details.get(key)
            if isinstance(value, str):
                props[f"calm.{key}"] = value
        if element.composed_in:
            props["calm.composed-in"] = element.composed_in
        return props

    def build_deployment(self) -> None:
        """``deployed-in`` as one deployment environment.

        A host becomes a deployment node. A ``network`` (any node the
        mapping makes a deployment node) that is deployed in a host and
        hosts nothing itself, such as a load balancer, becomes an
        infrastructure node, so it is drawn and its connections with it.
        """
        network = {i for i, e in self.elements.items() if e.kind == "deployment-node"}
        hosts = set(self.deployed_in.values()) | network
        if not hosts:
            return
        infrastructure = {
            i
            for i in network
            if i in self.deployed_in and i not in self.deployed_in.values()
        }
        hosts -= infrastructure
        metadata = _metadata(self.doc.metadata)
        environment = metadata.get("environment") or DEFAULT_ENVIRONMENT
        self.result.environment = environment
        model = self.workspace.model
        model.deployment_environments.append(environment)
        nodes: dict[str, DeploymentNode] = {}
        for host in [n.unique_id for n in self.doc.nodes if n.unique_id in hosts]:
            element = self.elements[host]
            node = element.node
            nodes[host] = DeploymentNode(
                id=host if element.kind == "deployment-node" else f"deploy:{host}",
                name=node.name,
                description=node.description,
                technology=_technology(node.metadata) or node.node_type,
                environment=environment,
                group=GROUP_SEPARATOR.join(_own_group(node.metadata)),
                tags=self.tags(node, element),
                properties=self.properties(node, element),
                perspectives=_perspectives(node.controls),
            )
        for host_id, dn in nodes.items():
            # A network host is itself a deployment element, so a
            # relationship can end at it (a load balancer forwarding to a
            # pod, say).
            if self.elements[host_id].kind == "deployment-node":
                self.deployed.setdefault(host_id, []).append(dn.id)
            outer = self.deployed_in.get(host_id)
            if outer in nodes:
                dn.parent_id = nodes[outer].id
                nodes[outer].children.append(dn)
            else:
                model.deployment_nodes.append(dn)
        for child, host in self.deployed_in.items():
            if child in nodes:
                continue  # a host inside a host: nested above
            element = self.elements[child]
            instance_id = f"{child}@{host}"
            if child in infrastructure:
                node = element.node
                nodes[host].infrastructure_nodes.append(
                    InfrastructureNode(
                        id=child,
                        name=node.name,
                        description=node.description,
                        technology=_technology(node.metadata) or node.node_type,
                        tags=self.tags(node, element),
                        properties=self.properties(node, element),
                        perspectives=_perspectives(node.controls),
                        parent_id=nodes[host].id,
                    )
                )
                self.deployed[child] = [child]
            elif element.kind == "container":
                nodes[host].container_instances.append(
                    ContainerInstance(
                        id=instance_id, container_id=child, environment=environment
                    )
                )
                self.deployed.setdefault(child, []).append(instance_id)
            elif element.kind == "software-system":
                nodes[host].software_system_instances.append(
                    SoftwareSystemInstance(
                        id=instance_id,
                        software_system_id=child,
                        environment=environment,
                    )
                )
                self.deployed.setdefault(child, []).append(instance_id)
            else:
                rel = next(
                    r
                    for r in self.doc.relationships
                    if r.kind == "deployed-in" and child in r.nodes
                )
                self.report(
                    ("relationships", rel.index, "relationship-type", "deployed-in"),
                    f"'{child}' is a {element.kind}, which cannot be deployed; left "
                    "off the deployment view",
                    "not-deployable",
                    child,
                )

    def build_relationships(self) -> None:
        for rel in self.doc.relationships:
            place = ("relationships", rel.index)
            if rel.kind == "options":
                self.report(
                    (*place, "relationship-type", "options"),
                    "`options` belongs in a pattern; an architecture should have "
                    "chosen one, so it is not drawn",
                    "options",
                )
                continue
            if rel.kind == "connects":
                assert rel.source is not None and rel.destination is not None
                pairs = [(rel.source.node, rel.destination.node)]
            elif rel.kind == "interacts":
                assert rel.actor is not None
                pairs = [(rel.actor, target) for target in rel.nodes]
            else:
                continue
            ids: list[str] = []
            for source, destination in pairs:
                base = (
                    rel.unique_id
                    if len(pairs) == 1
                    else f"{rel.unique_id}/{destination}"
                )
                ids += self.add_relationship(rel, place, base, source, destination)
            self.result.relationship_ids[rel.unique_id] = ids

    def add_relationship(
        self,
        rel: CalmRelationship,
        place: Sequence[str | int],
        rid: str,
        source: str,
        destination: str,
    ) -> list[str]:
        """Add one CALM relationship end pair; return the model ids made."""
        kinds = (self.elements[source].kind, self.elements[destination].kind)
        for end, kind in zip((source, destination), kinds, strict=True):
            if kind == "hidden":
                self.report(
                    place,
                    f"not drawn: '{end}' is hidden by the C4 mapping",
                    "not-drawn",
                    end,
                )
                return []
            if kind == "enterprise-boundary" and not any(
                end in self.ancestors(i) for i in self.elements
            ):
                self.report(
                    place,
                    f"not drawn: the ecosystem '{end}' holds nothing, so its group "
                    "is drawn nowhere",
                    "not-drawn",
                    end,
                )
                return []
        if "deployment-node" in kinds:
            # Infrastructure: drawn between deployment elements only.
            sources = self.deployed.get(source, [])
            destinations = self.deployed.get(destination, [])
            if not sources or not destinations:
                missing = source if not sources else destination
                self.report(
                    place,
                    f"not drawn: it involves a network, which is drawn only on the "
                    f"deployment view, and '{missing}' is not deployed",
                    "not-drawn",
                    missing,
                )
                return []
            pairs = [(s, d) for s in sources for d in destinations]
            ids = [rid if len(pairs) == 1 else f"{rid}@{s}>{d}" for s, d in pairs]
        else:
            # An ecosystem is a group; the relationship ends at its boundary.
            pairs, ids = [(self.end(source), self.end(destination))], [rid]
        for (src, dst), model_id in zip(pairs, ids, strict=True):
            self.workspace.model.relationships.append(
                Relationship(
                    id=model_id,
                    source_id=src,
                    destination_id=dst,
                    description=rel.description,
                    technology=rel.protocol or _technology(rel.metadata),
                    tags=[
                        *(f"CALM:control:{cid}" for cid in rel.controls),
                        *_own_tags(rel.metadata),
                    ],
                    properties=self.relationship_properties(rel),
                    perspectives=_perspectives(rel.controls),
                )
            )
        return ids

    def end(self, node_id: str) -> str:
        """What a relationship end names: the element, or for an ecosystem
        its group (``group:<path>``, PP-289)."""
        element = self.elements[node_id]
        if element.kind != "enterprise-boundary":
            return node_id
        return group_endpoint(GROUP_SEPARATOR.join([*element.group, element.node.name]))

    def relationship_properties(self, rel: CalmRelationship) -> dict[str, str]:
        props = {
            "calm.relationship-id": rel.unique_id,
            "calm.relationship-type": rel.kind,
        }
        interfaces = [
            *(rel.source.interfaces if rel.source else ()),
            *(rel.destination.interfaces if rel.destination else ()),
        ]
        if interfaces:
            props["calm.interfaces"] = ", ".join(interfaces)
        props.update(_metadata_properties(rel.metadata))
        props.update(_control_properties(rel.controls))
        return props

    def workspace_properties(self) -> None:
        """Document metadata as workspace properties, so ``c4studio.*`` keys
        (schema, layout engine) work in a CALM document as in DSL."""
        props = self.workspace.properties
        # Top-level keys as written: `c4studio.layout.engine` must stay that.
        written = _merged(self.doc.metadata)
        props.update(
            _as_written({k: v for k, v in written.items() if k != OWN_VIEWS_KEY})
        )
        props.update(_control_properties(self.doc.controls))
        for i, adr in enumerate(self.doc.adrs):
            props[f"calm.adr.{i}"] = adr
        if self.doc.schema:
            props["calm.schema"] = self.doc.schema
        props["calm.version"] = self.doc.version


# ----------------------------------------------------------------------
# Helpers
# ----------------------------------------------------------------------


def _location(element: _Element) -> Location:
    return Location.EXTERNAL if element.external else Location.UNSPECIFIED


def _merged(metadata: Any) -> dict[str, Any]:
    """CALM metadata, an object or an array of objects, as one object."""
    merged: dict[str, Any] = {}
    if isinstance(metadata, dict):
        merged.update(metadata)
    elif isinstance(metadata, list):
        for item in metadata:
            if isinstance(item, dict):
                merged.update(item)
    return merged


def _metadata(metadata: Any) -> dict[str, str]:
    """CALM metadata as scalar strings under dotted keys."""
    return _flatten("", _merged(metadata))


#: Metadata keys that are settings for c4studio, not facts about the model.
OWN_PREFIX = "c4studio."

#: Tags to give one node or relationship, for a theme's rules to match
#: (PP-362). CALM has no tags of its own.
TAGS_KEY = "c4studio.tags"


#: The groups a node is drawn in, outermost first and joined by ``/``
#: (PP-410): a zone, say, which CALM has no word for.
GROUP_KEY = "c4studio.group"

#: Views the architecture defines itself (PP-410; read in ``views.py``).
OWN_VIEWS_KEY = "c4studio.calm.views"


def _own_group(metadata: Any) -> list[str]:
    """The groups ``c4studio.group`` names, outermost first."""
    written = _own_properties(metadata).get(GROUP_KEY, "")
    return [g for part in written.split(GROUP_SEPARATOR) if (g := part.strip())]


def _as_written(metadata: Mapping[str, Any]) -> dict[str, str]:
    """Metadata as properties, its top-level keys kept as they are written."""
    out: dict[str, str] = {}
    for key, value in metadata.items():
        if isinstance(value, Mapping | list):
            out.update(_flatten(key, value))
        else:
            out[key] = _scalar(value)
    return out


def _own_properties(metadata: Any) -> dict[str, str]:
    """The ``c4studio.*`` keys in a node's or relationship's metadata.

    Written dotted (``"c4studio.tags"``) or nested (``"c4studio":
    {"tags": …}``); a list becomes comma-separated text (PP-362).
    """
    return {
        key: value
        for key, value in _as_written(_merged(metadata)).items()
        if key.startswith(OWN_PREFIX)
    }


def _own_tags(metadata: Any) -> list[str]:
    """The tags ``c4studio.tags`` names, in order."""
    written = _own_properties(metadata).get(TAGS_KEY, "")
    return [tag for part in written.split(",") if (tag := part.strip())]


def _metadata_properties(metadata: Any) -> dict[str, str]:
    """Metadata as an element's or relationship's properties.

    What the architecture says goes under ``calm.metadata``; c4studio's own
    keys keep their names, so they mean what they mean in DSL.
    """
    facts = {
        key: value
        for key, value in _merged(metadata).items()
        if key != OWN_PREFIX[:-1] and not key.startswith(OWN_PREFIX)
    }
    return {
        **_flatten("calm.metadata", _metadata(facts)),
        **_own_properties(metadata),
    }


def _technology(metadata: Any) -> str:
    return _metadata(metadata).get("technology", "")


def _key(part: str) -> str:
    """A key part with its dots escaped, so it cannot split a property key."""
    return part.replace("%", "%25").replace(".", "%2E")


def _flatten(prefix: str, value: Any) -> dict[str, str]:
    """Scalars under ``value`` as dotted keys below ``prefix``."""
    out: dict[str, str] = {}

    def walk(key: str, item: Any) -> None:
        if isinstance(item, Mapping):
            for k, v in item.items():
                walk(f"{key}.{_key(str(k))}" if key else _key(str(k)), v)
        elif isinstance(item, list):
            if all(not isinstance(v, Mapping | list) for v in item):
                out[key] = ", ".join(_scalar(v) for v in item)
            else:
                for i, v in enumerate(item):
                    walk(f"{key}.{i}", v)
        elif key:
            out[key] = _scalar(item)

    walk(prefix, value)
    return out


def _scalar(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def _requirements(control: Any) -> list[dict[str, Any]]:
    if not isinstance(control, dict):
        return []
    items = control.get("requirements")
    return [r for r in items if isinstance(r, dict)] if isinstance(items, list) else []


def _control_properties(controls: Mapping[str, Any]) -> dict[str, str]:
    """``calm.control.<id>.…``: each requirement's URL and its configuration."""
    props: dict[str, str] = {}
    for cid, control in controls.items():
        base = f"calm.control.{_key(cid)}"
        if isinstance(control, dict) and isinstance(control.get("description"), str):
            props[f"{base}.description"] = control["description"]
        requirements = _requirements(control)
        for i, req in enumerate(requirements):
            at = base if len(requirements) == 1 else f"{base}.{i}"
            for key in ("requirement-url", "config-url"):
                if isinstance(req.get(key), str):
                    props[f"{at}.{key}"] = req[key]
            props.update(_flatten(f"{at}.config", req.get("config") or {}))
    return props


def _perspectives(controls: Mapping[str, Any]) -> list[Perspective]:
    """One perspective per control, so the Studio's perspective toggle shows
    where each control applies."""
    return [
        Perspective(
            name=cid,
            description=control.get("description", "")
            if isinstance(control, dict)
            else "",
            value=" ".join(
                str(r["requirement-url"])
                for r in _requirements(control)
                if isinstance(r.get("requirement-url"), str)
            ),
        )
        for cid, control in controls.items()
    ]
