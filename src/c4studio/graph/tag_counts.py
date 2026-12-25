"""How many elements and relationships carry each tag (PP-231).

The details card says how much of the model a style rule would paint.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterator

from c4studio.models.deployment import DeploymentNode
from c4studio.models.workspace import Workspace


def _deployment_tags(node: DeploymentNode) -> Iterator[set[str]]:
    yield {"Element", "Deployment Node", *node.tags}
    for infra in node.infrastructure_nodes:
        yield {"Element", "Infrastructure Node", *infra.tags}
    for system in node.software_system_instances:
        yield {"Element", "Software System Instance", *system.tags}
    for container in node.container_instances:
        yield {"Element", "Container Instance", *container.tags}
    for child in node.children:
        yield from _deployment_tags(child)


def element_tag_counts(workspace: Workspace) -> Counter[str]:
    """How many model elements carry each tag, the implicit ones included.

    ``Element`` and the kind's own tag (``Container``…) are implicit, as
    style resolution treats them, so a count says how many boxes a rule
    for that tag would paint across the whole model.
    """
    counts: Counter[str] = Counter()
    model = workspace.model
    for person in model.people:
        counts.update({"Element", "Person", *person.tags})
    for custom in model.custom_elements:
        counts.update({"Element", *custom.tags})
    for system in model.software_systems:
        counts.update({"Element", "Software System", *system.tags})
        for container in system.containers:
            counts.update({"Element", "Container", *container.tags})
            for component in container.components:
                counts.update({"Element", "Component", *component.tags})
    for node in model.deployment_nodes:
        for tags in _deployment_tags(node):
            counts.update(tags)
    return counts


def relationship_tag_counts(workspace: Workspace) -> Counter[str]:
    """How many relationships carry each tag, ``Relationship`` included."""
    counts: Counter[str] = Counter()
    for rel in workspace.model.relationships:
        counts.update({"Relationship", *rel.tags})
    return counts
