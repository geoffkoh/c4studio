"""Relationships that end at a group (PP-289).

A c4studio extension: Structurizr's groups cannot be relationship ends,
but a FINOS CALM ecosystem, which becomes a group, can. The end is written
``group:<path>`` and drawn to the group's boundary.
"""

from __future__ import annotations

import json

from click.testing import CliRunner

from c4studio.cli.main import cli
from c4studio.graph.view_graph import build_view_graph
from c4studio.impact import analyse
from c4studio.languages.structurizr.json_writer import (
    export_json,
    unsupported_relationships,
)
from c4studio.lint import lint
from c4studio.models import (
    Person,
    Relationship,
    SoftwareSystem,
    View,
    ViewType,
    Workspace,
    endpoint_group,
    group_endpoint,
)


def _workspace() -> Workspace:
    ws = Workspace(name="Bank")
    ws.model.properties["structurizr.groupSeparator"] = "/"
    ws.model.people.append(Person(id="clerk", name="Clerk", group="Bank"))
    ws.model.software_systems += [
        SoftwareSystem(id="core", name="Core", group="Bank/Retail"),
        SoftwareSystem(id="cards", name="Cards", group="Bank/Retail"),
        SoftwareSystem(id="regulator", name="Regulator"),
    ]
    ws.model.relationships += [
        Relationship("regulator", group_endpoint("Bank/Retail"), "Audits", id="audits"),
        Relationship(group_endpoint("Bank"), "regulator", "Reports to", id="reports"),
        Relationship("core", group_endpoint("Bank/Retail"), "Belongs", id="own"),
        Relationship("clerk", "cards", "Uses", id="uses"),
    ]
    ws.views.system_landscape_views.append(
        View(type=ViewType.SYSTEM_LANDSCAPE, key="landscape", include_all=True)
    )
    return ws


def _edges(ws: Workspace, view: View) -> dict[str, tuple[str, str]]:
    graph = build_view_graph(ws, view)
    labels = {n["id"]: n["data"].get("groupPath") for n in graph["nodes"]}
    return {
        e["id"]: (
            labels.get(e["source"]) or e["source"],
            labels.get(e["target"]) or e["target"],
        )
        for e in graph["edges"]
    }


def test_endpoint_helpers() -> None:
    assert group_endpoint("Bank/Retail") == "group:Bank/Retail"
    assert endpoint_group("group:Bank/Retail") == "Bank/Retail"
    assert endpoint_group("core") is None


def test_edges_end_at_the_group_boundary() -> None:
    ws = _workspace()
    edges = _edges(ws, ws.views.system_landscape_views[0])
    assert edges["audits"] == ("regulator", "Bank/Retail")
    assert edges["reports"] == ("Bank", "regulator")
    # A member pointing at its own group draws nothing.
    assert "own" not in edges


def test_an_undrawn_group_lifts_to_the_enclosing_one() -> None:
    ws = _workspace()
    view = View(
        type=ViewType.SYSTEM_LANDSCAPE,
        key="no-retail",
        included_ids=["clerk", "regulator"],
    )
    edges = _edges(ws, view)
    assert edges["audits"] == ("regulator", "Bank")


def test_no_group_drawn_means_no_edge() -> None:
    ws = _workspace()
    view = View(type=ViewType.SYSTEM_LANDSCAPE, key="solo", included_ids=["regulator"])
    assert _edges(ws, view) == {}


def test_impact_reaches_the_group_members() -> None:
    result = analyse(_workspace(), "regulator", None)
    # Regulator audits Retail: it depends on what Retail holds.
    assert {h.id for h in result.dependencies} >= {"core", "cards"}
    # Bank reports to Regulator: everything in Bank is a dependent.
    assert {h.id for h in result.dependents} >= {"clerk", "core", "cards"}


def test_a_group_end_counts_for_lint() -> None:
    codes = {(d.code, d.element_id) for d in lint(_workspace())}
    assert ("orphan-element", "regulator") not in codes


def test_structurizr_json_leaves_group_ends_out() -> None:
    ws = _workspace()
    assert {r.id for r in unsupported_relationships(ws)} == {"audits", "reports", "own"}
    text = export_json(ws)
    assert "group:" not in text
    assert json.loads(text)


def test_export_says_what_it_left_out(tmp_path: object) -> None:
    calm = {
        "nodes": [
            {
                "unique-id": "eco",
                "node-type": "ecosystem",
                "name": "Eco",
                "description": "",
            },
            {"unique-id": "a", "node-type": "system", "name": "A", "description": ""},
            {"unique-id": "b", "node-type": "system", "name": "B", "description": ""},
        ],
        "relationships": [
            {
                "unique-id": "c",
                "relationship-type": {
                    "composed-of": {"container": "eco", "nodes": ["a"]}
                },
            },
            {
                "unique-id": "r",
                "relationship-type": {
                    "connects": {
                        "source": {"node": "b"},
                        "destination": {"node": "eco"},
                    }
                },
            },
        ],
    }
    path = tmp_path / "arch.json"  # type: ignore[operator]
    path.write_text(json.dumps(calm))
    result = CliRunner().invoke(cli, ["export", str(path)])
    assert result.exit_code == 0, result.output
    assert "relationship r (b -> group:Eco) ends at a group" in result.stderr
    assert "group:" not in result.stdout
