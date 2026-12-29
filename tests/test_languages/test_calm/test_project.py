"""CALM → workspace projection and created views (PP-288)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from c4studio.graph.view_graph import build_view_graph
from c4studio.languages.calm import CalmLoadError, project_calm
from c4studio.languages.calm.language import CALM
from c4studio.models import (
    Container,
    Location,
    SoftwareSystem,
    ViewType,
    Workspace,
)
from c4studio.sources import (
    WorkspaceLoadError,
    detect_language,
    load_workspace,
)

SAMPLES = Path(__file__).parents[3] / "samples" / "calm"
DOCIFY = Path(__file__).parents[2] / "fixtures" / "calm" / "recorded" / "docify"


def _architectures() -> list[Path]:
    return sorted(
        p for p in SAMPLES.parent.rglob("*.json") if detect_language(p) is CALM
    )


def _stem(path: Path) -> str:
    return (
        path.name.removesuffix(".json")
        .removesuffix(".architecture")
        .removesuffix(".arch")
    )


def _node(uid: str, node_type: str = "service", **extra: Any) -> dict[str, Any]:
    return {
        "unique-id": uid,
        "node-type": node_type,
        "name": uid.title(),
        "description": f"The {uid}",
        **extra,
    }


def _rel(uid: str, kind: str, **body: Any) -> dict[str, Any]:
    return {"unique-id": uid, "relationship-type": {kind: body}}


def _connects(uid: str, source: str, destination: str, **extra: Any) -> dict[str, Any]:
    return {
        **_rel(
            uid, "connects", source={"node": source}, destination={"node": destination}
        ),
        **extra,
    }


def _composed(uid: str, container: str, *nodes: str) -> dict[str, Any]:
    return _rel(uid, "composed-of", container=container, nodes=list(nodes))


def _project(doc: dict[str, Any]) -> Workspace:
    return project_calm(json.dumps(doc, indent=2), name="Test").workspace


def _codes(ws: Workspace) -> list[str]:
    return [d.code for d in ws.diagnostics]


# ---------------------------------------------------------------------------
# Against FINOS's own projection
# ---------------------------------------------------------------------------

_ELEMENT = re.compile(
    r"^\s*(?:Person|System|Container|Component)(?:Db)?(?:_Ext)?\((\w+),"
)
_REL = re.compile(r"^\s*Rel\((\w+), (\w+),")
_BOUNDARY = re.compile(r"_Boundary\((\w+),")


def _alias(element_id: str) -> str:
    """The alias ``calm docify`` gives an element in its Mermaid."""
    if element_id == "calm:architecture":
        return "__c4_implicit_system__"
    return re.sub(r"[^A-Za-z0-9_]", "_", element_id)


def _references() -> list[tuple[Path, str]]:
    return [
        (path, level)
        for path in _architectures()
        for level in ("context", "container", "component", "deployment")
        if (DOCIFY / f"{_stem(path)}.{level}.md").exists()
    ]


def test_there_are_references() -> None:
    assert len(_references()) >= 25


@pytest.mark.parametrize(
    ("path", "level"), _references(), ids=lambda v: v.name if isinstance(v, Path) else v
)
def test_views_draw_what_calm_docify_draws(path: Path, level: str) -> None:
    """Every element and relationship FINOS draws, c4studio draws.

    Two deliberate differences, both Structurizr's own rules (listed in
    docs/structurizr-parity.md):

    * a view also draws relationships between two of the elements it
      shows, where ``docify`` keeps only those touching the scope;
    * a component view is created only for a container with at least two
      components.
    """
    text = (DOCIFY / f"{_stem(path)}.{level}.md").read_text()
    lines = text.splitlines()
    elements = {m.group(1) for line in lines if (m := _ELEMENT.match(line))}
    relationships = {
        (m.group(1), m.group(2)) for line in lines if (m := _REL.match(line))
    }
    workspace = load_workspace(path)
    views = workspace.views.get_all_views()
    if level == "deployment":
        deployment = [v for v in views if v.type is ViewType.DEPLOYMENT]
        if not elements:
            # docify writes an empty diagram when nothing is deployed.
            assert deployment == []
            return
        [view] = deployment
        scope = None
    else:
        boundary = _BOUNDARY.search(text)
        first = next(m.group(1) for line in lines if (m := _ELEMENT.match(line)))
        scope = first if level == "context" else boundary.group(1) if boundary else None
        wanted = {
            "context": ViewType.SYSTEM_CONTEXT,
            "container": ViewType.CONTAINER,
            "component": ViewType.COMPONENT,
        }[level]
        matching = [
            v for v in views if v.type is wanted and _alias(v.element_id) == scope
        ]
        if not matching and level == "context":
            # One system: the landscape is its context view.
            matching = [v for v in views if v.type is ViewType.SYSTEM_LANDSCAPE]
        if not matching and level == "component":
            container = workspace.model.find_element(
                next(
                    c.id
                    for s in workspace.software_systems
                    for c in s.containers
                    if _alias(c.id) == scope
                )
            )
            assert isinstance(container, Container)
            assert len(container.components) < 2
            return
        [view] = matching
    graph = build_view_graph(workspace, view)
    deployment_nodes = {n.id for n in _all_deployment_nodes(workspace)}

    def base(element_id: str) -> str:
        return _alias(element_id.split("@")[0])

    ours_elements = {
        base(n["id"]) for n in graph["nodes"] if n["id"] not in deployment_nodes
    }
    ours = {(base(e["source"]), base(e["target"])) for e in graph["edges"]}
    assert relationships <= ours
    assert elements - {scope} == ours_elements - {scope}
    inside = _inside(workspace, scope, level)
    for source, target in ours - relationships:
        assert source not in inside and target not in inside, (source, target)


def _all_deployment_nodes(workspace: Workspace) -> list[Any]:
    found: list[Any] = []
    stack = list(workspace.model.deployment_nodes)
    while stack:
        node = stack.pop()
        found.append(node)
        stack.extend(node.children)
    return found


def _inside(workspace: Workspace, scope: str | None, level: str) -> set[str]:
    """The scope, and what a view of it draws inside its boundary."""
    if scope is None:
        return set()
    inside = {scope}
    for system in workspace.software_systems:
        if level == "container" and _alias(system.id) == scope:
            inside |= {_alias(c.id) for c in system.containers}
        for container in system.containers:
            if level == "component" and _alias(container.id) == scope:
                inside |= {_alias(c.id) for c in container.components}
    return inside


@pytest.mark.parametrize("path", _architectures(), ids=lambda p: p.name)
def test_every_created_view_draws_something(path: Path) -> None:
    """A view that builds but draws nothing would pass every other check;
    and CI's Python job has no Node, so rendering cannot catch it."""
    workspace = load_workspace(path)
    assert workspace.views.get_all_views()
    for view in workspace.views.get_all_views():
        assert build_view_graph(workspace, view)["nodes"], view.key


@pytest.mark.parametrize("path", _architectures(), ids=lambda p: p.name)
def test_samples_project_without_errors(path: Path) -> None:
    workspace = load_workspace(path)
    assert all(d.severity.value == "warning" for d in workspace.diagnostics)


# ---------------------------------------------------------------------------
# Structure
# ---------------------------------------------------------------------------


def test_kinds_hierarchy_and_implicit_system() -> None:
    ws = _project(
        {
            "metadata": {"name": "Payments"},
            "nodes": [
                _node("user", "actor"),
                _node("bank", "system"),
                _node("api"),
                _node("db", "database"),
                _node("lonely"),
            ],
            "relationships": [_composed("c", "bank", "api", "db")],
        }
    )
    assert ws.name == "Payments"
    assert [p.id for p in ws.people] == ["user"]
    systems = {s.id: s for s in ws.software_systems}
    assert [c.id for c in systems["bank"].containers] == ["api", "db"]
    implicit = systems["calm:architecture"]
    assert implicit.name == "Payments"
    assert [c.id for c in implicit.containers] == ["lonely"]
    assert ws.model.properties["structurizr.groupSeparator"] == "/"


def test_demotion_and_unmapped_types() -> None:
    ws = _project(
        {
            "nodes": [
                _node("outer", "system"),
                _node("inner", "system"),
                _node("custom", "acme:widget"),
                _node("part", "acme:part"),
            ],
            "relationships": [
                _composed("c1", "outer", "inner"),
                _composed("c2", "custom", "part"),
            ],
        }
    )
    systems = {s.id: s for s in ws.software_systems}
    # A system inside a system is shown as a container.
    assert [c.id for c in systems["outer"].containers] == ["inner"]
    # An unmapped type is a system, and one level below its parent.
    assert [c.id for c in systems["custom"].containers] == ["part"]
    assert systems["custom"].tags == ["CALM:acme:widget"]


def test_components_and_what_c4_cannot_nest() -> None:
    ws = _project(
        {
            "nodes": [
                _node("sys", "system"),
                _node("app"),
                _node("module"),
                _node("sub"),
                _node("person", "actor"),
            ],
            "relationships": [
                _composed("c1", "sys", "app"),
                _composed("c2", "app", "module"),
                _composed("c3", "module", "sub"),
                _composed("c4", "app", "person"),
            ],
        }
    )
    app = ws.model.find_element("app")
    assert isinstance(app, Container)
    assert [c.id for c in app.components] == ["module", "sub"]
    sub = ws.model.find_element("sub")
    assert sub is not None and sub.properties["calm.composed-in"] == "module"
    assert [p.id for p in ws.people] == ["person"]
    assert "calm:inside-component" in _codes(ws)
    assert "calm:person-inside" in _codes(ws)


def test_composition_conflicts_are_reported() -> None:
    ws = _project(
        {
            "nodes": [_node("a", "system"), _node("b", "system"), _node("x")],
            "relationships": [
                _composed("c1", "a", "x"),
                _composed("c2", "b", "x"),
                _composed("c3", "x", "a"),
            ],
        }
    )
    systems = {s.id: s for s in ws.software_systems}
    assert [c.id for c in systems["a"].containers] == ["x"]
    assert _codes(ws).count("calm:conflict") == 1
    assert _codes(ws).count("calm:composed-of-cycle") == 1


def test_ecosystems_become_groups_and_mark_what_is_outside() -> None:
    ws = _project(
        {
            "nodes": [
                _node("bank", "ecosystem"),
                _node("retail", "ecosystem"),
                _node("core", "system"),
                _node("partner", "system"),
                _node("clerk", "actor"),
            ],
            "relationships": [
                _composed("c1", "bank", "retail", "clerk"),
                _composed("c2", "retail", "core"),
                _connects("r", "core", "bank"),
            ],
        }
    )
    systems = {s.id: s for s in ws.software_systems}
    assert systems["core"].group == "Bank/Retail"
    assert systems["core"].location is not Location.EXTERNAL
    assert systems["partner"].location is Location.EXTERNAL
    assert ws.people[0].group == "Bank"
    # A relationship to an ecosystem ends at its group (PP-289).
    [rel] = [r for r in ws.relationships if r.id == "r"]
    assert (rel.source_id, rel.destination_id) == ("core", "group:Bank")
    assert _codes(ws) == []


def test_a_relationship_to_an_empty_ecosystem_is_reported() -> None:
    ws = _project(
        {
            "nodes": [_node("eco", "ecosystem"), _node("a", "system")],
            "relationships": [_connects("r", "a", "eco")],
        }
    )
    assert [r.id for r in ws.relationships] == []
    assert _codes(ws) == ["calm:not-drawn"]


# ---------------------------------------------------------------------------
# Relationships, carried data
# ---------------------------------------------------------------------------


def test_relationships_ids_technology_and_implied() -> None:
    ws = _project(
        {
            "nodes": [
                _node("user", "actor"),
                _node("sys", "system"),
                _node("web", "webclient"),
                _node("api", metadata={"technology": "Python"}),
            ],
            "relationships": [
                _composed("c", "sys", "web", "api"),
                _rel("uses", "interacts", actor="user", nodes=["web", "api"]),
                _connects("call", "web", "api", protocol="HTTPS"),
                _connects(
                    "meta",
                    "api",
                    "web",
                    metadata=[{"technology": "gRPC"}, {"owner": "x"}],
                ),
            ],
        }
    )
    by_id = {r.id: r for r in ws.relationships if r.id}
    assert set(by_id) >= {"uses/web", "uses/api", "call", "meta"}
    assert by_id["call"].technology == "HTTPS"
    assert by_id["meta"].technology == "gRPC"
    assert by_id["meta"].properties["calm.metadata.owner"] == "x"
    assert by_id["uses/web"].properties["calm.relationship-type"] == "interacts"
    api = ws.model.find_element("api")
    assert api is not None and api.technology == "Python"  # type: ignore[union-attr]
    # Implied: the user uses the system, so context views show it.
    assert ("user", "sys") in {
        (r.source_id, r.destination_id) for r in ws.relationships
    }


def test_controls_in_three_forms() -> None:
    control = {
        "description": "Encrypt",
        "requirements": [
            {
                "requirement-url": "https://example.com/enc.json",
                "config": {"algorithm": "AES", "bits": 256, "nested": {"on": True}},
            }
        ],
    }
    ws = _project(
        {
            "nodes": [_node("db", "database", controls={"enc.at-rest": control})],
            "controls": {"audit": {"description": "Audit", "requirements": []}},
        }
    )
    db = ws.model.find_element("db")
    assert db is not None
    assert "CALM:control:enc.at-rest" in db.tags
    [perspective] = db.perspectives
    assert (perspective.name, perspective.value) == (
        "enc.at-rest",
        "https://example.com/enc.json",
    )
    props = db.properties
    assert (
        props["calm.control.enc%2Eat-rest.requirement-url"]
        == "https://example.com/enc.json"
    )
    assert props["calm.control.enc%2Eat-rest.config.bits"] == "256"
    assert props["calm.control.enc%2Eat-rest.config.nested.on"] == "true"
    assert ws.properties["calm.control.audit.description"] == "Audit"


def test_interfaces_and_details_are_properties() -> None:
    ws = _project(
        {
            "nodes": [
                _node(
                    "api",
                    interfaces=[{"unique-id": "http", "host": "h", "port": 443}],
                    details={"detailed-architecture": "api.json"},
                )
            ]
        }
    )
    api = ws.model.find_element("api")
    assert api is not None
    assert api.properties["calm.interface.http.port"] == "443"
    assert api.properties["calm.detailed-architecture"] == "api.json"
    assert api.properties["calm.node-type"] == "service"


def test_document_metadata_reaches_workspace_properties() -> None:
    ws = _project(
        {
            "$schema": "https://calm.finos.org/release/1.2/meta/calm.json",
            "metadata": {"c4studio.layout.engine": "elk", "owner": "team"},
            "adrs": ["https://example.com/adr/1"],
        }
    )
    assert ws.properties["c4studio.layout.engine"] == "elk"
    assert ws.properties["owner"] == "team"
    assert ws.properties["calm.adr.0"] == "https://example.com/adr/1"
    assert ws.properties["calm.version"] == "1.2"


def test_options_are_reported() -> None:
    ws = _project(
        {"relationships": [{"unique-id": "o", "relationship-type": {"options": []}}]}
    )
    assert _codes(ws) == ["calm:options"]


# ---------------------------------------------------------------------------
# Deployment
# ---------------------------------------------------------------------------


def test_deployment_hosts_instances_and_infrastructure() -> None:
    ws = _project(
        {
            "metadata": {"environment": "Production"},
            "nodes": [
                _node("cluster", "network"),
                _node("vm", "system"),
                _node("lb", "network"),
                _node("api"),
                _node("user", "actor"),
            ],
            "relationships": [
                _rel(
                    "d1", "deployed-in", container="cluster", nodes=["lb", "api", "vm"]
                ),
                _rel("d2", "deployed-in", container="vm", nodes=["user"]),
                _connects("route", "lb", "api"),
            ],
        }
    )
    assert ws.model.deployment_environments == ["Production"]
    [cluster] = ws.model.deployment_nodes
    assert cluster.id == "cluster"
    assert [i.id for i in cluster.infrastructure_nodes] == ["lb"]
    assert [i.id for i in cluster.container_instances] == ["api@cluster"]
    [vm] = cluster.children
    assert vm.id == "deploy:vm"
    assert ("lb", "api@cluster") in {
        (r.source_id, r.destination_id) for r in ws.relationships
    }
    assert "calm:not-deployable" in _codes(ws)
    [view] = ws.views.deployment_views
    assert view.environment == "Production"
    graph = build_view_graph(ws, view)
    assert ("lb", "api@cluster") in {(e["source"], e["target"]) for e in graph["edges"]}


def test_no_deployment_view_without_deployment() -> None:
    ws = _project({"nodes": [_node("api")]})
    assert ws.views.deployment_views == []


# ---------------------------------------------------------------------------
# Views
# ---------------------------------------------------------------------------


def test_created_views() -> None:
    ws = _project(
        {
            "nodes": [
                _node("a", "system"),
                _node("b", "system"),
                _node("app"),
                _node("m1"),
                _node("m2"),
                _node("solo"),
                _node("m3"),
            ],
            "relationships": [
                _composed("c1", "a", "app", "solo"),
                _composed("c2", "app", "m1", "m2"),
                _composed("c3", "solo", "m3"),
                _connects("r", "a", "b"),
            ],
        }
    )
    keys = [(v.type.value, v.key) for v in ws.views.get_all_views()]
    assert keys == [
        ("systemLandscape", "landscape"),
        ("systemContext", "context-a"),
        ("systemContext", "context-b"),
        ("container", "containers-a"),
        ("component", "components-app"),
    ]


def test_one_system_has_no_separate_context_view() -> None:
    ws = _project({"nodes": [_node("api")]})
    assert [v.key for v in ws.views.get_all_views()] == [
        "landscape",
        "containers-architecture",
    ]


@pytest.mark.parametrize("hostile", ["../../etc/passwd", "a b/c", "", "..", "ünï"])
def test_view_keys_are_safe_for_files_and_urls(hostile: str) -> None:
    ws = _project(
        {
            "nodes": [
                _node(hostile or "x", "system"),
                _node("other", "system"),
                _node("svc"),
            ],
            "relationships": [_composed("c", hostile or "x", "svc")],
            "flows": [
                {
                    "unique-id": hostile or "f",
                    "name": "F",
                    "description": "",
                    "transitions": [],
                }
            ],
        }
    )
    keys = [v.key for v in ws.views.get_all_views()]
    assert len(keys) == len(set(keys))
    assert all(re.fullmatch(r"[A-Za-z0-9_-]+", k) for k in keys), keys


def test_flows_become_dynamic_views() -> None:
    ws = _project(
        {
            "nodes": [
                _node("user", "actor"),
                _node("web"),
                _node("api"),
                _node("db", "database"),
            ],
            "relationships": [
                _rel("uses", "interacts", actor="user", nodes=["web"]),
                _connects("call", "web", "api"),
                _connects("q1", "api", "db"),
                _rel("hold", "composed-of", container="api", nodes=["db"]),
            ],
            "flows": [
                {
                    "unique-id": "login",
                    "name": "Log in",
                    "description": "Signing in",
                    "controls": {"audit": {"description": "", "requirements": []}},
                    "transitions": [
                        {"relationship-unique-id": "uses", "sequence-number": 1},
                        {
                            "relationship-unique-id": "call",
                            "sequence-number": 2,
                            "description": "Ask",
                        },
                        {"relationship-unique-id": "q1", "sequence-number": 2},
                        {
                            "relationship-unique-id": "call",
                            "sequence-number": 3,
                            "direction": "destination-to-source",
                        },
                        {"relationship-unique-id": "hold", "sequence-number": 4},
                    ],
                }
            ],
        }
    )
    [view] = ws.views.dynamic_views
    assert (view.key, view.title, view.description) == (
        "flow-login",
        "Log in",
        "Signing in",
    )
    steps = [(s.id, s.order, s.response) for s in view.relationship_views]
    assert steps == [
        ("uses", "1", None),
        ("call", "2", None),
        ("q1", "2", None),
        ("api__web", "3", True),
    ]
    assert _codes(ws) == ["calm:flow-step"]
    assert view.properties["calm.control.audit"] == "true"
    graph = build_view_graph(ws, view)
    assert len(graph["edges"]) == 4


# ---------------------------------------------------------------------------
# Loading
# ---------------------------------------------------------------------------


def test_a_document_with_errors_does_not_load(tmp_path: Path) -> None:
    path = tmp_path / "arch.json"
    path.write_text(
        json.dumps({"nodes": [_node("a")], "relationships": [_connects("r", "a", "b")]})
    )
    with pytest.raises(WorkspaceLoadError, match="unknown node 'b'"):
        load_workspace(path)
    with pytest.raises(CalmLoadError) as caught:
        project_calm(path.read_text(), path=path)
    assert caught.value.diagnostics[0].code == "calm:unknown-node"


def test_name_falls_back_to_the_file_stem(tmp_path: Path) -> None:
    path = tmp_path / "trading.architecture.json"
    path.write_text(json.dumps({"nodes": [_node("a")]}))
    workspace = load_workspace(path)
    assert workspace.name == "trading"
    assert isinstance(workspace.software_systems[0], SoftwareSystem)


def test_a_made_up_id_that_clashes_stops_loading() -> None:
    doc = {
        "nodes": [_node("api"), _node("calm:architecture", "system")],
    }
    with pytest.raises(CalmLoadError, match="id-collision|used twice"):
        project_calm(json.dumps(doc), name="T")
