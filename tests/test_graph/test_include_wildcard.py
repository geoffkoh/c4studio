"""``include *`` and named elements add up, as in Structurizr (PP-342)."""

from __future__ import annotations

import json

import pytest

from c4studio.graph.view_graph import build_view_graph
from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.languages.structurizr.json_reader import parse_json
from c4studio.languages.structurizr.json_writer import export_json
from c4studio.models import Workspace

WORKSPACE = """
workspace {
    model {
        u = person "U"
        s = softwareSystem "S" {
            a = container "A"
            b = container "B"
        }
        x = softwareSystem "X"
        y = softwareSystem "Y" "" "Late"
        u -> a "uses"
        a -> b "reads"
        b -> x "calls"
    }
    views {
        container s "V" {
%s
        }
    }
}
"""


def _ids(workspace: Workspace) -> set[str]:
    graph = build_view_graph(workspace, workspace.views[0])
    return {node["id"] for node in graph["nodes"]} - {"s"}


@pytest.mark.parametrize(
    "lines", ["include *\ninclude y", "include y\ninclude *", "include * y"]
)
def test_naming_an_element_adds_it_to_the_wildcard(lines: str) -> None:
    workspace = parse_dsl(WORKSPACE % lines)
    assert _ids(workspace) == {"u", "a", "b", "x", "y"}
    assert len(build_view_graph(workspace, workspace.views[0])["edges"]) == 3


def test_an_expression_adds_to_the_wildcard_too() -> None:
    workspace = parse_dsl(WORKSPACE % "include *\ninclude element.tag==Late")
    assert _ids(workspace) == {"u", "a", "b", "x", "y"}


def test_named_elements_alone_are_the_whole_view() -> None:
    assert _ids(parse_dsl(WORKSPACE % "include a x")) == {"a", "x"}


def test_exclude_still_applies_last() -> None:
    lines = "include *\ninclude y\nexclude u y"
    assert _ids(parse_dsl(WORKSPACE % lines)) == {"a", "b", "x"}


@pytest.mark.parametrize("lines", ["include *\ninclude y", "include a x"])
def test_the_view_survives_json(lines: str) -> None:
    workspace = parse_dsl(WORKSPACE % lines)
    assert _ids(parse_json(export_json(workspace))) == _ids(workspace)


def test_a_json_view_draws_only_the_elements_it_lists() -> None:
    model = {"softwareSystems": [{"id": "1", "name": "A"}, {"id": "2", "name": "B"}]}
    view = {"key": "L", "elements": [{"id": "1"}]}
    source = json.dumps({"model": model, "views": {"systemLandscapeViews": [view]}})
    assert _ids(parse_json(source)) == {"1"}
