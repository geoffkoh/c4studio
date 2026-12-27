"""Reading a model schema (PP-280): every mistake named, with where it is."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner

from c4studio.cli.main import cli
from c4studio.diagnostics import Severity
from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.lint.schema import (
    SCHEMA_PROPERTY,
    SchemaError,
    load_schema,
    parse_schema,
    schema_path,
)

FULL: dict[str, Any] = {
    "$schema": "https://example.invalid/c4studio-schema.json",
    "namespaces": {
        "fw": ["defaultPolicy", "ruleset", "ruleId"],
        "net": {"keys": ["cidr", "vlan"], "severity": "error"},
    },
    "rules": [
        {
            "id": "firewall-policy",
            "description": "a firewall states its default policy",
            "severity": "error",
            "match": {"kind": "infrastructureNode", "tags": ["Firewall"]},
            "require": {
                "properties": {
                    "fw.defaultPolicy": {"enum": ["deny", "allow"]},
                    "fw.ruleset": True,
                },
                "technology": True,
                "outgoing": {"to": {"kind": ["containerInstance"]}},
            },
        },
        {
            "id": "firewall-rule-id",
            "match": {"relationship": {"from": {"tags": "Firewall"}}},
            "require": {
                "properties": {"fw.ruleId": {"pattern": "^[A-Z]+-\\d+$"}},
                "tags": ["Firewall rule"],
            },
        },
        {
            "id": "zone-behind-firewall",
            "match": {
                "kind": "containerInstance",
                "inside": {"properties": {"net.vlan": {"format": "integer"}}},
                "environment": "Production",
            },
            "require": {
                "incoming": [
                    {"from": {"tags": ["Firewall"]}, "min": 1},
                    {"properties": {"fw.ruleId": True}},
                ]
            },
        },
    ],
}


def test_a_full_schema_reads() -> None:
    schema = parse_schema(FULL)
    assert [rule.id for rule in schema.rules] == [
        "firewall-policy",
        "firewall-rule-id",
        "zone-behind-firewall",
    ]
    policy, rule_id, zone = schema.rules
    assert policy.severity is Severity.ERROR
    assert policy.elements is not None
    assert policy.elements.kinds == ("infrastructureNode",)
    assert policy.require.properties["fw.defaultPolicy"].enum == ("deny", "allow")
    assert policy.require.outgoing[0].other is not None
    assert rule_id.severity is Severity.WARNING
    assert rule_id.relationships is not None
    assert rule_id.relationships.source is not None
    assert rule_id.relationships.source.tags == ("Firewall",)
    assert not rule_id.relationships.derived
    assert zone.elements is not None
    assert zone.elements.inside is not None
    assert zone.require.incoming[0].minimum == 1
    assert {ns.prefix: ns.severity for ns in schema.namespaces} == {
        "fw": Severity.WARNING,
        "net": Severity.ERROR,
    }


def test_shorthands() -> None:
    """``true`` is "present"; a string is "equals"; one tag needs no list."""
    rule = parse_schema(
        {
            "rules": [
                {
                    "id": "r",
                    "match": {"kind": "person", "properties": {"team": "core"}},
                    "require": {"properties": {"owner": True}},
                }
            ]
        }
    ).rules[0]
    assert rule.elements is not None
    assert rule.elements.properties["team"].equals == "core"
    test = rule.require.properties["owner"]
    assert (test.equals, test.enum, test.pattern, test.format) == (None,) * 4


def _with_rule(**changes: Any) -> dict[str, Any]:
    rule: dict[str, Any] = {
        "id": "r",
        "match": {"kind": "container"},
        "require": {"description": True},
    }
    rule.update(changes)
    return {"rules": [rule]}


@pytest.mark.parametrize(
    ("data", "where", "says"),
    [
        ([], "", "expected an object"),
        ({"rule": []}, "", "unknown key 'rule'"),
        ({"rules": {}}, "rules", "expected a list"),
        ({"rules": [{"match": {}, "require": {}}]}, "rules[0]", "missing 'id'"),
        (_with_rule(id="has space"), "rules[0].id", "letters, digits"),
        (_with_rule(severity="fatal"), "rules[0].severity", '"warning" or "error"'),
        (_with_rule(match={"kind": "server"}), "rules[0].match.kind", "'server'"),
        (
            _with_rule(match={"kind": ["person", "box"]}),
            "rules[0].match.kind[1]",
            "'box'",
        ),
        (
            _with_rule(match={"kinds": "person"}),
            "rules[0].match",
            "unknown key 'kinds'",
        ),
        (
            _with_rule(match={"relationship": {}, "kind": "person"}),
            "rules[0].match",
            "cannot be combined",
        ),
        (_with_rule(require={}), "rules[0].require", "requires nothing"),
        (
            _with_rule(require={"properties": {"a": {"pattern": "("}}}),
            'rules[0].require.properties["a"].pattern',
            "invalid regex",
        ),
        (
            _with_rule(require={"properties": {"a": {"format": "mac"}}}),
            'rules[0].require.properties["a"].format',
            "integer",
        ),
        (
            _with_rule(require={"properties": {"a": {"enum": []}}}),
            'rules[0].require.properties["a"].enum',
            "at least one",
        ),
        (
            _with_rule(require={"incoming": {"to": {}}}),
            "rules[0].require.incoming",
            "unknown key 'to'",
        ),
        (
            _with_rule(require={"outgoing": [{"min": 0}]}),
            "rules[0].require.outgoing[0].min",
            "at least 1",
        ),
        (
            _with_rule(
                match={"relationship": {"from": {}}},
                require={"incoming": {"from": {}}},
            ),
            "rules[0].require",
            "unknown key 'incoming'",
        ),
        (
            {"namespaces": {"fw.rules": ["a"]}},
            'namespaces["fw.rules"]',
            "without dots",
        ),
        ({"namespaces": {"fw": {"severity": "error"}}}, 'namespaces["fw"]', "'keys'"),
    ],
)
def test_mistakes_are_named_where_they_are(data: Any, where: str, says: str) -> None:
    with pytest.raises(SchemaError) as raised:
        parse_schema(data)
    message = str(raised.value)
    assert message.startswith(f"{where}: " if where else ""), message
    assert says in message


def test_a_rule_id_is_used_once() -> None:
    data = {"rules": [_with_rule()["rules"][0], _with_rule()["rules"][0]]}
    with pytest.raises(SchemaError, match=r"rules\[1\]\.id: 'r' is used"):
        parse_schema(data)


def test_a_file_that_is_not_json_says_where(tmp_path: Path) -> None:
    path = tmp_path / "schema.json"
    path.write_text('{\n  "rules": [,]\n}', encoding="utf-8")
    with pytest.raises(SchemaError, match="line 2, column"):
        load_schema(path)


def test_a_missing_file(tmp_path: Path) -> None:
    with pytest.raises(SchemaError, match="cannot read"):
        load_schema(tmp_path / "nope.json")


def _workspace_naming(schema: str) -> str:
    return (
        'workspace "W" {\n'
        f'    properties {{\n        "{SCHEMA_PROPERTY}" "{schema}"\n    }}\n'
        '    model {\n        u = person "User" "Uses it"\n'
        '        s = softwareSystem "S" "Does it"\n        u -> s "Uses"\n    }\n'
        "}\n"
    )


def test_the_workspace_names_its_schema_relative_to_itself(tmp_path: Path) -> None:
    source = tmp_path / "models" / "ws.dsl"
    workspace = parse_dsl(_workspace_naming("../schemas/house.json"))
    assert schema_path(workspace, source) == tmp_path / "models/../schemas/house.json"
    assert schema_path(parse_dsl('workspace "W" { model { } }'), source) is None


class TestCli:
    def _write(self, tmp_path: Path, schema: Any, name: str = "schema.json") -> Path:
        path = tmp_path / name
        path.write_text(json.dumps(schema), encoding="utf-8")
        return path

    def test_a_good_schema_named_by_the_workspace_is_read(self, tmp_path: Path) -> None:
        self._write(tmp_path, {"rules": []})
        source = tmp_path / "ws.dsl"
        source.write_text(_workspace_naming("schema.json"), encoding="utf-8")
        result = CliRunner().invoke(cli, ["lint", str(source)])
        assert result.exit_code == 0, result.output

    def test_a_bad_schema_stops_lint_and_says_why(self, tmp_path: Path) -> None:
        self._write(tmp_path, {"rules": [{"id": "r"}]})
        source = tmp_path / "ws.dsl"
        source.write_text(_workspace_naming("schema.json"), encoding="utf-8")
        result = CliRunner().invoke(cli, ["lint", str(source)])
        assert result.exit_code != 0
        assert "schema.json: rules[0]: missing 'match'" in result.output

    def test_a_named_schema_that_is_missing_is_an_error(self, tmp_path: Path) -> None:
        source = tmp_path / "ws.dsl"
        source.write_text(_workspace_naming("gone.json"), encoding="utf-8")
        result = CliRunner().invoke(cli, ["lint", str(source)])
        assert result.exit_code != 0
        assert "gone.json: cannot read the schema" in result.output

    def test_the_option_overrides_the_property(self, tmp_path: Path) -> None:
        good = self._write(tmp_path, {"rules": []}, "good.json")
        source = tmp_path / "ws.dsl"
        source.write_text(_workspace_naming("gone.json"), encoding="utf-8")
        result = CliRunner().invoke(cli, ["lint", str(source), "--schema", str(good)])
        assert result.exit_code == 0, result.output
