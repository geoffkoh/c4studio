"""Checking a model against its schema (PP-281)."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner

from c4studio.cli.main import cli
from c4studio.diagnostics import Severity
from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.lint import LintConfig, lint
from c4studio.lint.schema import check_schema, parse_schema
from c4studio.models.elements import Relationship

SAMPLES = Path(__file__).resolve().parents[2] / "samples" / "structurizr"

DSL = """
workspace "W" {
    model {
        u = person "User" "Uses it"
        s = softwareSystem "Shop" "Sells things" {
            web = container "Web" "Front end" "React"
            api = container "API" "" "Java"
        }
        u -> web "Browses"
        web -> api "Calls" "HTTPS" {
            properties {
                "fw.port" "443"
            }
        }
        live = deploymentEnvironment "Live" {
            zone = deploymentNode "Zone" "" "" "Network Zone" {
                properties {
                    "net.cidr" "10.0.0.0/24"
                    "net.vlan" "twenty"
                }
                fw = infrastructureNode "Firewall" "Perimeter" "Palo Alto" "Firewall" {
                    properties {
                        "fw.defaultPolicy" "maybe"
                        "fw.rulset" "r1"
                    }
                }
                vm = deploymentNode "VM" {
                    webInstance = containerInstance web {
                        properties {
                            "net.port" "8080"
                        }
                    }
                    apiInstance = containerInstance api {
                        properties {
                            "net.port" "99999"
                        }
                    }
                }
                fw -> webInstance "R-1 allow web" {
                    tags "Firewall rule"
                    properties {
                        "fw.ruleId" "R-1"
                    }
                }
                fw -> apiInstance "allow api"
            }
        }
    }
}
"""


def _check(schema: dict[str, Any]) -> list[tuple[str, str, str]]:
    found = check_schema(parse_dsl(DSL), parse_schema(schema))
    return [(f.code, f.element_id, f.message) for f in found]


def _rule(match: Any, require: Any, **extra: Any) -> dict[str, Any]:
    return {"rules": [{"id": "r", "match": match, "require": require, **extra}]}


class TestMatching:
    def test_by_kind_and_tag(self) -> None:
        found = _check(_rule({"tags": ["Firewall"]}, {"properties": {"x": True}}))
        assert [element for _, element, _ in found] == ["fw"]

    def test_by_property_value(self) -> None:
        found = _check(
            _rule(
                {"kind": "containerInstance", "properties": {"net.port": "8080"}},
                {"properties": {"x": True}},
            )
        )
        assert [element for _, element, _ in found] == ["webInstance"]

    def test_by_ancestor(self) -> None:
        found = _check(
            _rule(
                {"inside": {"tags": ["Network Zone"]}, "kind": "containerInstance"},
                {"properties": {"x": True}},
            )
        )
        assert [element for _, element, _ in found] == ["webInstance", "apiInstance"]

    def test_by_environment(self) -> None:
        assert (
            _check(
                _rule(
                    {"kind": "deploymentNode", "environment": "Test"},
                    {"description": True},
                )
            )
            == []
        )
        found = _check(
            _rule(
                {"kind": "deploymentNode", "environment": "Live"}, {"description": True}
            )
        )
        assert [element for _, element, _ in found] == ["zone", "vm"]

    def test_an_instance_matches_its_containers_tags(self) -> None:
        found = _check(_rule({"tags": ["Container"]}, {"properties": {"x": True}}))
        assert {element for _, element, _ in found} == {
            "web",
            "api",
            "webInstance",
            "apiInstance",
        }

    def test_relationships_by_their_ends(self) -> None:
        found = _check(
            _rule(
                {"relationship": {"from": {"tags": ["Firewall"]}}},
                {"tags": ["Firewall rule"]},
            )
        )
        assert len(found) == 1
        code, element, message = found[0]
        assert (code, element) == ("schema:r", "fw")
        assert message.startswith(
            "relationship Firewall -> API 'allow api': not tagged 'Firewall rule'"
        )

    def test_derived_relationships_are_skipped_unless_asked_for(self) -> None:
        """A Structurizr JSON workspace carries copies of relationships onto
        instances (``linkedRelationshipId``); a rule is about what was
        written unless it says ``derived``."""
        workspace = parse_dsl(DSL)
        workspace.model.relationships.append(
            Relationship(
                source_id="webInstance",
                destination_id="apiInstance",
                description="Calls",
                linked_relationship_id="web-api",
            )
        )
        match: dict[str, Any] = {"to": {"kind": "containerInstance"}}

        def found(relationship_match: dict[str, Any]) -> list[str]:
            schema = parse_schema(
                _rule({"relationship": relationship_match}, {"tags": ["Rule"]})
            )
            return [f.message for f in check_schema(workspace, schema)]

        written = found(match)
        everything = found({**match, "derived": True})
        assert not any("Web -> API" in m for m in written)
        assert any("Web -> API 'Calls'" in m for m in everything)
        assert len(everything) == len(written) + 1


class TestRequirements:
    def test_value_tests(self) -> None:
        found = _check(
            _rule(
                {"kind": ["infrastructureNode", "deploymentNode", "containerInstance"]},
                {
                    "properties": {
                        "fw.defaultPolicy": {"enum": ["deny", "allow"]},
                    }
                },
            )
        )
        messages = {element: message for _, element, message in found}
        assert (
            "property 'fw.defaultPolicy' is 'maybe', expected one of 'deny', 'allow'"
            in (messages["fw"])
        )
        assert messages["zone"].startswith("deploymentNode 'Zone': no property")

    @pytest.mark.parametrize(
        ("key", "test", "failing"),
        [
            ("net.vlan", {"format": "integer"}, {"zone"}),
            ("net.cidr", {"format": "cidr"}, set()),
            ("net.port", {"format": "port"}, {"apiInstance"}),
            ("net.port", {"pattern": "^80"}, {"apiInstance"}),
            ("net.port", {"equals": "8080"}, {"apiInstance"}),
        ],
    )
    def test_formats_and_patterns(
        self, key: str, test: dict[str, Any], failing: set[str]
    ) -> None:
        match = {"properties": {key: True}}
        found = _check(_rule(match, {"properties": {key: test}}))
        assert {element for _, element, _ in found} == failing

    def test_tags_description_technology(self) -> None:
        found = _check(
            _rule(
                {"kind": "container"},
                {"description": True, "technology": True, "tags": ["Owned"]},
            )
        )
        assert [
            (element, message.split(": ", 1)[1].split(" (")[0])
            for _, element, message in found
        ] == [
            ("web", "not tagged 'Owned'"),
            ("api", "not tagged 'Owned'"),
            ("api", "no description"),
        ]

    def test_an_incoming_relationship_from_something(self) -> None:
        found = _check(
            _rule(
                {"kind": "containerInstance"},
                {
                    "incoming": {
                        "from": {"tags": ["Firewall"]},
                        "tags": ["Firewall rule"],
                    }
                },
            )
        )
        assert [(element, message) for _, element, message in found] == [
            (
                "apiInstance",
                (
                    "containerInstance 'API': no incoming 'Firewall rule' relationship "
                    "from an element tagged 'Firewall' (r)"
                ),
            )
        ]

    def test_a_minimum_count_of_outgoing_relationships(self) -> None:
        found = _check(
            _rule(
                {"tags": ["Firewall"]},
                {"outgoing": {"to": {"kind": "containerInstance"}, "min": 3}},
            )
        )
        assert [message for _, _, message in found] == [
            (
                "infrastructureNode 'Firewall': 2 of the 3 outgoing relationships to a "
                "containerInstance it needs (r)"
            )
        ]

    def test_relationship_requirements_can_test_properties(self) -> None:
        found = _check(
            _rule(
                {"kind": "containerInstance"},
                {"incoming": {"properties": {"fw.ruleId": {"pattern": "^R-"}}}},
            )
        )
        assert [element for _, element, _ in found] == ["apiInstance"]


def test_closed_namespaces_catch_unknown_keys() -> None:
    found = _check({"namespaces": {"fw": ["defaultPolicy", "ruleId", "port"]}})
    assert [(code, element) for code, element, _ in found] == [
        ("schema:namespace-fw", "fw")
    ]
    assert "'fw.rulset' is not a known fw.* property" in found[0][2]


def test_a_description_labels_the_finding() -> None:
    found = _check(
        _rule({"tags": ["Firewall"]}, {"properties": {"x": True}}, description="why")
    )
    assert found[0][2].endswith("(r: why)")


class TestLint:
    def test_schema_findings_carry_severity_and_element(self) -> None:
        schema = parse_schema(
            _rule({"tags": ["Firewall"]}, {"properties": {"x": True}}, severity="error")
        )
        findings = [
            d for d in lint(parse_dsl(DSL), schema=schema) if d.code == "schema:r"
        ]
        assert len(findings) == 1
        assert findings[0].severity is Severity.ERROR
        assert findings[0].element_id == "fw"
        assert findings[0].to_dict()["elementId"] == "fw"

    def test_a_schema_rule_can_be_ignored_like_any_other(self) -> None:
        schema = parse_schema(
            _rule({"tags": ["Firewall"]}, {"properties": {"x": True}})
        )
        config = LintConfig(ignore={"schema:r"})
        assert not [
            d
            for d in lint(parse_dsl(DSL), config, schema=schema)
            if d.code == "schema:r"
        ]


class TestCli:
    def _workspace(self, tmp_path: Path, schema: dict[str, Any]) -> Path:
        (tmp_path / "schema.json").write_text(json.dumps(schema), encoding="utf-8")
        source = tmp_path / "ws.dsl"
        source.write_text(
            'workspace "W" {\n'
            '    properties {\n        "c4studio.schema" "schema.json"\n    }\n'
            '    model {\n        u = person "User" "Uses it"\n'
            '        s = softwareSystem "S" "Does it"\n        u -> s "Uses"\n    }\n'
            "}\n",
            encoding="utf-8",
        )
        return source

    def test_an_error_fails_even_with_exit_zero(self, tmp_path: Path) -> None:
        source = self._workspace(
            tmp_path, _rule({"kind": "person"}, {"tags": ["Owned"]}, severity="error")
        )
        result = CliRunner().invoke(cli, ["lint", str(source), "--exit-zero"])
        assert result.exit_code == 1
        assert "person 'User': not tagged 'Owned'" in result.output

    def test_a_warning_respects_exit_zero(self, tmp_path: Path) -> None:
        source = self._workspace(
            tmp_path, _rule({"kind": "person"}, {"tags": ["Owned"]})
        )
        assert (
            CliRunner().invoke(cli, ["lint", str(source), "--exit-zero"]).exit_code == 0
        )
        assert CliRunner().invoke(cli, ["lint", str(source)]).exit_code == 1

    def test_json_names_the_element(self, tmp_path: Path) -> None:
        source = self._workspace(
            tmp_path, _rule({"kind": "person"}, {"tags": ["Owned"]}, severity="error")
        )
        result = CliRunner().invoke(cli, ["lint", str(source), "--json"])
        findings = json.loads(result.stdout)
        assert findings[0]["elementId"] == "u"
        assert findings[0]["severity"] == "error"
        assert findings[0]["code"] == "schema:r"


class TestNetworkSample:
    """The sample states its house rules as a schema, and keeps them."""

    def test_the_sample_passes_its_own_schema(self) -> None:
        result = CliRunner().invoke(
            cli, ["lint", str(SAMPLES / "features/network-security/workspace.dsl")]
        )
        assert result.exit_code == 0, result.output

    def test_breaking_a_rule_is_caught(self, tmp_path: Path) -> None:
        for name in (
            "workspace.dsl",
            "network-security.schema.json",
        ):
            shutil.copy(SAMPLES / "features/network-security" / name, tmp_path / name)
        source = tmp_path / "workspace.dsl"
        text = source.read_text(encoding="utf-8")
        text = text.replace('"fw.ruleId" "EDGE-150"', '"fw.ruleid" "EDGE-150"')
        text = re.sub(
            r"\n            coreFw -> storeInstance .*?\n            }\n",
            "\n",
            text,
            flags=re.DOTALL,
        )
        source.write_text(text, encoding="utf-8")
        result = CliRunner().invoke(cli, ["lint", str(source), "--json"])
        assert result.exit_code == 1
        codes = sorted(f["code"] for f in json.loads(result.stdout))
        assert codes == [
            "schema:firewall-rule",
            "schema:listener-behind-firewall",
            "schema:namespace-fw",
        ]
