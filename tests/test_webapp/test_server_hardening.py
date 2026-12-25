"""What the server refuses, forgets and survives (PP-347)."""

from __future__ import annotations

import json
import os
import sys
import threading
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

from c4studio.graph import react_flow
from c4studio.models import View, Workspace
from c4studio.sources import load_workspace
from c4studio.webapp import reload
from c4studio.webapp.hosts import allowed_hosts
from c4studio.webapp.server import create_app

WORKSPACE = """workspace {
    model {
        a = softwareSystem "A"
        b = softwareSystem "B"
        a -> b "uses"
    }
    views {
        systemLandscape "L" {
            include *
        }
    }
}
"""


@pytest.fixture
def source(tmp_path: Path) -> Path:
    path = tmp_path / "w.dsl"
    path.write_text(WORKSPACE, encoding="utf-8")
    return path


@pytest.fixture
def client(source: Path) -> TestClient:
    return TestClient(create_app(source.parent, source))


def _local(source: Path) -> TestClient:
    app = create_app(source.parent, source, hosts=allowed_hosts("127.0.0.1"))
    return TestClient(app, base_url="http://127.0.0.1:8090")


# --- who may ask ----------------------------------------------------------


@pytest.mark.parametrize("host", ["localhost:8090", "127.0.0.1:1", "[::1]:8090"])
def test_this_machines_names_are_answered(source: Path, host: str) -> None:
    headers = {"Host": host, "Origin": f"http://{host}"}
    assert _local(source).get("/api/status", headers=headers).status_code == 200


@pytest.mark.parametrize(
    "headers",
    [
        {"Host": "evil.example:8090"},
        {"Host": "localhost.evil.example"},
        {"Origin": "http://evil.example"},
        {"Origin": "null"},
        {"Host": ""},
    ],
)
def test_another_sites_name_is_refused(source: Path, headers: dict[str, str]) -> None:
    """A page that points its own name here reads and writes nothing."""
    client = _local(source)
    assert client.get("/api/source", headers=headers).status_code == 403
    body = {"path": "new.dsl", "content": "x", "fingerprint": None}
    assert client.put("/api/source", json=body, headers=headers).status_code == 403
    assert not source.with_name("new.dsl").exists()


def test_a_server_exposed_on_purpose_answers_any_name() -> None:
    assert allowed_hosts("0.0.0.0") is None
    assert allowed_hosts("studio.internal") is None
    assert "localhost" in (allowed_hosts("127.0.0.1") or ())


def test_viewer_mode_refuses_the_assistant(source: Path) -> None:
    app = create_app(source.parent, source, read_only=True, assistant=True)
    response = TestClient(app).post("/api/assistant/chat", json={"message": "hi"})
    assert response.status_code == 403


def test_a_locked_calm_file_is_not_offered_for_editing(
    client: TestClient, source: Path
) -> None:
    calm = {
        "nodes": [],
        "relationships": [],
        "metadata": {"c4studio.calm.readOnly": True},
    }
    source.with_name("c.json").write_text(json.dumps(calm), encoding="utf-8")
    assert client.get("/api/file?path=c.json").json()["editable"] is False


# --- what it forgets ------------------------------------------------------


def test_a_graph_computed_during_a_reload_is_not_kept(
    client: TestClient, source: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = react_flow.react_flow_graph
    computed, release = threading.Event(), threading.Event()

    def slow(workspace: Workspace, view: View, *args: Any) -> dict[str, Any]:
        data = real(workspace, view, *args)
        computed.set()
        assert release.wait(10)
        return data

    monkeypatch.setattr(react_flow, "react_flow_graph", slow)
    request = threading.Thread(target=client.get, args=("/api/views/L/graph",))
    request.start()
    assert computed.wait(10)
    monkeypatch.setattr(react_flow, "react_flow_graph", real)
    source.write_text(WORKSPACE.replace('"B"', '"Renamed"'), encoding="utf-8")
    assert client.get("/api/status").json()["generation"] == 1
    release.set()
    request.join()

    nodes = client.get("/api/views/L/graph").json()["nodes"]
    assert {node["data"]["label"] for node in nodes} == {"A", "Renamed"}


def test_a_view_key_with_colons_shows_its_new_layout(
    client: TestClient, source: Path
) -> None:
    view = {"key": "a::b", "includes": ["*"]}
    data = {
        "model": {"softwareSystems": [{"id": "1", "name": "S"}]},
        "views": {"systemLandscapeViews": [view]},
    }
    source.with_name("k.json").write_text(json.dumps(data), encoding="utf-8")
    assert client.post("/api/load", json={"path": "k.json"}).status_code == 200
    client.get("/api/views/a::b/graph")
    client.post("/api/views/a::b/layout", json={"positions": {"1": [70, 80]}})
    [node] = client.get("/api/views/a::b/graph").json()["nodes"]
    assert node["position"] == {"x": 70, "y": 80}


# --- what it survives -----------------------------------------------------


@pytest.mark.parametrize(
    "document",
    [
        {"views": {"L": {"a": [None, 2]}}},
        {"views": {"L": {"a": ["x", "y", 1, 2]}}},
        {"views": {"L": [1]}},
        {"edges": {"L": {"e": [["x", 1]]}}},
        {"labels": {"L": {"e": [{}, 1]}}},
        {"chrome": {"L": {"title": [None, None]}}},
        {"lineStyle": {"L": ["step"]}},
        {"routing": {"L": {"e": ["elk"]}}},
        {"sides": {"L": {"e": {"source": ["top"]}}}},
    ],
)
def test_a_layout_file_with_nonsense_in_it_costs_only_the_layout(
    client: TestClient, source: Path, document: dict[str, Any]
) -> None:
    source.with_name("w.layout.json").write_text(json.dumps(document), encoding="utf-8")
    assert client.post("/api/load", json={"path": "w.dsl"}).status_code == 200
    assert len(client.get("/api/views/L/graph").json()["nodes"]) == 2


def test_a_save_that_is_not_utf8_is_reported_not_raised(
    client: TestClient, source: Path
) -> None:
    source.write_bytes(WORKSPACE.replace('"A"', '"Café"').encode("latin-1"))
    first = client.get("/api/status")
    assert first.status_code == 200
    assert "utf-8" in first.json()["error"]


def test_a_change_within_one_tick_of_the_clock_is_seen(
    client: TestClient, source: Path
) -> None:
    before = source.stat().st_mtime_ns
    source.write_text(WORKSPACE.replace('"A"', '"Renamed"'), encoding="utf-8")
    os.utime(source, ns=(before, before))
    client.get("/api/status")
    assert "Renamed" in client.get("/api/workspace").text


def test_a_save_that_lands_during_a_reload_is_read_next(
    client: TestClient, source: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = load_workspace

    def overtaken(path: Path) -> Workspace:
        workspace = real(path)
        source.write_text(WORKSPACE.replace('"A"', '"Second"'), encoding="utf-8")
        return workspace

    monkeypatch.setattr(reload, "load_workspace", overtaken)
    source.write_text(WORKSPACE.replace('"A"', '"First one"'), encoding="utf-8")
    client.get("/api/status")
    monkeypatch.setattr(reload, "load_workspace", real)
    client.get("/api/status")
    assert "Second" in client.get("/api/workspace").text


@pytest.mark.skipif(sys.platform == "win32", reason="links need a privilege")
def test_a_workspace_that_is_a_link_to_elsewhere_opens(
    tmp_path: Path, source: Path
) -> None:
    folder = tmp_path / "served"
    folder.mkdir()
    link = folder / "w.dsl"
    link.symlink_to(source)
    client = TestClient(create_app(folder, link))
    assert client.get("/api/status").json()["path"] == "w.dsl"
    assert len(client.get("/api/views/L/graph").json()["nodes"]) == 2


def test_writing_below_a_file_is_a_400(client: TestClient) -> None:
    body = {"path": "w.dsl/x.dsl", "content": "x", "fingerprint": None}
    assert client.put("/api/source", json=body).status_code == 400
    client.put(
        "/api/source",
        json={"path": "spare.dsl", "content": "// x\n", "fingerprint": None},
    )
    move = {"path": "spare.dsl", "to": "other.layout.json"}
    assert client.post("/api/rename", json=move).status_code == 400
