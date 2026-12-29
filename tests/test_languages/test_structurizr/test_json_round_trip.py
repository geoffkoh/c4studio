"""What a view draws survives Structurizr JSON, both ways (PP-349)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from c4studio.graph.view_graph import build_view_graph
from c4studio.languages.structurizr.json_reader import parse_json
from c4studio.languages.structurizr.json_writer import export_json
from c4studio.models import Workspace
from c4studio.sources import load_workspace

SAMPLES = Path(__file__).parents[3] / "samples" / "structurizr"
#: A file with a workspace block; the rest are fragments of one.
WORKSPACES = [
    path
    for path in sorted(SAMPLES.parent.rglob("*.dsl"))
    if path.read_text(encoding="utf-8").lstrip().startswith(("workspace", "//", "/*"))
    and "\nworkspace" in "\n" + path.read_text(encoding="utf-8")
]


def _drawn(workspace: Workspace) -> dict[str, Any]:
    """Each view's boxes and lines.

    Not a lifted line's label, which is the first of the relationships it
    stands for: JSON keeps them under their sources, not in model order.
    """
    drawn = {}
    for view in workspace.views:
        graph = build_view_graph(workspace, view)
        drawn[view.key] = (
            sorted(node["id"] for node in graph["nodes"]),
            sorted((e["source"], e["target"]) for e in graph["edges"]),
        )
    return drawn


@pytest.mark.filterwarnings("ignore")
@pytest.mark.parametrize("path", WORKSPACES, ids=lambda p: p.stem)
def test_every_sample_draws_the_same_after_export(path: Path) -> None:
    workspace = load_workspace(path)
    assert _drawn(parse_json(export_json(workspace))) == _drawn(workspace)


def test_the_samples_are_found() -> None:
    assert len(WORKSPACES) > 10


# --- as Structurizr writes it ----------------------------------------------


def _rel(id_: str, to: str, linked: str = "") -> dict[str, str]:
    data = {"id": id_, "destinationId": to, "description": id_}
    return {**data, "linkedRelationshipId": linked} if linked else data


def _structurizr(**views: Any) -> dict[str, Any]:
    """Two systems with a container each, deployed behind a firewall."""

    def system(id_: str, *rels: Any, inner: list[Any]) -> dict[str, Any]:
        container = {"id": f"{id_}c", "name": f"{id_}c", "relationships": inner}
        return {
            "id": id_,
            "name": id_,
            "relationships": list(rels),
            "containers": [container],
        }

    def instance(id_: str, of: str, *rels: Any) -> dict[str, Any]:
        return {"id": id_, "containerId": of, "relationships": list(rels)}

    node = {
        "id": "n",
        "name": "Node",
        "environment": "Live",
        "infrastructureNodes": [
            {"id": "fw", "name": "Firewall", "relationships": [_rel("r3", "i1")]}
        ],
        "containerInstances": [
            instance("i1", "ac", _rel("r4", "i2", "r1")),
            instance("i2", "bc"),
        ],
    }
    return {
        "model": {
            "softwareSystems": [
                system("a", _rel("r2", "b", "r1"), inner=[_rel("r1", "bc")]),
                system("b", inner=[]),
            ],
            "deploymentNodes": [node],
        },
        "views": views,
    }


def _view(elements: str, relationships: str, **extra: str) -> list[dict[str, Any]]:
    return [
        {
            "key": "V",
            "elements": [{"id": e} for e in elements.split()],
            "relationships": [{"id": r} for r in relationships.split()],
            **extra,
        }
    ]


def _edges(data: dict[str, Any]) -> set[tuple[str, str]]:
    workspace = parse_json(json.dumps(data))
    [view] = workspace.views
    drawn = {
        (e["source"], e["target"]) for e in build_view_graph(workspace, view)["edges"]
    }
    # And the same again after going out and coming back.
    again = parse_json(export_json(workspace))
    assert {
        (e["source"], e["target"])
        for e in build_view_graph(again, again.views[0])["edges"]
    } == drawn
    return drawn


def test_relationships_of_deployment_elements_are_read() -> None:
    views = _view("n fw i1 i2", "r3 r4", environment="Live")
    data = _structurizr(deploymentViews=views)
    assert _edges(data) == {("fw", "i1"), ("i1", "i2")}
    # The copy between the instances is derived, not kept as one of its own.
    assert [r.id for r in parse_json(json.dumps(data)).relationships] == [
        "r2",
        "r1",
        "r3",
    ]


@pytest.mark.parametrize(
    ("listed", "drawn"), [("r3", {("fw", "i1")}), ("r4", {("i1", "i2")})]
)
def test_a_deployment_view_draws_what_it_lists(
    listed: str, drawn: set[tuple[str, str]]
) -> None:
    views = _view("n fw i1 i2", listed, environment="Live")
    assert _edges(_structurizr(deploymentViews=views)) == drawn


def test_a_static_view_draws_what_it_lists() -> None:
    data = _structurizr(systemLandscapeViews=_view("a b", "r2"))
    assert _edges(data) == {("a", "b")}
    data["model"]["softwareSystems"][1]["relationships"] = [_rel("r9", "a")]
    assert _edges(data) == {("a", "b")}
    data["views"]["systemLandscapeViews"] = _view("a b", "r9")
    assert _edges(data) == {("b", "a")}


def test_deployment_relationships_are_written_where_structurizr_reads_them() -> None:
    views = _view("n fw i1 i2", "r3 r4", environment="Live")
    workspace = parse_json(json.dumps(_structurizr(deploymentViews=views)))
    model = json.loads(export_json(workspace))["workspace"]["model"]
    [node] = model["deploymentNodes"]
    assert node["infrastructureNodes"][0]["relationships"][0]["id"] == "r3"
    assert "relationships" not in model
