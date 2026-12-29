"""CALM reading and structural checks (PP-287)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from c4studio.diagnostics import Severity
from c4studio.languages.calm import read_calm, read_calm_file
from c4studio.languages.calm.language import CALM
from c4studio.sources import detect_language

SAMPLES = Path(__file__).parents[3] / "samples" / "calm"
RECORDED = Path(__file__).parents[2] / "fixtures" / "calm" / "recorded" / "validate"


def _architectures() -> list[Path]:
    return sorted(
        p for p in SAMPLES.parent.rglob("*.json") if detect_language(p) is CALM
    )


def _node(uid: str, node_type: str = "service", **extra: Any) -> dict[str, Any]:
    return {
        "unique-id": uid,
        "node-type": node_type,
        "name": uid.title(),
        "description": f"The {uid}",
        **extra,
    }


def _connects(uid: str, source: str, destination: str, **extra: Any) -> dict[str, Any]:
    return {
        "unique-id": uid,
        "relationship-type": {
            "connects": {
                "source": {"node": source},
                "destination": {"node": destination},
            }
        },
        **extra,
    }


def _read(doc: dict[str, Any]) -> tuple[Any, list[str]]:
    result = read_calm(json.dumps(doc, indent=2))
    return result.document, [f"{d.code} {d.message}" for d in result.diagnostics]


# ---------------------------------------------------------------------------
# The FINOS samples
# ---------------------------------------------------------------------------


def test_there_are_samples() -> None:
    """Guard: an empty glob would make the sample tests pass vacuously."""
    assert len(_architectures()) >= 10


@pytest.mark.parametrize("path", _architectures(), ids=lambda p: p.name)
def test_samples_read_without_problems(path: Path) -> None:
    """``calm validate`` accepts every sample, so the reader must too."""
    result = read_calm_file(path)
    assert result.diagnostics == []
    doc = result.document
    assert doc is not None
    raw = json.loads(path.read_text())
    assert len(doc.nodes) == len(raw.get("nodes", []))
    assert len(doc.relationships) == len(raw.get("relationships", []))
    assert len(doc.flows) == len(raw.get("flows", []) or [])


def test_recorded_validate_outputs_cover_the_samples() -> None:
    stems = {p.stem for p in RECORDED.glob("*.json")}
    for path in _architectures():
        stem = path.name.removesuffix(".json").removesuffix(".architecture")
        assert stem.removesuffix(".arch") in stems, path.name


def test_a_sample_reads_as_typed_data() -> None:
    doc = read_calm_file(
        SAMPLES / "finos" / "calm-architecture" / "calm-3.json"
    ).document
    assert doc is not None
    assert doc.version == "1.2"
    interacts = doc.relationship("user-interacts-with-ui")
    assert interacts is not None
    assert interacts.kind == "interacts"
    assert interacts.actor == "calm-user"
    assert interacts.nodes == ("calm-hub-ui",)
    flow = doc.flows[0]
    assert [t.sequence_number for t in flow.transitions] == [1, 2, 3]
    assert doc.node("calm-user") is not None


# ---------------------------------------------------------------------------
# Version
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("schema", "version", "warned"),
    [
        ("https://calm.finos.org/release/1.0/meta/calm.json", "1.0", False),
        ("https://calm.finos.org/release/1.4/meta/calm.json", "1.4", False),
        ("https://calm.finos.org/release/9.9/meta/calm.json", "1.4", True),
        ("https://example.com/my.pattern.json", "1.4", False),
        (None, "1.4", False),
    ],
)
def test_version(schema: str | None, version: str, warned: bool) -> None:
    doc, problems = _read({"$schema": schema} if schema else {})
    assert doc.version == version
    assert [p.startswith("calm:unknown-version") for p in problems] == (
        [True] if warned else []
    )


# ---------------------------------------------------------------------------
# Structural checks
# ---------------------------------------------------------------------------


def test_invalid_json_has_a_position() -> None:
    result = read_calm('{\n  "nodes": [,]\n}')
    assert result.document is None
    [diagnostic] = result.diagnostics
    assert (diagnostic.code, diagnostic.line, diagnostic.column) == (
        "invalid-json",
        2,
        13,
    )


def test_a_document_must_be_an_object() -> None:
    result = read_calm("[]")
    assert result.document is None
    assert result.diagnostics[0].code == "calm:not-an-object"


def test_problems_name_their_place_and_line() -> None:
    doc = {
        "nodes": [_node("api"), _node("db", "database")],
        "relationships": [_connects("r1", "api", "dbx")],
    }
    result = read_calm(json.dumps(doc, indent=2))
    [diagnostic] = result.diagnostics
    assert diagnostic.message == (
        "relationships[0].relationship-type.connects.destination.node: "
        "unknown node 'dbx'"
    )
    assert diagnostic.code == "calm:unknown-node"
    assert diagnostic.severity is Severity.ERROR
    text = json.dumps(doc, indent=2).splitlines()
    assert text[(diagnostic.line or 0) - 1].strip() == '"node": "dbx"'
    assert result.document is not None
    assert result.document.relationships == []


@pytest.mark.parametrize(
    ("doc", "expected"),
    [
        ({"nodes": {}}, "calm:wrong-type nodes: must be an array, not an object"),
        ({"nodes": [1]}, "calm:wrong-type nodes[0]: must be an object, not a number"),
        (
            {"nodes": [{"unique-id": "a", "node-type": "x", "name": "A"}]},
            "calm:missing-field nodes[0]: missing required `description`",
        ),
        (
            {"nodes": [_node("a", name=3)]},
            "calm:wrong-type nodes[0].name: must be a string, not a number",
        ),
        (
            {"nodes": [_node("a"), _node("a")]},
            (
                "calm:duplicate-id nodes[1].unique-id: duplicate node id 'a', first "
                "used by nodes[0]"
            ),
        ),
        (
            {"nodes": [_node("a")], "relationships": [{"unique-id": "r"}]},
            "calm:missing-field relationships[0]: missing required `relationship-type`",
        ),
        (
            {
                "nodes": [_node("a")],
                "relationships": [
                    {"unique-id": "r", "relationship-type": {"uses": {}}}
                ],
            },
            (
                "calm:unknown-relationship-type relationships[0].relationship-type.uses: "
                "unknown relationship type `uses`; expected one of interacts, connects, "
                "deployed-in, composed-of, options"
            ),
        ),
        (
            {
                "nodes": [_node("a")],
                "relationships": [{"unique-id": "r", "relationship-type": {}}],
            },
            (
                "calm:relationship-type relationships[0].relationship-type: must hold "
                "exactly one of interacts, connects, deployed-in, composed-of, options"
            ),
        ),
        (
            {
                "nodes": [_node("a")],
                "relationships": [
                    {
                        "unique-id": "r",
                        "relationship-type": {
                            "composed-of": {"container": "a", "nodes": ["a"]}
                        },
                    }
                ],
            },
            (
                "calm:self-reference relationships[0].relationship-type.composed-of.nodes: "
                "'a' cannot be composed-of itself"
            ),
        ),
        (
            {
                "nodes": [_node("a")],
                "relationships": [
                    {
                        "unique-id": "r",
                        "relationship-type": {"interacts": {"actor": "a", "nodes": []}},
                    }
                ],
            },
            (
                "calm:wrong-type relationships[0].relationship-type.interacts.nodes: must "
                "be a non-empty array of node ids"
            ),
        ),
        (
            {
                "nodes": [_node("a"), _node("b")],
                "relationships": [_connects("r", "a", "b"), _connects("r", "b", "a")],
            },
            (
                "calm:duplicate-id relationships[1].unique-id: duplicate relationship id "
                "'r', first used by relationships[0]"
            ),
        ),
    ],
)
def test_structural_checks(doc: dict[str, Any], expected: str) -> None:
    _, problems = _read(doc)
    assert problems == [expected]


def test_a_node_missing_only_its_description_is_kept() -> None:
    node = _node("a")
    del node["description"]
    doc, problems = _read({"nodes": [node]})
    assert [n.unique_id for n in doc.nodes] == ["a"]
    assert len(problems) == 1


def test_unknown_interface_is_a_warning() -> None:
    api = _node("api", interfaces=[{"unique-id": "http", "url": "x"}])
    rel = _connects("r", "api", "api")
    rel["relationship-type"]["connects"]["source"]["interfaces"] = ["http", "grpc"]
    result = read_calm(json.dumps({"nodes": [api], "relationships": [rel]}))
    [diagnostic] = result.diagnostics
    assert diagnostic.severity is Severity.WARNING
    assert diagnostic.code == "calm:unknown-interface"
    assert result.document is not None
    assert result.document.relationships[0].source is not None
    assert result.document.relationships[0].source.interfaces == ("http", "grpc")


def _flow(*transitions: dict[str, Any]) -> dict[str, Any]:
    return {
        "unique-id": "f",
        "name": "F",
        "description": "A flow",
        "transitions": list(transitions),
    }


def test_flow_checks() -> None:
    doc = {
        "nodes": [_node("a"), _node("b")],
        "relationships": [_connects("r", "a", "b"), _connects("bad", "a", "zz")],
        "flows": [
            _flow(
                {"relationship-unique-id": "r", "sequence-number": 1},
                {"relationship-unique-id": "nope", "sequence-number": 2},
                {"relationship-unique-id": "bad", "sequence-number": 3},
                {"relationship-unique-id": "r", "sequence-number": "4"},
                {
                    "relationship-unique-id": "r",
                    "sequence-number": 5,
                    "direction": "destination-to-source",
                },
                {
                    "relationship-unique-id": "r",
                    "sequence-number": 6,
                    "direction": "up",
                },
            )
        ],
    }
    document, problems = _read(doc)
    assert problems == [
        (
            "calm:unknown-node relationships[1].relationship-type.connects.destination"
            ".node: unknown node 'zz'"
        ),
        (
            "calm:unknown-relationship flows[0].transitions[1].relationship-unique-id: "
            "unknown relationship 'nope'"
        ),
        # transitions[2] names a relationship left out for its own error:
        # reported once, where it is declared.
        (
            "calm:wrong-type flows[0].transitions[3].sequence-number: must be an "
            "integer, not a string"
        ),
        (
            "calm:wrong-value flows[0].transitions[5].direction: unknown direction "
            "'up'; expected source-to-destination or destination-to-source"
        ),
    ]
    steps = document.flows[0].transitions
    assert [(t.sequence_number, t.direction) for t in steps] == [
        (1, "source-to-destination"),
        (5, "destination-to-source"),
    ]


def test_unknown_fields_are_kept() -> None:
    doc, problems = _read({"nodes": [_node("a", **{"x-team": "payments"})], "extra": 1})
    assert problems == []
    assert doc.nodes[0].raw["x-team"] == "payments"
    assert doc.raw["extra"] == 1


def test_options_are_read_but_not_resolved() -> None:
    rel = {"unique-id": "o", "relationship-type": {"options": [{"description": "x"}]}}
    doc, problems = _read({"relationships": [rel]})
    assert problems == []
    assert doc.relationships[0].kind == "options"
