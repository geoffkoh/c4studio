"""Read a CALM architecture and check its structure (PP-287).

The checks are the ones a diagram needs to be right, not a full JSON
Schema validation: that is what ``calm validate`` is for. Each problem
names its place the way a person reads it
(``relationships[3].relationship-type.connects.source.node: unknown node
'db'``) and carries the line it is on.

The reader fails soft, as the DSL parser does. A node or relationship that
cannot be drawn (no id, no type, a reference that does not resolve) is
reported and left out; everything else is kept, including a node that lacks
only its description. A flow step on a relationship that was left out is
not reported again: the relationship's own error says why.
Only text that is not JSON, or JSON that is not an object, yields no
document at all.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, cast

from c4studio.diagnostics import Diagnostic, Severity
from c4studio.languages.calm.document import (
    DEFAULT_VERSION,
    KNOWN_VERSIONS,
    RELATIONSHIP_KINDS,
    CalmDocument,
    CalmEndpoint,
    CalmFlow,
    CalmNode,
    CalmRelationship,
    CalmTransition,
    RelationshipKind,
    schema_version,
)
from c4studio.languages.calm.locator import Locator, dotted

DIRECTIONS = ("source-to-destination", "destination-to-source")

Place = Sequence[str | int]


@dataclass
class CalmReadResult:
    """What :func:`read_calm` found.

    Attributes:
        document: The architecture, or ``None`` when the text is not a JSON
            object.
        diagnostics: Every problem found, in document order.
        locator: Positions in the text, for later checks that want to
            point at a place in it.
    """

    document: CalmDocument | None
    diagnostics: list[Diagnostic] = field(default_factory=list)
    locator: Locator | None = None

    @property
    def ok(self) -> bool:
        """No errors: warnings do not count."""
        return not any(d.severity is Severity.ERROR for d in self.diagnostics)


def read_calm_file(path: Path) -> CalmReadResult:
    """Read the CALM architecture in ``path``.

    Raises:
        OSError: The file cannot be read.
        UnicodeDecodeError: It is not UTF-8.
    """
    return read_calm(path.read_text(encoding="utf-8"), path=path)


def read_calm(text: str, *, path: Path | None = None) -> CalmReadResult:
    """Read a CALM architecture from ``text``.

    Args:
        text: The document.
        path: The file it came from, named in every diagnostic.
    """
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        return CalmReadResult(
            None,
            [
                Diagnostic(
                    message=f"not valid JSON: {exc.msg}",
                    path=path,
                    line=exc.lineno,
                    column=exc.colno,
                    code="invalid-json",
                )
            ],
        )
    reader = _Reader(data, Locator(text, data), path)
    return CalmReadResult(reader.read(), reader.diagnostics, reader.locator)


class _Reader:
    def __init__(self, data: Any, locator: Locator, path: Path | None) -> None:
        self.data = data
        self.locator = locator
        self.path = path
        self.diagnostics: list[Diagnostic] = []

    # ------------------------------------------------------------------
    # Reporting
    # ------------------------------------------------------------------

    def report(
        self,
        place: Place,
        message: str,
        code: str,
        severity: Severity = Severity.ERROR,
        element_id: str | None = None,
    ) -> None:
        found = self.locator.nearest(place)
        line, column = found if found is not None else (None, None)
        self.diagnostics.append(
            Diagnostic(
                message=f"{dotted(place)}: {message}",
                severity=severity,
                path=self.path,
                line=line,
                column=column,
                code=f"calm:{code}",
                element_id=element_id,
            )
        )

    def string(self, obj: dict[str, Any], key: str, place: Place) -> str | None:
        """A required string field, reported when missing or not a string."""
        if key not in obj:
            self.report(place, f"missing required `{key}`", "missing-field")
            return None
        value = obj[key]
        if not isinstance(value, str):
            self.report(
                (*place, key), f"must be a string, not {_kind(value)}", "wrong-type"
            )
            return None
        return value

    def optional(self, obj: dict[str, Any], key: str, place: Place, kind: type) -> Any:
        """An optional field of ``kind``; ``None`` when absent or wrong."""
        value = obj.get(key)
        if value is None:
            return None
        if not isinstance(value, kind):
            self.report(
                (*place, key),
                f"must be {_KIND_NAMES[kind]}, not {_kind(value)}",
                "wrong-type",
            )
            return None
        return value

    def array(self, key: str, *, report: bool = True) -> list[Any]:
        value = self.data.get(key)
        if value is None:
            return []
        if not isinstance(value, list):
            if report:
                self.report(
                    (key,), f"must be an array, not {_kind(value)}", "wrong-type"
                )
            return []
        return value

    # ------------------------------------------------------------------
    # The document
    # ------------------------------------------------------------------

    def read(self) -> CalmDocument | None:
        if not isinstance(self.data, dict):
            self.report(
                (), f"must be a JSON object, not {_kind(self.data)}", "not-an-object"
            )
            return None
        schema = self.data.get("$schema")
        schema = schema if isinstance(schema, str) else None
        version = schema_version(schema)
        if version is not None and version not in KNOWN_VERSIONS:
            self.report(
                ("$schema",),
                f"CALM release {version} is newer than this reader knows "
                f"({', '.join(KNOWN_VERSIONS)}); reading it as {DEFAULT_VERSION}",
                "unknown-version",
                Severity.WARNING,
            )
        doc = CalmDocument(
            schema=schema,
            version=version if version in KNOWN_VERSIONS else DEFAULT_VERSION,
            controls=self.optional(self.data, "controls", (), dict) or {},
            metadata=self.data.get("metadata"),
            adrs=[
                a
                for a in self.optional(self.data, "adrs", (), list) or []
                if isinstance(a, str)
            ],
            raw=self.data,
        )
        doc.nodes = self.nodes()
        known = {n.unique_id: n for n in doc.nodes}
        doc.relationships = self.relationships(known)
        declared = {
            item.get("unique-id")
            for item in self.array("relationships", report=False)
            if isinstance(item, dict)
        }
        doc.flows = self.flows({r.unique_id for r in doc.relationships}, declared)
        return doc

    def nodes(self) -> list[CalmNode]:
        nodes: list[CalmNode] = []
        seen: dict[str, int] = {}
        for index, item in enumerate(self.array("nodes")):
            place = ("nodes", index)
            if not isinstance(item, dict):
                self.report(
                    place, f"must be an object, not {_kind(item)}", "wrong-type"
                )
                continue
            fields = [self.string(item, key, place) for key in _NODE_FIELDS]
            unique_id, node_type, name, description = fields
            if unique_id is None or node_type is None or name is None:
                continue
            if unique_id in seen:
                self.report(
                    (*place, "unique-id"),
                    f"duplicate node id '{unique_id}', first used by nodes[{seen[unique_id]}]",
                    "duplicate-id",
                )
                continue
            seen[unique_id] = index
            interfaces = self.optional(item, "interfaces", place, list) or []
            nodes.append(
                CalmNode(
                    unique_id=unique_id,
                    node_type=node_type,
                    name=name,
                    description=description or "",
                    index=index,
                    interfaces=[i for i in interfaces if isinstance(i, dict)],
                    controls=self.optional(item, "controls", place, dict) or {},
                    metadata=item.get("metadata"),
                    details=self.optional(item, "details", place, dict) or {},
                    raw=item,
                )
            )
        return nodes

    def relationships(self, known: dict[str, CalmNode]) -> list[CalmRelationship]:
        relationships: list[CalmRelationship] = []
        seen: dict[str, int] = {}
        for index, item in enumerate(self.array("relationships")):
            place = ("relationships", index)
            if not isinstance(item, dict):
                self.report(
                    place, f"must be an object, not {_kind(item)}", "wrong-type"
                )
                continue
            unique_id = self.string(item, "unique-id", place)
            if unique_id is None:
                continue
            if unique_id in seen:
                self.report(
                    (*place, "unique-id"),
                    f"duplicate relationship id '{unique_id}', first used by "
                    f"relationships[{seen[unique_id]}]",
                    "duplicate-id",
                )
                continue
            relationship = self.relationship(item, index, unique_id, known)
            if relationship is not None:
                seen[unique_id] = index
                relationships.append(relationship)
        return relationships

    def relationship(
        self,
        item: dict[str, Any],
        index: int,
        unique_id: str,
        known: dict[str, CalmNode],
    ) -> CalmRelationship | None:
        place: tuple[str | int, ...] = ("relationships", index)
        typed = item.get("relationship-type")
        if not isinstance(typed, dict):
            if "relationship-type" not in item:
                self.report(
                    place, "missing required `relationship-type`", "missing-field"
                )
            else:
                self.report(
                    (*place, "relationship-type"),
                    f"must be an object, not {_kind(typed)}",
                    "wrong-type",
                )
            return None
        kinds = [k for k in typed if k in RELATIONSHIP_KINDS]
        unknown = [k for k in typed if k not in RELATIONSHIP_KINDS]
        type_place = (*place, "relationship-type")
        if unknown:
            self.report(
                (*type_place, unknown[0]),
                f"unknown relationship type `{unknown[0]}`; expected one of "
                + ", ".join(RELATIONSHIP_KINDS),
                "unknown-relationship-type",
            )
            return None
        if len(kinds) != 1:
            self.report(
                type_place,
                "must hold exactly one of "
                + ", ".join(RELATIONSHIP_KINDS)
                + (f", not {len(kinds)}" if kinds else ""),
                "relationship-type",
            )
            return None
        kind = cast(RelationshipKind, kinds[0])
        body = typed[kind]
        body_place = (*type_place, kind)
        relationship = CalmRelationship(
            unique_id=unique_id,
            kind=kind,
            index=index,
            description=self.optional(item, "description", place, str) or "",
            protocol=self.optional(item, "protocol", place, str),
            controls=self.optional(item, "controls", place, dict) or {},
            metadata=item.get("metadata"),
            raw=item,
        )
        if kind == "options":
            if not isinstance(body, list):
                self.report(
                    body_place, f"must be an array, not {_kind(body)}", "wrong-type"
                )
                return None
            relationship.options = body
            return relationship
        if not isinstance(body, dict):
            self.report(
                body_place, f"must be an object, not {_kind(body)}", "wrong-type"
            )
            return None
        ok = True
        if kind == "connects":
            ends = []
            for end in ("source", "destination"):
                endpoint = self.endpoint(body, end, body_place, known)
                ok = ok and endpoint is not None
                ends.append(endpoint)
            relationship.source, relationship.destination = ends
        else:
            parent_key = "actor" if kind == "interacts" else "container"
            parent = self.reference(body, parent_key, body_place, known)
            children = self.references(body, body_place, known)
            ok = parent is not None and children is not None
            if kind == "interacts":
                relationship.actor = parent
            else:
                relationship.container = parent
                if ok and parent in (children or ()):
                    self.report(
                        (*body_place, "nodes"),
                        f"'{parent}' cannot be {kind} itself",
                        "self-reference",
                    )
                    ok = False
            relationship.nodes = children or ()
        return relationship if ok else None

    def reference(
        self,
        body: dict[str, Any],
        key: str,
        place: Place,
        known: dict[str, CalmNode],
    ) -> str | None:
        node = self.string(body, key, place)
        if node is not None and node not in known:
            self.report((*place, key), f"unknown node '{node}'", "unknown-node")
            return None
        return node

    def references(
        self, body: dict[str, Any], place: Place, known: dict[str, CalmNode]
    ) -> tuple[str, ...] | None:
        nodes = body.get("nodes")
        if not isinstance(nodes, list) or not nodes:
            if "nodes" not in body:
                self.report(place, "missing required `nodes`", "missing-field")
            else:
                self.report(
                    (*place, "nodes"),
                    "must be a non-empty array of node ids",
                    "wrong-type",
                )
            return None
        ok = True
        for i, node in enumerate(nodes):
            if not isinstance(node, str):
                self.report(
                    (*place, "nodes", i),
                    f"must be a string, not {_kind(node)}",
                    "wrong-type",
                )
                ok = False
            elif node not in known:
                self.report(
                    (*place, "nodes", i), f"unknown node '{node}'", "unknown-node"
                )
                ok = False
        return tuple(nodes) if ok else None

    def endpoint(
        self,
        body: dict[str, Any],
        end: str,
        place: Place,
        known: dict[str, CalmNode],
    ) -> CalmEndpoint | None:
        value = body.get(end)
        if not isinstance(value, dict):
            if end not in body:
                self.report(place, f"missing required `{end}`", "missing-field")
            else:
                self.report(
                    (*place, end),
                    f"must be an object, not {_kind(value)}",
                    "wrong-type",
                )
            return None
        end_place = (*place, end)
        node = self.reference(value, "node", end_place, known)
        if node is None:
            return None
        interfaces = self.optional(value, "interfaces", end_place, list) or []
        declared = known[node].interface_ids
        names: list[str] = []
        for i, interface in enumerate(interfaces):
            if not isinstance(interface, str):
                self.report(
                    (*end_place, "interfaces", i),
                    f"must be a string, not {_kind(interface)}",
                    "wrong-type",
                )
                continue
            if interface not in declared:
                self.report(
                    (*end_place, "interfaces", i),
                    f"node '{node}' has no interface '{interface}'",
                    "unknown-interface",
                    Severity.WARNING,
                )
            names.append(interface)
        return CalmEndpoint(node, tuple(names))

    def flows(self, relationships: set[str], declared: set[Any]) -> list[CalmFlow]:
        flows: list[CalmFlow] = []
        seen: dict[str, int] = {}
        for index, item in enumerate(self.array("flows")):
            place = ("flows", index)
            if not isinstance(item, dict):
                self.report(
                    place, f"must be an object, not {_kind(item)}", "wrong-type"
                )
                continue
            unique_id = self.string(item, "unique-id", place)
            name = self.string(item, "name", place)
            description = self.string(item, "description", place)
            if unique_id is None or name is None:
                continue
            if unique_id in seen:
                self.report(
                    (*place, "unique-id"),
                    f"duplicate flow id '{unique_id}', first used by flows[{seen[unique_id]}]",
                    "duplicate-id",
                )
                continue
            seen[unique_id] = index
            flows.append(
                CalmFlow(
                    unique_id=unique_id,
                    name=name,
                    description=description or "",
                    index=index,
                    transitions=self.transitions(item, place, relationships, declared),
                    controls=self.optional(item, "controls", place, dict) or {},
                    metadata=item.get("metadata"),
                    raw=item,
                )
            )
        return flows

    def transitions(
        self,
        flow: dict[str, Any],
        place: Place,
        relationships: set[str],
        declared: set[Any],
    ) -> list[CalmTransition]:
        items = self.optional(flow, "transitions", place, list)
        if items is None:
            if "transitions" not in flow:
                self.report(place, "missing required `transitions`", "missing-field")
            return []
        transitions: list[CalmTransition] = []
        for index, item in enumerate(items):
            step = (*place, "transitions", index)
            if not isinstance(item, dict):
                self.report(step, f"must be an object, not {_kind(item)}", "wrong-type")
                continue
            relationship = self.string(item, "relationship-unique-id", step)
            sequence = item.get("sequence-number")
            if not isinstance(sequence, int) or isinstance(sequence, bool):
                if "sequence-number" not in item:
                    self.report(
                        step, "missing required `sequence-number`", "missing-field"
                    )
                else:
                    self.report(
                        (*step, "sequence-number"),
                        f"must be an integer, not {_kind(sequence)}",
                        "wrong-type",
                    )
                continue
            direction = self.optional(item, "direction", step, str) or DIRECTIONS[0]
            if direction not in DIRECTIONS:
                self.report(
                    (*step, "direction"),
                    f"unknown direction '{direction}'; expected {' or '.join(DIRECTIONS)}",
                    "wrong-value",
                )
                continue
            if relationship is None:
                continue
            if relationship not in relationships:
                if relationship in declared:
                    continue  # left out, and reported where it is declared
                self.report(
                    (*step, "relationship-unique-id"),
                    f"unknown relationship '{relationship}'",
                    "unknown-relationship",
                )
                continue
            transitions.append(
                CalmTransition(
                    relationship_id=relationship,
                    sequence_number=sequence,
                    description=self.optional(item, "description", step, str) or "",
                    direction=direction,
                )
            )
        return transitions


_NODE_FIELDS = ("unique-id", "node-type", "name", "description")

_KIND_NAMES: dict[type, str] = {
    dict: "an object",
    list: "an array",
    str: "a string",
    int: "an integer",
}


def _kind(value: Any) -> str:
    """How a JSON value is described in a message."""
    if value is None:
        return "null"
    if isinstance(value, bool):
        return "a boolean"
    if isinstance(value, dict):
        return "an object"
    if isinstance(value, list):
        return "an array"
    if isinstance(value, str):
        return "a string"
    return "a number"
