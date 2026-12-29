"""``c4 export --format calm`` (PP-291).

Round trips compare meaning, not bytes: every element comes back as the
same kind under the same id, and every written relationship comes back
between the same ends.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest

from c4studio.languages.calm import project_calm
from c4studio.languages.calm.reader import read_calm
from c4studio.languages.calm.writer import (
    CALM_SCHEMA,
    CalmExportError,
    export_calm,
)
from c4studio.languages.shared.implied import apply_implied_relationships
from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.models import (
    Component,
    Container,
    Person,
    Relationship,
    SoftwareSystem,
    Workspace,
    endpoint_group,
    group_endpoint,
)
from c4studio.sources import load_workspace

SAMPLES = Path(__file__).parents[3] / "samples" / "structurizr"
ROUND_TRIP = [
    "start-here/internet-banking/workspace.dsl",
    "complete/hedge-fund/workspace.dsl",
    "features/full-dsl-tour/workspace.dsl",
    "rendering-checks/deployment-flow/workspace.dsl",
    "start-here/saas-monitoring/workspace.dsl",
]


def _static(ws: Workspace) -> dict[str, str]:
    kinds: dict[str, str] = {}
    for person in ws.people:
        kinds[person.id] = "person"
    for system in ws.software_systems:
        kinds[system.id] = "software-system"
        for container in system.containers:
            kinds[container.id] = "container"
            for component in container.components:
                kinds[component.id] = "component"
    return kinds


def _written(ws: Workspace) -> set[tuple[str, str]]:
    """Explicit relationships between static elements, as end pairs."""
    static = _static(ws)
    return {
        (r.source_id, r.destination_id)
        for r in ws.relationships
        if not r.linked_relationship_id
        and r.source_id in static
        and r.destination_id in static
    }


@pytest.mark.parametrize("sample", ROUND_TRIP)
def test_round_trip_keeps_the_model(sample: str) -> None:
    original = load_workspace(SAMPLES / sample)
    exported = export_calm(original)
    text = exported.to_json()

    read = read_calm(text)
    assert read.diagnostics == [], [str(d) for d in read.diagnostics]
    projection = project_calm(text, name="round-trip")
    back = projection.workspace

    # The implicit system holds containers with no system; there are none.
    assert "calm:architecture" not in _static(back)
    original_kinds = _static(original)
    assert {i: _static(back).get(i) for i in original_kinds} == original_kinds
    back_pairs = {(r.source_id, r.destination_id) for r in back.relationships}
    assert _written(original) <= back_pairs
    assert not [d for d in back.diagnostics if d.code == "calm:not-drawn"]


@pytest.mark.parametrize("sample", ROUND_TRIP)
def test_deployment_comes_back_as_deployment_nodes(sample: str) -> None:
    original = load_workspace(SAMPLES / sample)
    if not original.deployment_nodes:
        pytest.skip("no deployment")
    environment = original.deployment_nodes[0].environment
    back = project_calm(export_calm(original).to_json(), name="x").workspace

    def names(ws: Workspace, env: str | None) -> set[str]:
        found: set[str] = set()
        stack = [n for n in ws.deployment_nodes if env is None or n.environment == env]
        while stack:
            node = stack.pop()
            found.add(node.id)
            found.update(i.id for i in node.infrastructure_nodes)
            stack.extend(node.children)
        return found

    assert names(original, environment) == names(back, None)


DSL = """
workspace "Shop" "Sells things" {
    model {
        customer = person "Customer"
        shop = softwareSystem "Shop" {
            web = container "Web" "" "React" "Browser"
            api = container "API" "Serves" "Python" {
                orders = component "Orders" "" "FastAPI"
            }
            db = container "DB" "" "Postgres" "Database"
            cache = container "Cache" {
                properties {
                    "calm.node-type" "data-asset"
                    "owner" "team-a"
                }
            }
            queue = container "Queue" "" "" "CALM:messagebus"
        }
        customer -> web "Uses"
        web -> api "Calls" "HTTPS"
        orders -> db "Reads"

        live = deploymentEnvironment "Live" {
            deploymentNode "Cloud" {
                lb = infrastructureNode "LB"
                deploymentNode "Pod" {
                    pod = containerInstance api
                }
            }
        }
        test = deploymentEnvironment "Test" {
            deploymentNode "Laptop" {
                containerInstance api
            }
        }
    }
    views {
        dynamic shop "Order" "Placing an order" {
            customer -> web "Opens"
            web -> api "Submits"
            api -> web "Confirms"
        }
        styles {
            element "Browser" {
                shape WebBrowser
            }
            element "Database" {
                shape Cylinder
            }
        }
    }
}
"""


@pytest.fixture()
def shop() -> Workspace:
    return parse_dsl(DSL)


def _nodes(document: dict[str, Any]) -> dict[str, dict[str, Any]]:
    return {n["unique-id"]: n for n in document["nodes"]}


def test_node_types_property_then_tag_then_shape(shop: Workspace) -> None:
    nodes = _nodes(export_calm(shop, environment="Live").document)
    by_name = {n["name"]: n["node-type"] for n in nodes.values()}
    assert by_name["Customer"] == "actor"
    assert by_name["Shop"] == "system"
    assert by_name["Web"] == "webclient"
    assert by_name["DB"] == "database"
    assert by_name["API"] == "service"
    assert by_name["Orders"] == "service"
    assert by_name["Cache"] == "data-asset"
    assert by_name["Queue"] == "messagebus"


def test_metadata_carries_technology_and_plain_properties(shop: Workspace) -> None:
    nodes = _nodes(export_calm(shop, environment="Live").document)
    cache = next(n for n in nodes.values() if n["name"] == "Cache")
    assert cache["metadata"] == {"owner": "team-a"}
    api = next(n for n in nodes.values() if n["name"] == "API")
    assert api["metadata"] == {"technology": "Python"}
    # The CALM CLI refuses empty strings: a missing description is the name.
    assert api["description"] == "Serves"
    web = next(n for n in nodes.values() if n["name"] == "Web")
    assert web["description"] == "Web"


def test_relationship_kinds_and_technology(shop: Workspace) -> None:
    document = export_calm(shop, environment="Live").document
    kinds = [r["relationship-type"] for r in document["relationships"]]
    assert {"interacts": {"actor": "customer", "nodes": ["web"]}} in kinds
    calls = next(
        r
        for r in document["relationships"]
        if r["relationship-type"].get("connects", {}).get("source") == {"node": "web"}
    )
    assert calls["metadata"] == {"technology": "HTTPS"}
    assert calls["description"] == "Calls"
    composed = [k["composed-of"] for k in kinds if "composed-of" in k]
    assert {"container": "api", "nodes": ["orders"]} in composed


def test_implied_relationships_are_left_out(shop: Workspace) -> None:
    apply_implied_relationships(shop)
    assert any(r.linked_relationship_id for r in shop.relationships)
    document = export_calm(shop, environment="Live").document
    ends = [
        (k["connects"]["source"]["node"], k["connects"]["destination"]["node"])
        for r in document["relationships"]
        if "connects" in (k := r["relationship-type"])
    ]
    assert ("api", "db") not in ends
    assert ("orders", "db") in ends


def test_one_environment_with_a_warning(shop: Workspace) -> None:
    result = export_calm(shop)
    (warning,) = [d for d in result.diagnostics if d.code == "calm-export:environment"]
    assert "'Live'" in warning.message and "'Test'" in warning.message
    names = {n["name"] for n in _nodes(result.document).values()}
    assert "Laptop" not in names
    assert {"Cloud", "Pod", "LB"} <= names

    test = export_calm(shop, environment="Test")
    assert not test.diagnostics
    assert "Laptop" in {n["name"] for n in _nodes(test.document).values()}

    with pytest.raises(CalmExportError, match="Staging"):
        export_calm(shop, environment="Staging")


def test_deployment_is_networks_and_deployed_in(shop: Workspace) -> None:
    document = export_calm(shop, environment="Live").document
    nodes = _nodes(document)
    types = {n["name"]: n["node-type"] for n in nodes.values()}
    assert types["Cloud"] == types["Pod"] == types["LB"] == "network"
    deployed = {
        k["deployed-in"]["container"]: k["deployed-in"]["nodes"]
        for r in document["relationships"]
        if "deployed-in" in (k := r["relationship-type"])
    }
    by_name = {n["name"]: i for i, n in nodes.items()}
    assert sorted(deployed[by_name["Cloud"]]) == sorted([by_name["LB"], by_name["Pod"]])
    assert deployed[by_name["Pod"]] == ["api"]


def test_dynamic_views_become_flows(shop: Workspace) -> None:
    document = export_calm(shop, environment="Live").document
    (flow,) = document["flows"]
    (view,) = shop.views.dynamic_views
    assert flow["unique-id"] == view.key == "Order"
    assert flow["name"] == view.title == "Placing an order"
    relationships = {r["unique-id"]: r for r in document["relationships"]}
    steps = flow["transitions"]
    assert [s["sequence-number"] for s in steps] == [1, 2, 3]
    assert [s["description"] for s in steps] == ["Opens", "Submits", "Confirms"]
    # The reply runs against the relationship it rides on.
    assert steps[1]["relationship-unique-id"] == steps[2]["relationship-unique-id"]
    assert "direction" not in steps[1]
    assert steps[2]["direction"] == "destination-to-source"
    assert relationships[steps[0]["relationship-unique-id"]]["relationship-type"] == {
        "interacts": {"actor": "customer", "nodes": ["web"]}
    }


def test_a_step_with_no_relationship_is_reported(shop: Workspace) -> None:
    from c4studio.models import RelationshipView

    (view,) = shop.views.dynamic_views
    view.relationship_views.append(RelationshipView(id="customer__db", order="4"))
    result = export_calm(shop, environment="Live")
    (warning,) = [d for d in result.diagnostics if d.code == "calm-export:flow-step"]
    assert "customer__db" in warning.message
    assert len(result.document["flows"][0]["transitions"]) == 3


def test_group_ends_are_reported_and_left_out() -> None:
    ws = Workspace(name="g")
    ws.model.people.append(Person(id="p", name="P"))
    ws.model.software_systems.append(SoftwareSystem(id="s", name="S", group="Ops"))
    ws.model.relationships.append(
        Relationship(source_id="p", destination_id=group_endpoint("Ops"), id="r1")
    )
    result = export_calm(ws)
    assert result.document["relationships"] == []
    (warning,) = result.diagnostics
    assert warning.code == "calm-export:group-endpoint"
    assert endpoint_group(group_endpoint("Ops")) == "Ops"


def test_ids_never_clash() -> None:
    """A relationship id equal to an element id gets a suffix."""
    ws = Workspace(name="ids")
    system = SoftwareSystem(id="a", name="A")
    system.containers.append(
        Container(id="b", name="B", components=[Component(id="c", name="C")])
    )
    ws.model.software_systems.append(system)
    ws.model.relationships.append(
        Relationship(source_id="b", destination_id="a", id="c")
    )
    document = export_calm(ws).document
    ids = [n["unique-id"] for n in document["nodes"]] + [
        r["unique-id"] for r in document["relationships"]
    ]
    assert len(ids) == len(set(ids))
    assert read_calm(json.dumps(document)).diagnostics == []


def test_the_document_header() -> None:
    document = export_calm(parse_dsl(DSL), environment="Live").document
    assert document["$schema"] == CALM_SCHEMA
    assert document["metadata"] == {"name": "Shop", "description": "Sells things"}
    assert list(document)[:3] == ["$schema", "metadata", "nodes"]


@pytest.mark.skipif(
    shutil.which("calm") is None, reason="the CALM CLI is not installed"
)
@pytest.mark.parametrize("sample", ROUND_TRIP)
def test_the_calm_cli_accepts_the_export(sample: str, tmp_path: Path) -> None:
    import subprocess

    target = tmp_path / "arch.json"
    target.write_text(export_calm(load_workspace(SAMPLES / sample)).to_json())
    completed = subprocess.run(
        ["calm", "validate", "-a", str(target), "-f", "json"],
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    report = json.loads(completed.stdout)
    assert report["hasErrors"] is False, completed.stdout


def test_a_shape_of_our_own_can_say_the_node_type() -> None:
    workspace = parse_dsl(
        DSL.replace(
            "shape Cylinder",
            'shape Folder\nproperties {\n"c4studio.shape" "Document"\n}',
        )
    )
    nodes = _nodes(export_calm(workspace, environment="Live").document)
    by_name = {n["name"]: n["node-type"] for n in nodes.values()}
    assert by_name["DB"] == "data-asset"
