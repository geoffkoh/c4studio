"""FINOS CALM exporter (PP-291).

Writes a :class:`~c4studio.models.Workspace` as a CALM architecture
document, the inverse of :mod:`c4studio.languages.calm.project` as far as the two
models allow:

- People are ``actor`` nodes and software systems ``system`` nodes. A
  container or component's node type comes from its ``calm.node-type``
  property, then a ``CALM:<type>`` tag, then its shape (a cylinder is a
  ``database``, a web browser or mobile device a ``webclient``), and is
  ``service`` otherwise. Containment is ``composed-of``.
- Relationships from a person are ``interacts``; every other is
  ``connects``. Technology goes in metadata, since CALM 1.4 has no
  protocol for it. Implied relationships are left out: CALM has no such
  idea, and they would come back as explicit ones.
- One deployment environment is written: deployment nodes and
  infrastructure nodes are ``network`` nodes, which FINOS's C4 mapping
  reads back as deployment nodes, and what each hosts is a
  ``deployed-in`` relationship.
- The CALM CLI rejects empty strings, so a node or flow without a
  description is described by its name, and other empty fields are left
  out.
- Dynamic views are flows. A step names a relationship by id, or by its
  ends (``src__dst``, as the DSL writes it), and a step that runs against
  a relationship's direction is a ``destination-to-source`` transition.

What CALM cannot hold is reported as ``calm-export:*`` warnings and left
out, never guessed. A workspace that was read from CALM is not exported
through here: the CLI writes its original document back.
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from dataclasses import dataclass, field
from typing import Any

from c4studio.diagnostics import Diagnostic, Severity
from c4studio.graph.notation import SHAPE, read_settings
from c4studio.graph.titles import shown_title
from c4studio.languages.calm.project import GROUP_KEY
from c4studio.models import (
    Component,
    Container,
    CustomElement,
    DeploymentNode,
    Person,
    Relationship,
    View,
    Workspace,
    endpoint_group,
    step_ends,
)
from c4studio.models.enums import Shape

#: The CALM release this exporter writes.
CALM_SCHEMA = "https://calm.finos.org/release/1.4/meta/calm.json"

#: A node-type property written by :mod:`c4studio.languages.calm.project`, read back.
NODE_TYPE_PROPERTY = "calm.node-type"
_NODE_TYPE_TAG = "CALM:"

_SHAPE_TYPES: dict[str, str] = {
    Shape.CYLINDER.value: "database",
    "Document": "data-asset",
    Shape.WEB_BROWSER.value: "webclient",
    Shape.MOBILE_DEVICE_PORTRAIT.value: "webclient",
    Shape.MOBILE_DEVICE_LANDSCAPE.value: "webclient",
}

JsonDict = dict[str, Any]


@dataclass
class CalmExport:
    """The exported document and what could not go into it.

    Attributes:
        document: The CALM architecture, ready for :func:`json.dumps`.
        diagnostics: ``calm-export:*`` warnings, one per thing left out.
    """

    document: JsonDict
    diagnostics: list[Diagnostic] = field(default_factory=list)

    def to_json(self) -> str:
        """Return the document as indented JSON with a trailing newline."""
        return json.dumps(self.document, indent=2, ensure_ascii=False) + "\n"


def _warning(message: str, code: str, element_id: str | None = None) -> Diagnostic:
    return Diagnostic(
        message=message,
        severity=Severity.WARNING,
        code=f"calm-export:{code}",
        element_id=element_id,
    )


def _shape(workspace: Workspace, tags: list[str]) -> str | None:
    """The shape the workspace's own styles give these tags, last rule wins.

    Only styles written in the workspace or its theme files count: a theme
    named by URL would mean a network fetch, and an export must not
    depend on one.
    """
    configuration = workspace.views.configuration
    styles = [
        *configuration.theme_file_styles.element_styles,
        *configuration.styles.element_styles,
    ]
    present = {"Element", *tags}
    shape: str | None = None
    for style in styles:
        if style.tag not in present:
            continue
        if style.shape is not None:
            shape = style.shape.value
        shape = read_settings((SHAPE,), style.properties).get(SHAPE.field, shape)
    return shape


def _metadata(technology: str, properties: dict[str, str], group: str = "") -> JsonDict:
    """Technology and the properties CALM has no field for.

    ``calm.*`` properties are c4studio's record of where an element came
    from, so they are not written back as metadata.
    """
    metadata: JsonDict = {}
    if technology:
        metadata["technology"] = technology
    for key, value in properties.items():
        if value and not key.startswith("calm."):
            metadata[key] = value
    if group:
        metadata[GROUP_KEY] = group
    return metadata


class _Exporter:
    """One export: the nodes and relationships written so far."""

    def __init__(self, workspace: Workspace, environment: str | None) -> None:
        self.workspace = workspace
        self.environment = environment
        self.nodes: list[JsonDict] = []
        self.relationships: list[JsonDict] = []
        self.flows: list[JsonDict] = []
        self.diagnostics: list[Diagnostic] = []
        self.node_ids: set[str] = set()
        self.relationship_ids: dict[str, str] = {}
        self.used_ids: set[str] = set()

    # -- ids -------------------------------------------------------------

    def _fresh(self, wanted: str) -> str:
        """``wanted``, or ``wanted-2``, ``-3`` … if it is already taken."""
        candidate, n = wanted, 1
        while candidate in self.used_ids:
            n += 1
            candidate = f"{wanted}-{n}"
        self.used_ids.add(candidate)
        return candidate

    # -- nodes -----------------------------------------------------------

    def _node_type(
        self, element: Container | Component | CustomElement, default: str = "service"
    ) -> str:
        declared = element.properties.get(NODE_TYPE_PROPERTY)
        if declared:
            return declared
        for tag in element.tags:
            if tag.startswith(_NODE_TYPE_TAG) and ":" not in tag[len(_NODE_TYPE_TAG) :]:
                return tag[len(_NODE_TYPE_TAG) :]
        shape = _shape(self.workspace, element.tags)
        return _SHAPE_TYPES.get(shape, default) if shape else default

    def _add_node(
        self,
        unique_id: str,
        node_type: str,
        name: str,
        description: str,
        metadata: JsonDict,
    ) -> None:
        node: JsonDict = {
            "unique-id": unique_id,
            "node-type": node_type,
            "name": name,
            # Required by the schema, and the CLI refuses an empty string.
            "description": description or name,
        }
        if metadata:
            node["metadata"] = metadata
        self.nodes.append(node)
        self.node_ids.add(unique_id)
        self.used_ids.add(unique_id)

    def _composed_of(self, parent: str, children: list[str]) -> None:
        if not children:
            return
        self.relationships.append(
            {
                "unique-id": self._fresh(f"{parent}-composed-of"),
                "relationship-type": {
                    "composed-of": {"container": parent, "nodes": children}
                },
            }
        )

    def static_model(self) -> None:
        ws = self.workspace
        for person in ws.people:
            self._add_node(
                person.id,
                person.properties.get(NODE_TYPE_PROPERTY, "actor"),
                person.name,
                person.description,
                _metadata("", person.properties, person.group),
            )
        for system in ws.software_systems:
            self._add_node(
                system.id,
                system.properties.get(NODE_TYPE_PROPERTY, "system"),
                system.name,
                system.description,
                _metadata("", system.properties, system.group),
            )
        for element in ws.custom_elements:
            # A custom element is a box on the landscape, so a system
            # unless it says otherwise.
            self._add_node(
                element.id,
                self._node_type(element, default="system"),
                element.name,
                element.description,
                _metadata("", element.properties, element.group),
            )
        for system in ws.software_systems:
            for container in system.containers:
                self._add_node(
                    container.id,
                    self._node_type(container),
                    container.name,
                    container.description,
                    _metadata(
                        container.technology, container.properties, container.group
                    ),
                )
                for component in container.components:
                    self._add_node(
                        component.id,
                        self._node_type(component),
                        component.name,
                        component.description,
                        _metadata(
                            component.technology,
                            component.properties,
                            component.group,
                        ),
                    )
        # Relationships after every node, so their ids can avoid the nodes'.
        for system in ws.software_systems:
            self._composed_of(system.id, [c.id for c in system.containers])
            for container in system.containers:
                self._composed_of(container.id, [c.id for c in container.components])

    # -- deployment ------------------------------------------------------

    def _chosen_environment(self) -> str | None:
        environments = list(
            dict.fromkeys(
                [*self.workspace.deployment_environments]
                + [n.environment for n in self.workspace.deployment_nodes]
            )
        )
        environments = [e for e in environments if e]
        if self.environment is not None:
            if self.environment not in environments:
                known = ", ".join(environments) or "none"
                raise CalmExportError(
                    f"no deployment environment named {self.environment!r} (known: {known})"
                )
            return self.environment
        if not environments:
            return None
        if len(environments) > 1:
            self.diagnostics.append(
                _warning(
                    f"CALM holds one deployment; wrote {environments[0]!r} and left out "
                    f"{', '.join(repr(e) for e in environments[1:])} "
                    "(choose one with --environment)",
                    "environment",
                )
            )
        return environments[0]

    def deployment(self) -> None:
        environment = self._chosen_environment()
        if environment is None:
            return
        roots = [
            n for n in self.workspace.deployment_nodes if n.environment == environment
        ]
        hosted: list[tuple[str, list[str]]] = []

        def visit(node: DeploymentNode) -> None:
            if node.id in self.used_ids:
                self.diagnostics.append(
                    _warning(
                        f"deployment node {node.name!r} has the id {node.id!r} of another "
                        "element; left out",
                        "id-clash",
                        node.id,
                    )
                )
                return
            self._add_node(
                node.id,
                node.properties.get(NODE_TYPE_PROPERTY, "network"),
                node.name,
                node.description,
                _metadata(node.technology, node.properties, node.group),
            )
            children: list[str] = []
            for infra in node.infrastructure_nodes:
                self._add_node(
                    infra.id,
                    infra.properties.get(NODE_TYPE_PROPERTY, "network"),
                    infra.name,
                    infra.description,
                    _metadata(infra.technology, infra.properties),
                )
                children.append(infra.id)
            for child in node.children:
                visit(child)
                if child.id in self.node_ids:
                    children.append(child.id)
            children.extend(
                i.software_system_id for i in node.software_system_instances
            )
            children.extend(i.container_id for i in node.container_instances)
            hosted.append((node.id, list(dict.fromkeys(children))))

        for root in roots:
            visit(root)
        for host, children in hosted:
            if children:
                self.relationships.append(
                    {
                        "unique-id": self._fresh(f"{host}-deployed-in"),
                        "relationship-type": {
                            "deployed-in": {"container": host, "nodes": children}
                        },
                    }
                )

    # -- relationships ---------------------------------------------------

    def _explicit(self) -> Iterator[Relationship]:
        """Relationships as written: implied ones carry the id they came from."""
        for relationship in self.workspace.relationships:
            if not relationship.linked_relationship_id:
                yield relationship

    def relationships_(self) -> None:
        for relationship in self._explicit():
            src, dst = relationship.source_id, relationship.destination_id
            label = relationship.id or f"{src} -> {dst}"
            if endpoint_group(src) is not None or endpoint_group(dst) is not None:
                self.diagnostics.append(
                    _warning(
                        f"relationship {label} ends at a group, which CALM cannot hold "
                        "outside an ecosystem; left out",
                        "group-endpoint",
                    )
                )
                continue
            if src not in self.node_ids or dst not in self.node_ids:
                # An end in another deployment environment, or an instance:
                # report only what the reader would have expected to see.
                if self.workspace.find_element(src) and self.workspace.find_element(
                    dst
                ):
                    self.diagnostics.append(
                        _warning(
                            f"relationship {label} ends outside the exported deployment; "
                            "left out",
                            "not-exported",
                        )
                    )
                continue
            source = self.workspace.find_element(src)
            if isinstance(source, Person):
                kind: JsonDict = {"interacts": {"actor": src, "nodes": [dst]}}
            else:
                kind = {
                    "connects": {"source": {"node": src}, "destination": {"node": dst}}
                }
            unique_id = self._fresh(relationship.id or f"{src}-to-{dst}")
            if relationship.id:
                self.relationship_ids[relationship.id] = unique_id
            self.relationship_ids.setdefault(f"{src}__{dst}", unique_id)
            entry: JsonDict = {"unique-id": unique_id}
            if relationship.description:
                entry["description"] = relationship.description
            entry["relationship-type"] = kind
            metadata = _metadata(relationship.technology, relationship.properties)
            if metadata:
                entry["metadata"] = metadata
            self.relationships.append(entry)

    # -- flows -----------------------------------------------------------

    def _step(self, step_id: str) -> tuple[str, str] | None:
        """The exported relationship a dynamic step uses, and its direction."""
        if step_id in self.relationship_ids:
            return self.relationship_ids[step_id], "source-to-destination"
        ends = step_ends(
            step_id, lambda eid: self.workspace.find_element(eid) is not None
        )
        if ends is None:
            linked = next(
                (r for r in self.workspace.relationships if r.id == step_id), None
            )
            if linked is None or not linked.linked_relationship_id:
                return None
            target = self.relationship_ids.get(linked.linked_relationship_id)
            return (target, "source-to-destination") if target else None
        src, dst = ends
        reverse = self.relationship_ids.get(f"{dst}__{src}")
        if reverse:
            return reverse, "destination-to-source"
        # An implied relationship stands for the one it came from.
        for relationship in self.workspace.relationships:
            if (
                relationship.source_id == src
                and relationship.destination_id == dst
                and relationship.linked_relationship_id
            ):
                target = self.relationship_ids.get(relationship.linked_relationship_id)
                if target:
                    return target, "source-to-destination"
        return None

    def flows_(self) -> None:
        for view in self.workspace.views.dynamic_views:
            transitions = list(self._transitions(view))
            if not transitions:
                if view.relationship_views:
                    self.diagnostics.append(
                        _warning(
                            f"dynamic view {view.key!r} has no step CALM can name; left out",
                            "flow",
                        )
                    )
                continue
            title = shown_title(self.workspace, view) or view.key
            self.flows.append(
                {
                    "unique-id": self._fresh(view.key),
                    "name": title,
                    "description": view.description or title,
                    "transitions": transitions,
                }
            )

    def _transitions(self, view: View) -> Iterator[JsonDict]:
        sequence = 0
        for step in view.relationship_views:
            found = self._step(step.id)
            if found is None:
                self.diagnostics.append(
                    _warning(
                        f"dynamic view {view.key!r}: step {step.id!r} names no exported "
                        "relationship; left out",
                        "flow-step",
                    )
                )
                continue
            unique_id, direction = found
            if step.response:
                direction = (
                    "destination-to-source"
                    if direction == "source-to-destination"
                    else "source-to-destination"
                )
            sequence += 1
            transition: JsonDict = {
                "relationship-unique-id": unique_id,
                "sequence-number": sequence,
            }
            if step.description:
                transition["description"] = step.description
            if direction != "source-to-destination":
                transition["direction"] = direction
            yield transition

    # -- document --------------------------------------------------------

    def document(self) -> JsonDict:
        document: JsonDict = {"$schema": CALM_SCHEMA}
        metadata: JsonDict = {}
        if self.workspace.name:
            metadata["name"] = self.workspace.name
        if self.workspace.description:
            metadata["description"] = self.workspace.description
        if metadata:
            document["metadata"] = metadata
        document["nodes"] = self.nodes
        document["relationships"] = self.relationships
        if self.flows:
            document["flows"] = self.flows
        return document


class CalmExportError(ValueError):
    """The export was asked for something the workspace does not have."""


def export_calm(workspace: Workspace, *, environment: str | None = None) -> CalmExport:
    """Export a workspace as a CALM architecture.

    Args:
        workspace: The workspace to export.
        environment: The deployment environment to write. ``None`` writes
            the first, with a warning when there are more.

    Returns:
        The document and a warning for everything left out of it.

    Raises:
        CalmExportError: ``environment`` names no environment.
    """
    exporter = _Exporter(workspace, environment)
    exporter.static_model()
    exporter.deployment()
    exporter.relationships_()
    exporter.flows_()
    return CalmExport(exporter.document(), exporter.diagnostics)


__all__ = [
    "CALM_SCHEMA",
    "CalmExport",
    "CalmExportError",
    "export_calm",
]
