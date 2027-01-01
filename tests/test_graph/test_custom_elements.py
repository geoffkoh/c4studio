"""Custom elements and custom views are drawn (PP-435)."""

from __future__ import annotations

import warnings
from typing import Any

import pytest

from c4studio.generators.flowchart import FlowchartGenerator
from c4studio.generators.mermaid import MermaidGenerator
from c4studio.graph.react_flow import react_flow_graph
from c4studio.graph.view_graph import build_view_graph
from c4studio.impact import analyse
from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.languages.structurizr.json_reader import parse_json
from c4studio.languages.structurizr.json_writer import export_json
from c4studio.models import Workspace

WORKSPACE = """
workspace {
    model {
        u = person "User"
        b = softwareSystem "Hub"
        s = element "Sensor" "Hardware" "Reads the temperature" "Device"
        group "Site" {
            g = element "Gateway"
        }
        u -> b "Uses"
        s -> g "Sends"
        s -> b "Reports to"
        deploymentEnvironment "Live" {
            deploymentNode "Rack" {
                fw = infrastructureNode "Firewall"
                softwareSystemInstance b
            }
        }
        g -> fw "Goes through"
    }
    views {
%s
        styles {
            element "Element" {
                color #111111
            }
            element "Device" {
                background #222222
            }
        }
    }
}
"""


def _workspace(view: str) -> Workspace:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        return parse_dsl(WORKSPACE % view)


def _drawn(workspace: Workspace) -> tuple[set[str], set[tuple[str, str]]]:
    """What the first view draws, and that no line lacks a box at its end."""
    graph = build_view_graph(workspace, workspace.views[0])
    nodes = {n["id"] for n in graph["nodes"]}
    edges = {(e["source"], e["target"]) for e in graph["edges"]}
    assert {end for edge in edges for end in edge} <= nodes
    return {n["id"] for n in graph["nodes"] if n["data"]["kind"] != "boundary"}, edges


@pytest.mark.parametrize(
    ("view", "nodes", "edges"),
    [
        ('custom "C" { include * }', {"s", "g"}, {("s", "g")}),
        ('custom "C" {\n}', {"s", "g"}, {("s", "g")}),
        ('custom "C" {\ninclude *\nexclude g\n}', {"s"}, set()),
        # Anything else is not a custom element, so not in the view.
        ('custom "C" {\ninclude s b\n}', {"s"}, set()),
        ('custom "C" {\ninclude element.tag==Device\n}', {"s"}, set()),
        ('systemContext b "V" {\ninclude *\n}', {"u", "b"}, {("u", "b")}),
        (
            'systemContext b "V" {\ninclude * s\n}',
            {"u", "b", "s"},
            {("u", "b"), ("s", "b")},
        ),
        ('systemLandscape "V" {\ninclude *\n}', {"u", "b"}, {("u", "b")}),
        ('dynamic * "V" {\ns -> b "Reports"\n}', {"s", "b"}, {("s", "b")}),
    ],
)
def test_which_views_hold_a_custom_element(
    view: str, nodes: set[str], edges: set[tuple[str, str]]
) -> None:
    assert _drawn(_workspace(view)) == (nodes, edges)


def test_a_deployment_view_draws_the_ones_it_names() -> None:
    named, lines = _drawn(_workspace('deployment * "Live" "V" {\ninclude * g\n}'))
    assert {"g", "fw"} <= named
    assert ("g", "fw") in lines
    plain, _ = _drawn(_workspace('deployment * "Live" "V" {\ninclude *\n}'))
    assert "g" not in plain


def _node(workspace: Workspace, element_id: str) -> dict[str, Any]:
    graph = react_flow_graph(workspace, workspace.views[0])
    found: dict[str, Any] = next(n for n in graph["nodes"] if n["id"] == element_id)
    return found


def test_it_is_styled_grouped_and_says_its_metadata() -> None:
    workspace = _workspace('custom "C" {\ninclude *\n}')
    sensor, gateway = _node(workspace, "s"), _node(workspace, "g")
    assert sensor["data"]["technology"] == "Hardware"
    assert sensor["data"]["color"] == "#222222"
    assert sensor["data"]["matchedStyles"] == ["Element", "Device"]
    assert gateway["data"]["textColor"] == "#111111"
    assert gateway["parentId"] == "__group____Site"


def test_mermaid_draws_it() -> None:
    workspace = _workspace('custom "C" "Parts" {\ninclude *\n}')
    flowchart = FlowchartGenerator(workspace).generate_view(workspace.views[0])
    assert 's["Sensor<br/>[Hardware]<br/>Reads the temperature"]' in flowchart
    assert 'g["Gateway"]' in flowchart
    c4 = MermaidGenerator(workspace).generate_view(workspace.views[0])
    assert 'System(s, "Sensor"' in c4


def test_a_custom_view_survives_json() -> None:
    workspace = _workspace('custom "C" {\ninclude *\n}')
    assert _drawn(parse_json(export_json(workspace))) == _drawn(workspace)


def test_impact_knows_it() -> None:
    answer = analyse(_workspace('custom "C" {\ninclude *\n}'), "s")
    assert {hop.id for hop in answer.dependencies} >= {"g", "b"}
    assert answer.views == ["C"]


def test_what_is_not_drawn_says_so() -> None:
    workspace = _workspace(
        'custom "C" {\ninclude s b\n}\nimage b "Pic" {\nimage "a.png"\n}'
    )
    assert [(d.code, d.line) for d in workspace.diagnostics] == [
        ("not-in-custom-view", 23),
        ("view-not-drawn", 25),
    ]
