"""How CALM node types map to C4 (PP-288).

This is FINOS's default C4 mapping
(``https://calm.finos.org/standards/c4/1.1/calm-default.c4-mapping.json``),
the one ``calm docify`` and CALM Hub use when nothing else is set, so a
CALM document draws the same in c4studio as in FINOS's own tools. Mapping
files of one's own, with ``extends``, arrive later (see
``docs/calm-plan.md``).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

C4Kind = Literal[
    "person",
    "software-system",
    "container",
    "component",
    "deployment-node",
    "enterprise-boundary",
    "hidden",
]

DEFAULT_MAPPING_URL = (
    "https://calm.finos.org/standards/c4/1.1/calm-default.c4-mapping.json"
)


@dataclass(frozen=True)
class MappingEntry:
    """What one node type becomes.

    Attributes:
        kind: The C4 kind.
        external: Whether elements of this type are drawn as external.
    """

    kind: C4Kind
    external: bool = False


@dataclass(frozen=True)
class C4Mapping:
    """A C4 mapping.

    Attributes:
        unique_id: The mapping's ``unique-id``.
        node_types: Node type to entry. A type with no entry is drawn as a
            software system, or one level below its parent.
        nesting: ``demote`` shows a node one level below a parent of the
            same or a lower level; ``strict`` reports it instead.
    """

    unique_id: str
    node_types: dict[str, MappingEntry] = field(default_factory=dict)
    nesting: Literal["demote", "strict"] = "demote"


def default_mapping() -> C4Mapping:
    """FINOS's default C4 mapping."""
    return C4Mapping(
        unique_id="calm-default-c4-mapping",
        node_types={
            "actor": MappingEntry("person"),
            "system": MappingEntry("software-system"),
            "service": MappingEntry("container"),
            "database": MappingEntry("container"),
            "webclient": MappingEntry("container"),
            "data-asset": MappingEntry("container"),
            "ldap": MappingEntry("container"),
            "ecosystem": MappingEntry("enterprise-boundary"),
            "network": MappingEntry("deployment-node"),
        },
    )
