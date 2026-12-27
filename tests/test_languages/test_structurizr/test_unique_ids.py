"""No two elements share an id (PP-343), and nothing loops if they do (PP-344)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from c4studio.graph.view_graph import build_view_graph
from c4studio.impact import analyse
from c4studio.languages.structurizr.dsl import parse_dsl, parse_dsl_file
from c4studio.languages.structurizr.json_reader import parse_json
from c4studio.languages.structurizr.locations import element_locations
from c4studio.lint.model import ModelIndex
from c4studio.models import Workspace

REPEATED = """workspace {
    model {
        a = softwareSystem "A" {
            container "Database" {
                component "Repo"
            }
        }
        b = softwareSystem "B" {
            container "Database" {
                component "Other"
            }
        }
        web = softwareSystem "Web"
        deploymentEnvironment "Dev" {
            deploymentNode "Server" {
                softwareSystemInstance web
            }
        }
        deploymentEnvironment "Live" {
            deploymentNode "Server" {
                softwareSystemInstance web
            }
        }
    }
}
"""


def test_a_repeated_name_keeps_its_own_children() -> None:
    first, second, _ = parse_dsl(REPEATED).software_systems
    assert [(c.id, [k.name for k in c.components]) for c in first.containers] == [
        ("database", ["Repo"])
    ]
    assert [(c.id, [k.name for k in c.components]) for c in second.containers] == [
        ("b.database", ["Other"])
    ]


def test_a_node_name_repeated_across_environments_keeps_its_instances() -> None:
    dev, live = parse_dsl(REPEATED).deployment_nodes
    assert (dev.id, live.id) == ("server", "Live.server")
    assert len(dev.software_system_instances) == 1
    assert len(live.software_system_instances) == 1


def test_siblings_with_one_name_are_numbered() -> None:
    source = 'workspace {\n model {\n  person "A B"\n  person "A B"\n }\n}'
    assert [p.id for p in parse_dsl(source).people] == ["a_b", "a_b_2"]


def test_an_alias_already_used_as_a_generated_id() -> None:
    source = """workspace {
    model {
        softwareSystem "Shop"
        shop = person "Shopkeeper"
        x = softwareSystem "X"
        shop -> x "uses"
    }
}"""
    workspace = parse_dsl(source)
    person = workspace.people[0]
    assert person.id != workspace.software_systems[0].id
    assert workspace.relationships[0].source_id == person.id
    assert not workspace.diagnostics


def test_an_alias_used_twice_is_reported() -> None:
    source = 'workspace {\n model {\n  a = person "One"\n  a = person "Two"\n }\n}'
    workspace = parse_dsl(source)
    assert len({p.id for p in workspace.people}) == 2
    assert [(d.code, d.line) for d in workspace.diagnostics] == [
        ("duplicate-identifier", 4)
    ]


def test_go_to_definition_agrees_with_the_parser(tmp_path: Path) -> None:
    path = tmp_path / "w.dsl"
    path.write_text(REPEATED, encoding="utf-8")
    ids = {element.id for element in ModelIndex(parse_dsl_file(path)).elements}
    locations = element_locations(path)
    assert ids <= set(locations)
    assert locations["database"][1] == 4
    assert locations["b.database"][1] == 9
    assert locations["Live.server"][1] == 20


SAME_NAME = """workspace {
    model {
        softwareSystem "Shop" {
            container "Shop"
        }
        u = person "U"
        u -> shop "x"
    }
    views {
        systemLandscape "L" {
            include *
        }
    }
}"""


def test_a_container_named_as_its_system_draws() -> None:
    workspace = parse_dsl(SAME_NAME)
    graph = build_view_graph(workspace, workspace.views[0])
    assert {node["id"] for node in graph["nodes"]} == {"shop", "u"}
    assert len(graph["edges"]) == 1


@pytest.fixture
def cyclic() -> Workspace:
    """JSON whose container carries its own system's id."""
    system = {"id": "1", "name": "S", "containers": [{"id": "1", "name": "C"}]}
    person = {
        "id": "2",
        "name": "U",
        "relationships": [{"id": "3", "sourceId": "2", "destinationId": "1"}],
    }
    return parse_json(
        json.dumps(
            {
                "model": {"people": [person], "softwareSystems": [system]},
                "views": {"systemLandscapeViews": [{"key": "L", "includes": ["*"]}]},
            }
        )
    )


def test_an_element_that_is_its_own_parent_does_not_loop(cyclic: Workspace) -> None:
    assert build_view_graph(cyclic, cyclic.views[0])["nodes"]
    analyse(cyclic, "1")
