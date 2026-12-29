"""The whole-model index schema rules read (PP-279)."""

from __future__ import annotations

from pathlib import Path

from c4studio.languages.structurizr.dsl import parse_dsl, parse_dsl_file
from c4studio.lint.model import ELEMENT_KINDS, ModelIndex

SAMPLES = Path(__file__).resolve().parents[2] / "samples" / "structurizr"

DSL = """
workspace "W" {
    model {
        u = person "User" "Uses it" {
            properties {
                "team" "customers"
            }
        }
        s = softwareSystem "Shop" "Sells things" "Core" {
            web = container "Web" "Front end" "React" "Edge"
            api = container "API" "Back end" "Java" {
                c = component "Orders" "Takes orders" "Spring"
            }
        }
        x = element "Partner" "SaaS" "A partner" "Third Party"
        u -> web "Browses"
        web -> api "Calls" "HTTPS" "Encrypted" {
            properties {
                "fw.ruleId" "R-100"
            }
        }
        live = deploymentEnvironment "Live" {
            dc = deploymentNode "DC" "On premises" "Racks" {
                properties {
                    "net.cidr" "10.0.0.0/16"
                }
                fw = infrastructureNode "Firewall" "Perimeter" "Palo Alto" "Firewall" {
                    properties {
                        "fw.defaultPolicy" "deny"
                    }
                }
                vm = deploymentNode "VM" {
                    webInstance = containerInstance web "Blue"
                    shopInstance = softwareSystemInstance s
                }
                fw -> webInstance "Allows HTTPS"
            }
        }
    }
}
"""


def _index() -> ModelIndex:
    return ModelIndex(parse_dsl(DSL))


def test_every_kind_is_indexed_in_declaration_order() -> None:
    index = _index()
    assert [(e.id, e.kind) for e in index.elements] == [
        ("u", "person"),
        ("s", "softwareSystem"),
        ("web", "container"),
        ("api", "container"),
        ("c", "component"),
        ("x", "element"),
        ("dc", "deploymentNode"),
        ("fw", "infrastructureNode"),
        ("vm", "deploymentNode"),
        ("shopInstance", "softwareSystemInstance"),
        ("webInstance", "containerInstance"),
    ]
    assert {e.kind for e in index.elements} == set(ELEMENT_KINDS)


def test_properties_and_parents_are_kept() -> None:
    index = _index()
    assert index.by_id["u"].properties == {"team": "customers"}
    assert index.by_id["dc"].properties == {"net.cidr": "10.0.0.0/16"}
    assert index.by_id["fw"].properties == {"fw.defaultPolicy": "deny"}
    assert index.by_id["fw"].parent_id == "dc"
    assert index.by_id["c"].parent_id == "api"
    assert [a.id for a in index.ancestors("webInstance")] == ["vm", "dc"]
    assert [a.id for a in index.ancestors("c")] == ["api", "s"]


def test_written_tags_are_apart_from_implicit_ones() -> None:
    index = _index()
    fw = index.by_id["fw"]
    assert fw.tags == ("Firewall",)
    assert {"Element", "Infrastructure Node", "Firewall"} <= fw.all_tags
    assert index.by_id["x"].all_tags == {"Element", "Third Party"}


def test_an_instance_is_named_and_tagged_after_what_it_instantiates() -> None:
    """As upstream styles it: its own tags plus its element's (PP-268)."""
    instance = _index().by_id["webInstance"]
    assert instance.instance_of == "web"
    assert instance.name == "Web"
    assert instance.technology == "React"
    assert instance.environment == "Live"
    assert {"Container Instance", "Container", "Edge", "Blue"} <= instance.all_tags
    assert instance.tags == ("Blue",)


def test_relationships_are_indexed_both_ways_with_properties() -> None:
    index = _index()
    calls = next(r for r in index.outgoing("web") if r.description == "Calls")
    assert calls.destination_id == "api"
    assert calls.properties == {"fw.ruleId": "R-100"}
    assert {"Relationship", "Encrypted"} <= calls.all_tags
    assert not calls.derived
    assert [r.source_id for r in index.incoming("webInstance")] == ["fw"]


def test_written_relationships_are_not_derived() -> None:
    """Only relationships made from others (implied, or copied onto
    instances) are marked derived; everything written here is not."""
    index = _index()
    written = [r for r in index.relationships if not r.derived]
    assert {(r.source_id, r.destination_id) for r in written} >= {
        ("u", "web"),
        ("web", "api"),
        ("fw", "webInstance"),
    }


def test_the_network_sample_indexes_firewall_rules() -> None:
    index = ModelIndex(
        parse_dsl_file(SAMPLES / "features/network-security/workspace.dsl")
    )
    edge_fw = index.by_id["edgeFw"]
    assert edge_fw.kind == "infrastructureNode"
    assert edge_fw.properties["fw.defaultPolicy"] == "deny"
    rules = [r for r in index.outgoing("edgeFw") if not r.derived]
    assert rules
    assert all("fw.ruleId" in r.properties for r in rules)
    assert index.by_id["apiInstance"].kind == "containerInstance"
