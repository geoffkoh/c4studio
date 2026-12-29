"""The Studio's API over files of more than one format (PP-286)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from c4studio.webapp.server import create_app

FIXTURES = Path(__file__).parent.parent / "fixtures"


@pytest.fixture()
def root(tmp_path: Path) -> Path:
    shutil.copy(FIXTURES / "example.dsl", tmp_path / "example.dsl")
    shutil.copy(FIXTURES / "example.json", tmp_path / "example.json")
    (tmp_path / "arch.json").write_text(json.dumps({"nodes": [], "relationships": []}))
    (tmp_path / "c4studio.lint.json").write_text('{"ignore": []}')
    (tmp_path / "example.layout.json").write_text('{"views": {}}')
    return tmp_path


@pytest.fixture()
def client(root: Path) -> TestClient:
    return TestClient(create_app(root=root))


def test_files_carry_kind_and_format(client: TestClient) -> None:
    entries = {e["path"]: e for e in client.get("/api/files").json()}
    assert entries["example.dsl"]["format"] == "dsl"
    assert entries["example.json"] == {
        "path": "example.json",
        "kind": "workspace",
        "format": "structurizr-json",
    }
    assert entries["arch.json"]["format"] == "calm"
    assert entries["c4studio.lint.json"] == {
        "path": "c4studio.lint.json",
        "kind": "data",
        "format": "",
    }
    assert "example.layout.json" not in entries


def test_load_reports_the_format(client: TestClient) -> None:
    body = client.post("/api/load", json={"path": "example.json"}).json()
    assert body["format"] == "structurizr-json"


def test_layout_files_cannot_be_saved(client: TestClient) -> None:
    response = client.put(
        "/api/source",
        json={"path": "example.layout.json", "content": "{}", "force": True},
    )
    assert response.status_code == 403


def _check(client: TestClient, path: str, content: str) -> dict[str, object]:
    response = client.post("/api/check", json={"path": path, "content": content})
    assert response.status_code == 200
    result: dict[str, object] = response.json()
    return result


def test_check_reports_invalid_json_with_position(client: TestClient) -> None:
    result = _check(client, "c4studio.lint.json", '{\n  "ignore": ,\n}')
    assert result["ok"] is False
    diagnostics = result["diagnostics"]
    assert isinstance(diagnostics, list) and len(diagnostics) == 1
    diagnostic = diagnostics[0]
    assert diagnostic["code"] == "invalid-json"
    assert diagnostic["line"] == 2


def test_check_parses_structurizr_json_as_a_workspace(
    client: TestClient, root: Path
) -> None:
    text = (root / "example.json").read_text()
    result = _check(client, "example.json", text)
    assert result["ok"] is True
    assert result["name"]
    assert result["views"]


def test_check_accepts_other_json(client: TestClient) -> None:
    result = _check(client, "c4studio.lint.json", '{"ignore": ["orphan"]}')
    assert result == {"ok": True, "diagnostics": [], "name": None, "views": []}


def test_check_runs_the_calm_reader(client: TestClient) -> None:
    text = json.dumps(
        {
            "nodes": [
                {"unique-id": "a", "node-type": "actor", "name": "A", "description": ""}
            ],
            "relationships": [
                {
                    "unique-id": "r",
                    "relationship-type": {"interacts": {"actor": "a", "nodes": ["b"]}},
                }
            ],
        },
        indent=2,
    )
    result = _check(client, "arch.json", text)
    assert result["ok"] is False
    diagnostics = result["diagnostics"]
    assert isinstance(diagnostics, list) and len(diagnostics) == 1
    assert diagnostics[0]["code"] == "calm:unknown-node"
    assert diagnostics[0]["path"] == "arch.json"
    [line] = [n for n, row in enumerate(text.splitlines(), 1) if row.strip() == '"b"']
    assert diagnostics[0]["line"] == line


def test_a_calm_sample_loads_and_draws_in_the_studio(tmp_path: Path) -> None:
    sample = (
        Path(__file__).parents[2]
        / "samples"
        / "calm"
        / "finos"
        / "calm-architecture"
        / "calm-3.json"
    )
    shutil.copy(sample, tmp_path / "calm-3.json")
    client = TestClient(create_app(root=tmp_path))
    loaded = client.post("/api/load", json={"path": "calm-3.json"})
    assert loaded.status_code == 200, loaded.text
    assert loaded.json()["format"] == "calm"
    keys = [v["key"] for v in client.get("/api/views").json()]
    assert "landscape" in keys and "deployment" in keys
    graph = client.get("/api/views/containers-calm-hub-system/graph").json()
    assert {"calm-hub", "calm-hub-ui", "mongodb"} <= {n["id"] for n in graph["nodes"]}


def test_documents_say_where_their_images_are(tmp_path: Path) -> None:
    """The client's name for the folder, never this machine's (PP-419)."""
    from fastapi.testclient import TestClient

    from c4studio.webapp.server import create_app

    root = tmp_path / "root"
    for folder in (root / "a/docs", tmp_path / "away"):
        folder.mkdir(parents=True)
        (folder / "1.md").write_text("# T\n", encoding="utf-8")
    (root / "a/w.dsl").write_text(
        "workspace {\n!docs docs\n!docs ../../away\n"
        'model {\ns = softwareSystem "S"\n}\n}\n',
        encoding="utf-8",
    )
    client = TestClient(create_app(root))
    assert client.post("/api/load", json={"path": "a/w.dsl"}).status_code == 200
    sections = client.get("/api/workspace").json()["documentation"]["sections"]
    assert [s["folder"] for s in sections] == ["a/docs", ""]
    assert str(tmp_path) not in client.get("/api/workspace").text
