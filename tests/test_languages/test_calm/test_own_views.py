"""Views and groups an architecture defines in metadata (PP-410)."""

from __future__ import annotations

import json
from typing import Any

import pytest

from c4studio.graph.react_flow import react_flow_graph
from c4studio.languages.calm import project_calm
from c4studio.languages.calm.writer import export_calm
from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.models import View, Workspace


def _node(uid: str, kind: str = "system", **own: Any) -> dict[str, Any]:
    return {
        "unique-id": uid,
        "node-type": kind,
        "name": uid.title(),
        "description": uid,
        "metadata": {f"c4studio.{key}": value for key, value in own.items()},
    }


def _connects(source: str, target: str, **own: Any) -> dict[str, Any]:
    ends = {"source": {"node": source}, "destination": {"node": target}}
    return {
        "unique-id": f"{source}-{target}",
        "relationship-type": {"connects": ends},
        "metadata": {f"c4studio.{key}": value for key, value in own.items()},
    }


def _holds(kind: str, container: str, *nodes: str) -> dict[str, Any]:
    return {
        "unique-id": f"{kind}-{container}",
        "relationship-type": {kind: {"container": container, "nodes": list(nodes)}},
    }


def _load(views: Any = None, **metadata: Any) -> Workspace:
    if views is not None:
        metadata["c4studio.calm.views"] = views
    document = {
        "$schema": "https://calm.finos.org/release/1.2/meta/calm.json",
        "nodes": [
            _node("shop", tags=["Going"]),
            _node("web", "service", group="Office", tags=["Going"]),
            _node("api", "service", group="Data centre/Inner"),
            _node("db", "database", group="Data centre", tags=["New"]),
            _node("bank", tags=["New"]),
            _node("rack", "network"),
        ],
        "relationships": [
            _holds("composed-of", "shop", "web", "api", "db"),
            _holds("deployed-in", "rack", "web", "db"),
            _connects("web", "api"),
            _connects("api", "bank"),
            _connects("web", "db", tags=["New"]),
        ],
        "metadata": metadata,
    }
    return project_calm(json.dumps(document), name="x").workspace


def _view(workspace: Workspace, key: str) -> View:
    return next(view for view in workspace.views if view.key == key)


def _drawn(workspace: Workspace, key: str) -> set[str]:
    payload = react_flow_graph(workspace, _view(workspace, key))
    return {
        node["id"] for node in payload["nodes"] if node["data"]["kind"] != "boundary"
    }


def _lines(workspace: Workspace, key: str) -> set[tuple[str, str]]:
    edges = react_flow_graph(workspace, _view(workspace, key))["edges"]
    return {(edge["source"], edge["target"]) for edge in edges}


def _problems(workspace: Workspace) -> list[str]:
    return [d.message for d in workspace.diagnostics if d.code == "calm:views"]


def test_a_group_is_drawn_round_its_nodes_and_nests() -> None:
    workspace = _load()
    nodes = react_flow_graph(workspace, _view(workspace, "containers-shop"))["nodes"]
    label = {node["id"]: node["data"]["label"] for node in nodes}
    inside = {
        label[node["id"]]: label.get(node.get("parentId", ""), "") for node in nodes
    }
    assert inside == {
        "Shop": "",
        "Bank": "",
        "Office": "Shop",
        "Web": "Office",
        "Data centre": "Shop",
        "Db": "Data centre",
        "Inner": "Data centre",
        "Api": "Inner",
    }


@pytest.mark.parametrize(
    ("view", "drawn"),
    [
        ({"type": "landscape", "include": ["shop", "bank"]}, {"shop", "bank"}),
        ({"type": "landscape"}, {"shop", "bank"}),
        # A tag finds what the kind of view shows; an id is taken at its word.
        ({"type": "landscape", "include": ["tag:Going"]}, {"shop"}),
        ({"type": "landscape", "include": ["bank", "web"]}, {"bank", "web"}),
        ({"type": "containers", "scope": "shop"}, {"web", "api", "db", "bank"}),
        ({"type": "containers", "include": "tag:New"}, {"db", "bank"}),
        ({"type": "container", "include": ["group:Data centre"]}, {"api", "db"}),
        ({"type": "containers", "include": ["*"], "exclude": ["tag:New"]}, {"web", "api"}),
        ({"type": "System context", "scope": "shop"}, {"shop", "bank"}),
        ({"type": "deployment"}, {"web@rack", "db@rack"}),
        ({"type": "deployment", "include": ["web"]}, {"web@rack"}),
    ],
)  # fmt: skip
def test_a_view_shows_what_it_includes(view: dict[str, Any], drawn: set[str]) -> None:
    workspace = _load([{"key": "mine", **view}])
    assert _problems(workspace) == []
    assert _drawn(workspace, "mine") == drawn


@pytest.mark.parametrize(
    ("view", "lines"),
    [
        ({"type": "containers"}, {("web", "api"), ("api", "bank"), ("web", "db")}),
        (
            {"type": "containers", "exclude": ["web-api"]},
            {("api", "bank"), ("web", "db")},
        ),
        # A tag leaves out the relationships that have it, and the nodes.
        ({"type": "containers", "exclude": "tag:New"}, {("web", "api")}),
        # A landscape draws it between the systems, and leaves it out too.
        ({"type": "landscape"}, {("shop", "bank")}),
        ({"type": "landscape", "exclude": ["api-bank"]}, set()),
        ({"type": "deployment"}, {("web@rack", "db@rack")}),
        ({"type": "deployment", "exclude": ["web-db"]}, set()),
    ],
)
def test_a_view_leaves_out_relationships(
    view: dict[str, Any], lines: set[tuple[str, str]]
) -> None:
    workspace = _load([{"key": "mine", **view}])
    assert _problems(workspace) == []
    assert _lines(workspace, "mine") == lines


def test_the_ends_of_a_relationship_left_out_are_still_drawn() -> None:
    workspace = _load([{"key": "k", "type": "containers", "exclude": ["web-api"]}])
    assert _drawn(workspace, "k") == {"web", "api", "db", "bank"}


def test_a_view_has_its_title_direction_and_properties() -> None:
    properties = {"c4studio.legend.mode": "cues", "n": 2, "on": True, "l": ["+", "~"]}
    workspace = _load(
        [
            {
                "key": "mine",
                "type": "landscape",
                "title": "Mine",
                "description": "What it is for",
                "direction": "lr",
                "properties": properties,
            },
            {"key": "plain", "type": "landscape"},
        ]
    )
    view = _view(workspace, "mine")
    assert (view.title, view.description) == ("Mine", "What it is for")
    assert view.auto_layout and view.auto_layout.rank_direction.value == "LeftRight"
    assert view.properties == {
        "c4studio.legend.mode": "cues",
        "n": "2",
        "on": "true",
        "l": "+, ~",
    }
    assert _view(workspace, "plain").title == "plain"
    # The definitions are not facts about the workspace.
    assert not any("calm.views" in key for key in workspace.properties)


def test_a_view_takes_the_place_of_a_created_one() -> None:
    created = [view.key for view in _load().views]
    workspace = _load(
        [{"key": "containers-shop", "type": "containers", "include": ["web"]}]
    )
    assert [view.key for view in workspace.views] == created
    assert _drawn(workspace, "containers-shop") == {"web"}


@pytest.mark.parametrize(
    ("views", "says"),
    [
        ("landscape", "must be a list"),
        (["landscape"], "views[0]: must be an object"),
        ([{"type": "landscape"}], "views[0].key: a view needs a key"),
        ([{"key": "../x", "type": "landscape"}], "a view needs a key"),
        ([{"key": "k", "type": "map"}], "views[0].type: must be one of landscape"),
        ([{"key": "k", "type": "containers", "scope": "bank"}], "a system that has"),
        ([{"key": "k", "type": "context"}], "views[0].scope: the scope"),
        ([{"key": "k", "type": "components"}], "a container that has components"),
        ([{"key": "k", "type": "landscape", "include": ["nope"]}], "nothing to show"),
    ],
)
def test_a_view_that_cannot_be_drawn_is_left_out(views: Any, says: str) -> None:
    workspace = _load(views)
    assert [v.key for v in workspace.views] == [v.key for v in _load().views]
    assert any(says in problem for problem in _problems(workspace))


@pytest.mark.parametrize(
    ("extra", "says"),
    [
        ({"include": ["bank", "nope"]}, "'nope' matches nothing"),
        ({"include": ["bank"], "layout": "x"}, "no such field"),
        ({"include": ["bank"], "direction": "up"}, "must be one of tb"),
        ({"include": ["bank"], "properties": []}, "must be an object"),
        ({"include": ["bank"], "exclude": ["*"]}, "would leave nothing"),
        ({"include": ["bank"], "exclude": ["nope"]}, "'nope' matches nothing"),
        # What holds what is a boundary, not a line.
        ({"include": ["bank"], "exclude": ["composed-of-shop"]}, "matches nothing"),
        ({"include": ["bank", "web-api"]}, "'web-api' is a relationship; one is"),
    ],
)
def test_one_bad_part_does_not_lose_the_view(extra: Any, says: str) -> None:
    workspace = _load([{"key": "k", "type": "landscape", **extra}])
    assert _drawn(workspace, "k") == {"bank"}
    [problem] = _problems(workspace)
    assert says in problem


def test_a_second_view_with_one_key_is_left_out() -> None:
    view = {"key": "k", "type": "landscape"}
    workspace = _load([{**view, "title": "First"}, {**view, "title": "Second"}])
    assert _view(workspace, "k").title == "First"
    assert "already used" in _problems(workspace)[0]


def test_an_exported_group_reads_back() -> None:
    dsl = parse_dsl("""
workspace {
    model {
        properties {
            "structurizr.groupSeparator" "/"
        }
        group "Bank" {
            group "Retail" {
                shop = softwareSystem "Shop"
            }
        }
        other = softwareSystem "Other"
    }
}
""")
    text = export_calm(dsl).to_json()
    again = project_calm(text, name="x").workspace
    assert {s.name: s.group for s in again.software_systems} == {
        "Shop": "Bank/Retail",
        "Other": "",
    }
