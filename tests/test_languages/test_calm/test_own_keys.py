"""``c4studio.*`` keys and tags in a node's or relationship's metadata (PP-362)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from c4studio.graph.view_graph import build_view_graph
from c4studio.languages.calm import project_calm
from c4studio.languages.calm.writer import export_calm
from c4studio.models import Workspace
from c4studio.sources import load_workspace


def _node(uid: str, metadata: Any = None, node_type: str = "service") -> dict[str, Any]:
    node = {"unique-id": uid, "node-type": node_type, "name": uid, "description": uid}
    return node if metadata is None else {**node, "metadata": metadata}


def _connects(uid: str, source: str, target: str, metadata: Any) -> dict[str, Any]:
    ends = {"source": {"node": source}, "destination": {"node": target}}
    return {
        "unique-id": uid,
        "relationship-type": {"connects": ends},
        "metadata": metadata,
    }


def _project(*nodes: dict[str, Any], relationships: Any = ()) -> Workspace:
    document = {"nodes": list(nodes), "relationships": list(relationships)}
    return project_calm(json.dumps(document), name="T").workspace


@pytest.mark.parametrize(
    "metadata",
    [
        {"c4studio.autolayout": "lr", "owner": "team"},
        {"c4studio": {"autolayout": "lr"}, "owner": "team"},
        [{"c4studio.autolayout": "lr"}, {"owner": "team"}],
    ],
)
def test_a_nodes_own_keys_keep_their_names(metadata: Any) -> None:
    element = _project(_node("api", metadata)).find_element("api")
    assert element is not None
    assert element.properties["c4studio.autolayout"] == "lr"
    assert element.properties["calm.metadata.owner"] == "team"
    assert not [k for k in element.properties if "c4studio" in k[1:]]


def test_a_list_is_comma_separated_and_true_is_text() -> None:
    element = _project(
        _node("api", {"c4studio.a": ["X-1", "X-2"], "c4studio.b": True})
    ).find_element("api")
    assert element is not None
    assert element.properties["c4studio.a"] == "X-1, X-2"
    assert element.properties["c4studio.b"] == "true"


@pytest.mark.parametrize("tags", ["Zone, Third party", ["Zone", "Third party"]])
def test_tags_follow_the_ones_the_projection_gives(tags: Any) -> None:
    workspace = _project(
        _node("a", {"c4studio.tags": tags}),
        _node("b"),
        relationships=[_connects("r", "a", "b", {"c4studio.tags": tags})],
    )
    element = workspace.find_element("a")
    assert element is not None
    assert element.tags == ["CALM:service", "Zone", "Third party"]
    assert workspace.relationships[0].tags == ["Zone", "Third party"]


def test_a_relationships_own_keys_keep_their_names() -> None:
    relationship = _project(
        _node("a"),
        _node("b"),
        relationships=[_connects("r", "a", "b", {"c4studio.x": 3, "rate": "daily"})],
    ).relationships[0]
    assert relationship.properties["c4studio.x"] == "3"
    assert relationship.properties["calm.metadata.rate"] == "daily"


def test_a_theme_rule_styles_one_node_by_its_tag(tmp_path: Path) -> None:
    theme = {"elements": [{"tag": "Third party", "background": "#d4d8de"}]}
    (tmp_path / "house.json").write_text(json.dumps(theme), encoding="utf-8")
    document = {
        "metadata": {"c4studio.calm.theme": "house.json"},
        "nodes": [_node("a", {"c4studio.tags": "Third party"}), _node("b")],
    }
    path = tmp_path / "arch.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    workspace = load_workspace(path)
    view = next(v for v in workspace.views if v.type.value == "container")
    fills = {
        node["id"]: node["data"].get("background")
        for node in build_view_graph(workspace, view)["nodes"]
    }
    assert (fills["a"], fills["b"]) == ("#d4d8de", None)


def test_own_keys_survive_an_export() -> None:
    workspace = _project(_node("api", {"c4studio.tags": "Zone", "owner": "team"}))
    exported = export_calm(workspace).document
    node = next(n for n in exported["nodes"] if n["unique-id"] == "api")
    assert node["metadata"]["c4studio.tags"] == "Zone"


def test_a_calm_node_prints_its_unique_id(tmp_path: Path) -> None:
    document = {
        "nodes": [
            {
                "unique-id": "payments-hub",
                "node-type": "system",
                "name": "Payments hub",
                "description": "Routes payments.",
                "metadata": {"c4studio.label.id": "true"},
            }
        ],
        "relationships": [],
    }
    path = tmp_path / "a.calm.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    workspace = load_workspace(path)
    printed = {
        n["data"].get("marks", {}).get("labelId")
        for view in workspace.views
        for n in build_view_graph(workspace, view)["nodes"]
        if n["data"]["label"] == "Payments hub"
    }
    assert printed == {"payments-hub"}
