"""Model relationships replicated onto deployment instances.

Upstream's ``Model.replicateElementRelationships`` copies every
relationship between two model elements onto each pair of their
instances in the same deployment environment, as relationships in their
own right: no tags of their own (``setTags(null)``, and a linked
relationship has no default tags), and a ``linkedRelationshipId`` back to
the original. A deployment view draws those copies, and its
``include``/``exclude`` expressions select among them.

c4studio does not add the copies to ``Workspace.relationships`` — every
other consumer of the model would then have to learn to skip them.
Instead they are derived here, once, for the two places that need them:
the parser, which evaluates a deployment view's expressions against them,
and the graph builder, which draws them. One derivation means the two
cannot disagree about which edges exist.
"""

from __future__ import annotations

from collections.abc import Collection, Iterator
from dataclasses import dataclass

from c4studio.models.deployment import DeploymentNode
from c4studio.models.elements import Relationship
from c4studio.models.workspace import Workspace


@dataclass(frozen=True)
class InstanceRelationship:
    """One model relationship, replicated onto a pair of instances.

    Attributes:
        source_id: The source instance's id.
        destination_id: The destination instance's id.
        relationship: The model relationship it replicates.
    """

    source_id: str
    destination_id: str
    relationship: Relationship

    @property
    def pair(self) -> tuple[str, str]:
        """``(source_id, destination_id)``: how a view records an exclusion."""
        return (self.source_id, self.destination_id)

    def as_relationship(self) -> Relationship:
        """A stand-in relationship for the expression engine.

        Untagged and linked, as upstream's copies are: so
        ``relationship.tag==…`` never matches one, while ``a->b``,
        ``relationship.source==`` and ``relationship.destination==`` do.
        """
        rel = self.relationship
        return Relationship(
            source_id=self.source_id,
            destination_id=self.destination_id,
            description=rel.description,
            technology=rel.technology,
            interaction_style=rel.interaction_style,
            linked_relationship_id=rel.id or "replicated",
        )


def instance_refs(workspace: Workspace, environment: str = "") -> dict[str, str]:
    """Map each instance id in ``environment`` to its model element's id.

    Args:
        workspace: The workspace.
        environment: The deployment environment; empty means every one.
    """
    refs: dict[str, str] = {}

    def walk(node: DeploymentNode) -> None:
        if environment and node.environment and node.environment != environment:
            return
        for ssi in node.software_system_instances:
            refs[ssi.id] = ssi.software_system_id
        for ci in node.container_instances:
            refs[ci.id] = ci.container_id
        for child in node.children:
            walk(child)

    for node in workspace.deployment_nodes:
        walk(node)
    return refs


def replicated_relationships(
    workspace: Workspace,
    environment: str = "",
    instance_ids: Collection[str] | None = None,
) -> Iterator[InstanceRelationship]:
    """Yield every model relationship replicated onto instance pairs.

    An endpoint below an instance's element (a component of a deployed
    container) counts as that element, the nearest one that has an
    instance — the same lifting a static view applies.

    Args:
        workspace: The workspace.
        environment: The deployment environment; empty means every one.
        instance_ids: When given, only these instances take part.
    """
    refs = instance_refs(workspace, environment)
    if instance_ids is not None:
        wanted = set(instance_ids)
        refs = {k: v for k, v in refs.items() if k in wanted}
    by_element: dict[str, list[str]] = {}
    for inst_id, element_id in refs.items():
        by_element.setdefault(element_id, []).append(inst_id)

    parents: dict[str, str] = {}
    for system in workspace.software_systems:
        for container in system.containers:
            parents[container.id] = system.id
            for component in container.components:
                parents[component.id] = container.id

    def lift(eid: str) -> str | None:
        while True:
            if eid in by_element:
                return eid
            if eid not in parents:
                return None
            eid = parents[eid]

    for rel in workspace.relationships:
        if rel.source_id in refs or rel.destination_id in refs:
            continue  # declared between deployment elements, not replicated
        src = lift(rel.source_id)
        dst = lift(rel.destination_id)
        if src is None or dst is None or src == dst:
            continue
        for src_inst in by_element[src]:
            for dst_inst in by_element[dst]:
                yield InstanceRelationship(src_inst, dst_inst, rel)
