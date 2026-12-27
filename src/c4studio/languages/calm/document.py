"""A FINOS CALM architecture document, as typed data (PP-287).

These classes hold what the reader accepted, nothing more: a node or
relationship that fails its structural checks is reported and left out,
so code that consumes a :class:`CalmDocument` can rely on every reference
in it resolving. Fields CALM allows but c4studio does not interpret are
kept in ``raw``, so nothing in the source is lost on the way through.

Covers CALM releases 1.0 to 1.4. The differences that matter here are
small: 1.4 dropped the relationship ``protocol`` enum and added flow
documents that stand alone, neither of which changes the shapes below.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any, Literal

KNOWN_VERSIONS = ("1.0", "1.1", "1.2", "1.3", "1.4")
"""CALM releases this reader was written against."""

DEFAULT_VERSION = "1.4"
"""The release assumed when ``$schema`` does not name one, such as when an
architecture names the pattern it was generated from instead."""

RelationshipKind = Literal[
    "interacts", "connects", "deployed-in", "composed-of", "options"
]
RELATIONSHIP_KINDS: tuple[RelationshipKind, ...] = (
    "interacts",
    "connects",
    "deployed-in",
    "composed-of",
    "options",
)

_RELEASE_RE = re.compile(r"calm\.finos\.org/(?:release|draft)/([^/]+)/meta/")


def schema_version(schema: str | None) -> str | None:
    """The CALM release a ``$schema`` URL names, or ``None`` if it names none.

    Args:
        schema: The document's ``$schema``, such as
            ``https://calm.finos.org/release/1.2/meta/calm.json``.
    """
    if not schema:
        return None
    match = _RELEASE_RE.search(schema)
    return match.group(1) if match else None


@dataclass(frozen=True)
class CalmEndpoint:
    """One end of a ``connects`` relationship.

    Attributes:
        node: The ``unique-id`` of the node.
        interfaces: Interface ids on that node the connection uses.
    """

    node: str
    interfaces: tuple[str, ...] = ()


@dataclass
class CalmNode:
    """A CALM node.

    Attributes:
        unique_id: The node's ``unique-id``.
        node_type: Its ``node-type``: one of CALM's named types (actor,
            ecosystem, system, service, database, network, ldap,
            webclient, data-asset) or any other string.
        name: Display name.
        description: Description.
        index: Position in the document's ``nodes`` array.
        interfaces: The ``interfaces`` objects, as written.
        controls: The ``controls`` object, as written.
        metadata: ``metadata``, which CALM allows as an object or an array
            of objects.
        details: ``details`` (``detailed-architecture``,
            ``required-pattern``), as written.
        raw: The whole node object, unknown fields included.
    """

    unique_id: str
    node_type: str
    name: str
    description: str
    index: int
    interfaces: list[dict[str, Any]] = field(default_factory=list)
    controls: dict[str, Any] = field(default_factory=dict)
    metadata: Any = None
    details: dict[str, Any] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def interface_ids(self) -> set[str]:
        """The ``unique-id`` of every interface the node declares."""
        return {
            str(interface["unique-id"])
            for interface in self.interfaces
            if isinstance(interface.get("unique-id"), str)
        }


@dataclass
class CalmRelationship:
    """A CALM relationship. Which fields are set depends on ``kind``.

    Attributes:
        unique_id: The relationship's ``unique-id``.
        kind: The one key under ``relationship-type``.
        index: Position in the document's ``relationships`` array.
        description: Description, if any.
        protocol: ``protocol`` (CALM 1.3 and earlier), if any.
        source: ``connects`` only: where the connection starts.
        destination: ``connects`` only: where it ends.
        actor: ``interacts`` only: the node that interacts.
        container: ``composed-of`` and ``deployed-in``: the parent node.
        nodes: ``interacts``: the nodes the actor interacts with;
            ``composed-of`` and ``deployed-in``: the child nodes.
        options: ``options`` only: the choices, as written. These belong to
            patterns, and an architecture is not expected to have them.
        controls: The ``controls`` object, as written.
        metadata: ``metadata``, as written.
        raw: The whole relationship object, unknown fields included.
    """

    unique_id: str
    kind: RelationshipKind
    index: int
    description: str = ""
    protocol: str | None = None
    source: CalmEndpoint | None = None
    destination: CalmEndpoint | None = None
    actor: str | None = None
    container: str | None = None
    nodes: tuple[str, ...] = ()
    options: list[Any] = field(default_factory=list)
    controls: dict[str, Any] = field(default_factory=dict)
    metadata: Any = None
    raw: dict[str, Any] = field(default_factory=dict)

    @property
    def node_refs(self) -> tuple[str, ...]:
        """Every node id the relationship names, in document order."""
        refs: list[str] = []
        if self.source is not None:
            refs.append(self.source.node)
        if self.destination is not None:
            refs.append(self.destination.node)
        if self.actor is not None:
            refs.append(self.actor)
        if self.container is not None:
            refs.append(self.container)
        refs.extend(self.nodes)
        return tuple(refs)


@dataclass(frozen=True)
class CalmTransition:
    """One step of a flow.

    Attributes:
        relationship_id: The ``relationship-unique-id`` it travels along.
        sequence_number: Its order; steps that share a number run in
            parallel.
        description: What happens in the step.
        direction: ``source-to-destination`` (the default) or
            ``destination-to-source``, for a response.
    """

    relationship_id: str
    sequence_number: int
    description: str = ""
    direction: str = "source-to-destination"


@dataclass
class CalmFlow:
    """A CALM flow: a business process traced over relationships.

    Attributes:
        unique_id: The flow's ``unique-id``.
        name: Display name.
        description: Description.
        index: Position in the document's ``flows`` array.
        transitions: The steps, in document order.
        controls: The ``controls`` object, as written.
        metadata: ``metadata``, as written.
        raw: The whole flow object, unknown fields included.
    """

    unique_id: str
    name: str
    description: str
    index: int
    transitions: list[CalmTransition] = field(default_factory=list)
    controls: dict[str, Any] = field(default_factory=dict)
    metadata: Any = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass
class CalmDocument:
    """A CALM architecture.

    Attributes:
        schema: The document's ``$schema``, if any.
        version: The CALM release it was read as.
        nodes: Nodes that passed the structural checks.
        relationships: Relationships that passed them, every reference
            resolved.
        flows: Flows that passed them, every transition resolved.
        controls: Document-level ``controls``, as written.
        metadata: Document-level ``metadata``, as written.
        adrs: Links to architecture decision records.
        raw: The whole document, as parsed.
    """

    schema: str | None
    version: str
    nodes: list[CalmNode] = field(default_factory=list)
    relationships: list[CalmRelationship] = field(default_factory=list)
    flows: list[CalmFlow] = field(default_factory=list)
    controls: dict[str, Any] = field(default_factory=dict)
    metadata: Any = None
    adrs: list[str] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)

    def node(self, unique_id: str) -> CalmNode | None:
        """The node with ``unique_id``, or ``None``."""
        return next((n for n in self.nodes if n.unique_id == unique_id), None)

    def relationship(self, unique_id: str) -> CalmRelationship | None:
        """The relationship with ``unique_id``, or ``None``."""
        return next((r for r in self.relationships if r.unique_id == unique_id), None)
