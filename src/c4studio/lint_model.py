"""The whole model, flattened for rules that check it (PP-279).

`lint.elements` covers what the original rules needed: people, systems,
containers and components, without properties. Schema rules (PP-280,
PP-281) match on anything a modeller can tag or give properties to —
deployment nodes, infrastructure nodes, instances, relationships — and
follow relationships in both directions, so they read this index instead.

Every subject carries two tag sets: ``tags``, the ones written in the
model, and ``all_tags``, what Structurizr matches styles against — those
plus the implicit ``Element``/``Relationship`` and kind tags, and for an
instance the tags of the element it instantiates (as upstream's
``getAllTagsForElement`` does, PP-268). A rule that says "every Firewall"
means the second.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType

from c4studio.models import Workspace
from c4studio.models.deployment import (
    ContainerInstance,
    DeploymentNode,
    SoftwareSystemInstance,
)

#: The element kinds, by the DSL keyword that declares each.
ELEMENT_KINDS: tuple[str, ...] = (
    "person",
    "softwareSystem",
    "container",
    "component",
    "element",
    "deploymentNode",
    "infrastructureNode",
    "softwareSystemInstance",
    "containerInstance",
)

#: Structurizr's implicit tag per kind. A custom ``element`` has none
#: beyond ``Element``.
IMPLICIT_KIND_TAGS: Mapping[str, str] = MappingProxyType(
    {
        "person": "Person",
        "softwareSystem": "Software System",
        "container": "Container",
        "component": "Component",
        "deploymentNode": "Deployment Node",
        "infrastructureNode": "Infrastructure Node",
        "softwareSystemInstance": "Software System Instance",
        "containerInstance": "Container Instance",
    }
)

_EMPTY: Mapping[str, str] = MappingProxyType({})


@dataclass(frozen=True)
class ModelElement:
    """One element of the model, of any kind.

    Attributes:
        id: The element's id — the DSL alias where it had one.
        name: Its name. An instance takes the name of what it instantiates.
        kind: The DSL keyword that declares it (see :data:`ELEMENT_KINDS`).
        description: Its description; an instance's is its element's.
        technology: Its technology; empty for kinds that have none.
        tags: The tags written in the model, in order.
        all_tags: ``tags`` plus the implicit ones, as styles match them.
        properties: Its ``properties``, read-only.
        parent_id: The element it is declared inside, if any.
        instance_of: For an instance, the id of the element it instantiates.
        environment: For a deployment element, its environment.
    """

    id: str
    name: str
    kind: str
    description: str = ""
    technology: str = ""
    tags: tuple[str, ...] = ()
    all_tags: frozenset[str] = frozenset()
    properties: Mapping[str, str] = field(default=_EMPTY)
    parent_id: str | None = None
    instance_of: str | None = None
    environment: str = ""


@dataclass(frozen=True)
class ModelRelationship:
    """One relationship of the model.

    Attributes:
        id: Its id; may be empty for a relationship nobody named.
        source_id: The element it starts at.
        destination_id: The element it ends at.
        description: Its description.
        technology: Its technology.
        tags: The tags written in the model, in order.
        all_tags: ``tags`` plus the implicit ``Relationship``.
        properties: Its ``properties``, read-only.
        derived: Created from another relationship rather than written —
            implied, or copied onto instances in a deployment. A rule
            about what an author wrote usually wants to skip these.
    """

    id: str
    source_id: str
    destination_id: str
    description: str = ""
    technology: str = ""
    tags: tuple[str, ...] = ()
    all_tags: frozenset[str] = frozenset()
    properties: Mapping[str, str] = field(default=_EMPTY)
    derived: bool = False


def _element_tags(kind: str, tags: list[str], *extra: str) -> frozenset[str]:
    implicit = IMPLICIT_KIND_TAGS.get(kind)
    return frozenset(["Element", *tags, *([implicit] if implicit else []), *extra])


class ModelIndex:
    """Every element and relationship of a workspace, with lookups.

    Elements are in declaration order: the model's people, systems (each
    followed by its containers and their components), custom elements,
    then each deployment node followed by what it holds, depth first.
    """

    def __init__(self, workspace: Workspace) -> None:
        self.elements: list[ModelElement] = list(_walk_elements(workspace))
        self.by_id: dict[str, ModelElement] = {}
        for element in self.elements:
            self.by_id.setdefault(element.id, element)
        self.relationships: list[ModelRelationship] = [
            ModelRelationship(
                id=relationship.id,
                source_id=relationship.source_id,
                destination_id=relationship.destination_id,
                description=relationship.description,
                technology=relationship.technology,
                tags=tuple(relationship.tags),
                all_tags=frozenset(["Relationship", *relationship.tags]),
                properties=MappingProxyType(dict(relationship.properties)),
                derived=bool(relationship.linked_relationship_id),
            )
            for relationship in workspace.relationships
        ]
        self._outgoing: dict[str, list[ModelRelationship]] = {}
        self._incoming: dict[str, list[ModelRelationship]] = {}
        for relationship in self.relationships:
            self._outgoing.setdefault(relationship.source_id, []).append(relationship)
            self._incoming.setdefault(relationship.destination_id, []).append(
                relationship
            )

    def outgoing(self, element_id: str) -> list[ModelRelationship]:
        """Relationships that start at ``element_id``."""
        return list(self._outgoing.get(element_id, ()))

    def incoming(self, element_id: str) -> list[ModelRelationship]:
        """Relationships that end at ``element_id``."""
        return list(self._incoming.get(element_id, ()))

    def ancestors(self, element_id: str) -> Iterator[ModelElement]:
        """The elements ``element_id`` is declared inside, nearest first."""
        seen: set[str] = set()
        current = self.by_id.get(element_id)
        while current is not None and current.parent_id is not None:
            if current.parent_id in seen:
                return
            seen.add(current.parent_id)
            current = self.by_id.get(current.parent_id)
            if current is not None:
                yield current


def _walk_elements(workspace: Workspace) -> Iterator[ModelElement]:
    model = workspace.model
    for person in model.people:
        yield ModelElement(
            id=person.id,
            name=person.name,
            kind="person",
            description=person.description,
            tags=tuple(person.tags),
            all_tags=_element_tags("person", person.tags),
            properties=MappingProxyType(dict(person.properties)),
        )
    for system in model.software_systems:
        yield ModelElement(
            id=system.id,
            name=system.name,
            kind="softwareSystem",
            description=system.description,
            tags=tuple(system.tags),
            all_tags=_element_tags("softwareSystem", system.tags),
            properties=MappingProxyType(dict(system.properties)),
        )
        for container in system.containers:
            yield ModelElement(
                id=container.id,
                name=container.name,
                kind="container",
                description=container.description,
                technology=container.technology,
                tags=tuple(container.tags),
                all_tags=_element_tags("container", container.tags),
                properties=MappingProxyType(dict(container.properties)),
                parent_id=system.id,
            )
            for component in container.components:
                yield ModelElement(
                    id=component.id,
                    name=component.name,
                    kind="component",
                    description=component.description,
                    technology=component.technology,
                    tags=tuple(component.tags),
                    all_tags=_element_tags("component", component.tags),
                    properties=MappingProxyType(dict(component.properties)),
                    parent_id=container.id,
                )
    for custom in model.custom_elements:
        yield ModelElement(
            id=custom.id,
            name=custom.name,
            kind="element",
            description=custom.description,
            technology=custom.metadata,
            tags=tuple(custom.tags),
            all_tags=_element_tags("element", custom.tags),
            properties=MappingProxyType(dict(custom.properties)),
        )

    # What an instance instantiates, for its name and inherited tags.
    statics: dict[str, tuple[str, str, str, frozenset[str]]] = {}
    for system in model.software_systems:
        statics[system.id] = (
            system.name,
            system.description,
            "",
            _element_tags("softwareSystem", system.tags),
        )
        for container in system.containers:
            statics[container.id] = (
                container.name,
                container.description,
                container.technology,
                _element_tags("container", container.tags),
            )

    def instance(
        kind: str,
        item: SoftwareSystemInstance | ContainerInstance,
        target: str,
        node: DeploymentNode,
    ) -> ModelElement:
        name, description, technology, inherited = statics.get(
            target, (target, "", "", frozenset())
        )
        return ModelElement(
            id=item.id,
            name=name,
            kind=kind,
            description=description,
            technology=technology,
            tags=tuple(item.tags),
            all_tags=_element_tags(kind, item.tags) | inherited,
            properties=MappingProxyType(dict(item.properties)),
            parent_id=node.id,
            instance_of=target,
            environment=item.environment or node.environment,
        )

    def walk(node: DeploymentNode, parent_id: str | None) -> Iterator[ModelElement]:
        yield ModelElement(
            id=node.id,
            name=node.name,
            kind="deploymentNode",
            description=node.description,
            technology=node.technology,
            tags=tuple(node.tags),
            all_tags=_element_tags("deploymentNode", node.tags),
            properties=MappingProxyType(dict(node.properties)),
            parent_id=parent_id,
            environment=node.environment,
        )
        for infrastructure in node.infrastructure_nodes:
            yield ModelElement(
                id=infrastructure.id,
                name=infrastructure.name,
                kind="infrastructureNode",
                description=infrastructure.description,
                technology=infrastructure.technology,
                tags=tuple(infrastructure.tags),
                all_tags=_element_tags("infrastructureNode", infrastructure.tags),
                properties=MappingProxyType(dict(infrastructure.properties)),
                parent_id=node.id,
                environment=node.environment,
            )
        for system_instance in node.software_system_instances:
            yield instance(
                "softwareSystemInstance",
                system_instance,
                system_instance.software_system_id,
                node,
            )
        for container_instance in node.container_instances:
            yield instance(
                "containerInstance",
                container_instance,
                container_instance.container_id,
                node,
            )
        for child in node.children:
            yield from walk(child, node.id)

    for node in model.deployment_nodes:
        yield from walk(node, None)
