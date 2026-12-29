"""The network-security sample stays a working answer (PP-269).

``samples/structurizr/features/network-security/workspace.dsl`` is the reference for putting firewall
rules and proxy routes on a deployment diagram: a one-line summary on the
edge label, allow/deny, route and exposure as perspectives, and the full
record as namespaced ``fw.*`` / ``proxy.*`` / ``net.*`` properties. It is
documentation that runs, so its contract is pinned here.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from c4studio.graph.view_graph import build_view_graph, perspectives_by_element
from c4studio.languages.structurizr.dsl import parse_dsl_file
from c4studio.models import Relationship, View, Workspace

SAMPLE = (
    Path(__file__).parent.parent.parent
    / "samples"
    / "structurizr"
    / "features/network-security/workspace.dsl"
)


@pytest.fixture(scope="module")
def workspace() -> Workspace:
    return parse_dsl_file(SAMPLE)


@pytest.fixture(scope="module")
def network(workspace: Workspace) -> View:
    return next(v for v in workspace.views if v.key == "ProductionNetwork")


@pytest.fixture(scope="module")
def graph(workspace: Workspace, network: View) -> dict[str, Any]:
    return dict(build_view_graph(workspace, network))


def _rules(workspace: Workspace) -> list[Relationship]:
    return [r for r in workspace.relationships if "Firewall rule" in r.tags]


def test_the_sample_parses_without_a_single_warning(workspace: Workspace) -> None:
    assert workspace.diagnostics == []


def test_every_firewall_and_proxy_is_drawn(graph: dict[str, Any]) -> None:
    """The DMZ holds only infrastructure; it must still draw (PP-266)."""
    ids = {n["id"] for n in graph["nodes"]}
    assert {"dmz", "edgeFw", "revProxy", "egressProxy", "coreFw"} <= ids
    assert "paymentsInstance" in ids


def test_no_edge_skips_the_firewalls(graph: dict[str, Any]) -> None:
    """The replicated container relationships are excluded (PP-267)."""
    pairs = {(e["source"], e["target"]) for e in graph["edges"]}
    for direct in [
        ("portalInstance", "apiInstance"),
        ("apiInstance", "dbInstance"),
        ("apiInstance", "storeInstance"),
        ("workerInstance", "dbInstance"),
        ("workerInstance", "paymentsInstance"),
    ]:
        assert direct not in pairs
    assert ("edgeFw", "revProxy") in pairs
    assert ("coreFw", "apiInstance") in pairs


def test_every_rule_carries_the_full_record(workspace: Workspace) -> None:
    rules = _rules(workspace)
    assert len(rules) == 7
    for rule in rules:
        for key in ("fw.ruleId", "fw.action", "fw.source", "fw.destination"):
            assert key in rule.properties, (rule.description, key)
        # The rule id leads the label, so it is readable without clicking.
        assert rule.description.startswith(rule.properties["fw.ruleId"])


def test_every_rule_is_on_the_firewall_perspective(workspace: Workspace) -> None:
    for rule in _rules(workspace):
        values = {p.name: p.value for p in rule.perspectives}
        assert values.get("Firewall") == rule.properties["fw.action"]


def test_deny_rules_are_tagged_to_draw_differently(workspace: Workspace) -> None:
    denied = [r for r in _rules(workspace) if r.properties["fw.action"] == "deny"]
    assert denied and all("Denied" in r.tags for r in denied)


def test_property_keys_are_namespaced(workspace: Workspace) -> None:
    for rel in workspace.relationships:
        for key in rel.properties:
            assert key.split(".")[0] in {"fw", "proxy", "net"}, key


def test_perspectives_sit_where_they_badge(workspace: Workspace) -> None:
    """Exposure is about elements; Firewall and Proxy about flows."""
    on_elements = {
        p.name for items in perspectives_by_element(workspace).values() for p in items
    }
    on_relationships = {
        p.name for rel in workspace.relationships for p in rel.perspectives
    }
    assert on_elements == {"Exposure"}
    assert on_relationships == {"Firewall", "Proxy"}
