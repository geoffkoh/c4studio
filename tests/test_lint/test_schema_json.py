"""The JSON Schema for model schema files, held to the parser (PP-283).

An editor completes and checks a schema file from ``model-schema.json``;
``c4 lint`` checks it with :func:`parse_schema`. Two descriptions of one
format drift unless something compares them, so every object the parser
reads is probed here for the keys it accepts — by handing it an unknown
key and reading the list its error gives back — and compared with the
JSON Schema's. The schema examples in the docs are parsed too.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from c4studio.diagnostics import Severity
from c4studio.lint.model import ELEMENT_KINDS
from c4studio.lint.schema import (
    FORMATS,
    JSON_SCHEMA_FILE,
    JSON_SCHEMA_URL,
    SchemaError,
    load_schema,
    parse_schema,
)

ROOT = Path(__file__).resolve().parents[2]
DEFS: dict[str, Any] = json.loads(JSON_SCHEMA_FILE.read_text(encoding="utf-8"))[
    "definitions"
]


def _rule(match: Any, require: Any) -> dict[str, Any]:
    return {"rules": [{"id": "r", "match": match, "require": require}]}


#: Where the parser reads each object, as a schema with an unknown key
#: ("zz") in that object, beside the JSON Schema's description of it.
PROBES: dict[str, tuple[dict[str, Any], list[str | int]]] = {
    "top level": ({"zz": 1}, []),
    "rule": ({"rules": [{"zz": 1}]}, ["definitions", "rule"]),
    "element match": (
        _rule({"zz": 1}, {"tags": "T"}),
        ["definitions", "elementMatch"],
    ),
    "relationship match": (
        _rule({"relationship": {"zz": 1}}, {"tags": "T"}),
        ["definitions", "relationshipMatch"],
    ),
    "value test": (
        _rule({}, {"properties": {"p": {"zz": 1}}}),
        ["definitions", "valueTest", "anyOf", 2],
    ),
    "element require": (_rule({}, {"zz": 1}), ["definitions", "elementRequire"]),
    "relationship require": (
        _rule({"relationship": {}}, {"zz": 1}),
        ["definitions", "relationshipRequire"],
    ),
    "incoming": (_rule({}, {"incoming": {"zz": 1}}), ["definitions", "incoming"]),
    "outgoing": (_rule({}, {"outgoing": {"zz": 1}}), ["definitions", "outgoing"]),
    "namespace": (
        {"namespaces": {"fw": {"keys": [], "zz": 1}}},
        ["definitions", "namespace", "anyOf", 1],
    ),
}


def _json_schema() -> dict[str, Any]:
    data: dict[str, Any] = json.loads(JSON_SCHEMA_FILE.read_text(encoding="utf-8"))
    return data


def _at(path: list[str | int]) -> dict[str, Any]:
    node: Any = _json_schema()
    for step in path:
        node = node[step]
    assert isinstance(node, dict)
    return node


def _parser_keys(schema: dict[str, Any]) -> set[str]:
    with pytest.raises(SchemaError) as caught:
        parse_schema(schema)
    found = re.search(r"unknown key 'zz' \(expected one of: (.*)\)$", str(caught.value))
    assert found, f"the probe did not reach the object: {caught.value}"
    return set(found.group(1).split(", "))


@pytest.mark.parametrize("name", PROBES)
def test_each_object_takes_the_keys_the_parser_takes(name: str) -> None:
    probe, path = PROBES[name]
    described = _at(path)
    assert described.get("additionalProperties") is False, (
        f"{name}: an unknown key must be flagged in the editor too"
    )
    assert set(described["properties"]) == _parser_keys(probe)


def test_the_enumerations_match_the_parser() -> None:
    assert tuple(DEFS["kind"]["enum"]) == ELEMENT_KINDS
    fmt = DEFS["valueTest"]["anyOf"][2]["properties"]["format"]
    assert tuple(fmt["enum"]) == FORMATS
    assert set(DEFS["severity"]["enum"]) == {s.value for s in Severity}


def test_the_rule_id_pattern_matches_the_parser() -> None:
    pattern = DEFS["rule"]["properties"]["id"]["pattern"]
    for rule_id in ("firewall-policy", "a.b_c-1", "-lead", "has space", "x"):
        accepted = re.search(pattern, rule_id) is not None
        try:
            parse_schema(
                {"rules": [{"id": rule_id, "match": {}, "require": {"tags": "T"}}]}
            )
        except SchemaError:
            assert not accepted, rule_id
        else:
            assert accepted, rule_id


def test_the_schema_names_the_url_it_is_published_at() -> None:
    assert _json_schema()["$id"] == JSON_SCHEMA_URL


def test_the_sample_names_the_json_schema() -> None:
    sample = (
        ROOT
        / "samples"
        / "structurizr"
        / "features/network-security/network-security.schema.json"
    )
    data = json.loads(sample.read_text(encoding="utf-8"))
    assert data["$schema"] == JSON_SCHEMA_URL
    assert load_schema(sample).rules


def _schema_examples(path: Path) -> list[tuple[int, str]]:
    """Every ```json block in ``path`` that is a model schema."""
    found: list[tuple[int, str]] = []
    lines = path.read_text(encoding="utf-8").splitlines()
    start = 0
    body: list[str] | None = None
    for number, line in enumerate(lines, start=1):
        if body is None and line.strip() == "```json":
            start, body = number, []
        elif body is not None and line.strip() == "```":
            text = "\n".join(body)
            if '"rules"' in text or '"namespaces"' in text:
                found.append((start, text))
            elif '"id"' in text and '"match"' in text:
                # One rule on its own: check it as a schema of one.
                found.append((start, f'{{"rules": [{text}]}}'))
            body = None
        elif body is not None:
            body.append(line)
    return found


DOCS = [
    ROOT / "docs" / "dsl-reference.md",
    ROOT / "website" / "content" / "linting.md",
]
EXAMPLES = [
    pytest.param(text, id=f"{path.name}:{line}")
    for path in DOCS
    for line, text in _schema_examples(path)
]


@pytest.mark.parametrize("text", EXAMPLES)
def test_every_schema_example_in_the_docs_parses(text: str) -> None:
    parse_schema(json.loads(text))


def test_the_docs_have_schema_examples() -> None:
    for path in DOCS:
        assert _schema_examples(path), f"{path.name} shows no model schema"
