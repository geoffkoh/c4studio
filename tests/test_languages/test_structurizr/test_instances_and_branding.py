"""Deployment instance counts and branding fonts must survive parsing.

Both were parsed and then partly discarded: a range expression collapsed to
the default of 1, and a font's URL was dropped on the floor.
"""

from __future__ import annotations

import json

from c4studio.diagnostics import Diagnostic, Severity
from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.languages.structurizr.json_reader import parse_json
from c4studio.languages.structurizr.json_writer import export_json
from c4studio.models import DeploymentNode


def _deployment_node(source: str) -> DeploymentNode:
    return parse_dsl(source).deployment_nodes[0]


def test_instance_range_expression_is_preserved() -> None:
    """Structurizr allows ``"0..N"``; it used to collapse to 1."""
    node = _deployment_node(
        'workspace "T" {\n'
        "    model {\n"
        '        deploymentEnvironment "P" {\n'
        '            n = deploymentNode "N" "desc" "tech" "Tag" "0..N"\n'
        "        }\n"
        "    }\n"
        "}\n"
    )

    assert node.instances == "0..N"


def test_plain_instance_count_still_works() -> None:
    node = _deployment_node(
        'workspace "T" {\n'
        "    model {\n"
        '        deploymentEnvironment "P" {\n'
        '            n = deploymentNode "N" "desc" "tech" "Tag" 3\n'
        "        }\n"
        "    }\n"
        "}\n"
    )

    assert node.instances == "3"


def test_instances_round_trip_through_workspace_json() -> None:
    workspace = parse_dsl(
        'workspace "T" {\n'
        "    model {\n"
        '        deploymentEnvironment "P" {\n'
        '            n = deploymentNode "N" "desc" "tech" "Tag" "0..N"\n'
        "        }\n"
        "    }\n"
        "}\n"
    )

    reparsed = parse_json(export_json(workspace))

    assert reparsed.deployment_nodes[0].instances == "0..N"


def test_branding_font_keeps_its_url() -> None:
    workspace = parse_dsl(
        'workspace "T" {\n'
        "    model {\n"
        "    }\n"
        "    views {\n"
        "        branding {\n"
        '            logo "https://example.com/logo.png"\n'
        '            font "Open Sans" "https://example.com/font.css"\n'
        "        }\n"
        "    }\n"
        "}\n"
    )

    branding = workspace.views.configuration.branding
    assert branding is not None
    assert branding.font.name == "Open Sans"
    assert branding.font.url == "https://example.com/font.css"


def _diagnostics(block: str) -> list[Diagnostic]:
    text = "workspace {\n    views {\n" + block + "\n    }\n}\n"
    return list(parse_dsl(text).diagnostics)


def test_branding_warns_and_names_what_to_use() -> None:
    (found,) = _diagnostics('        branding {\n            logo "a.png"\n        }')
    assert (found.code, found.severity) == ("deprecated", Severity.WARNING)
    assert (found.line, found.column, found.end_column) == (3, 9, 17)
    assert 'element "Workspace:Icon" { icon' in found.message
    assert "1.0" in found.message
    assert "font" not in found.message

    (found,) = _diagnostics('        branding {\n            font "Inter"\n        }')
    assert "Workspace:Icon" not in found.message
    assert "nothing replaces its font" in found.message


def test_branding_in_json_warns_unless_it_is_empty() -> None:
    def found(branding: dict[str, object]) -> list[str]:
        configuration = {"branding": branding}
        source = json.dumps({"model": {}, "views": {"configuration": configuration}})
        return [d.code for d in parse_json(source).diagnostics]

    assert found({"logo": "a.png"}) == ["deprecated"]
    assert found({"font": {"name": "Inter"}}) == ["deprecated"]
    # What Structurizr writes for a workspace that never had any.
    assert found({}) == found({"font": {}}) == []


def test_branding_font_without_a_url() -> None:
    workspace = parse_dsl(
        'workspace "T" {\n'
        "    model {\n"
        "    }\n"
        "    views {\n"
        "        branding {\n"
        '            font "Open Sans"\n'
        "        }\n"
        "    }\n"
        "}\n"
    )

    branding = workspace.views.configuration.branding
    assert branding is not None
    assert branding.font.name == "Open Sans"
    assert branding.font.url == ""


def test_branding_round_trips_through_workspace_json() -> None:
    workspace = parse_dsl(
        'workspace "T" {\n'
        "    model {\n"
        "    }\n"
        "    views {\n"
        "        branding {\n"
        '            logo "https://example.com/logo.png"\n'
        '            font "Open Sans" "https://example.com/font.css"\n'
        "        }\n"
        "    }\n"
        "}\n"
    )

    exported = json.loads(export_json(workspace))
    branding = exported["workspace"]["views"]["configuration"]["branding"]
    assert branding["font"] == {
        "name": "Open Sans",
        "url": "https://example.com/font.css",
    }

    reparsed = parse_json(export_json(workspace))
    assert reparsed.views.configuration.branding is not None
    assert reparsed.views.configuration.branding.font.url == (
        "https://example.com/font.css"
    )
