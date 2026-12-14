"""A FINOS CALM architecture is read-only in the Studio (PP-290).

The Studio draws it and saves its layout, but every route that writes the
model refuses, whatever the client offers: the guarantee is the server's,
not a hidden button's.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from c4studio.webapp.server import create_app

SAMPLE = (
    Path(__file__).parent.parent.parent
    / "samples"
    / "calm"
    / "finos"
    / "calm-architecture"
    / "calm-3.json"
)
FIXTURES = Path(__file__).parent.parent / "fixtures"


@pytest.fixture()
def root(tmp_path: Path) -> Path:
    shutil.copy(SAMPLE, tmp_path / "calm-3.json")
    shutil.copy(FIXTURES / "example.dsl", tmp_path / "example.dsl")
    return tmp_path


@pytest.fixture()
def client(root: Path) -> TestClient:
    client = TestClient(create_app(root=root))
    assert client.post("/api/load", json={"path": "calm-3.json"}).status_code == 200
    return client


def test_load_and_status_say_the_model_is_not_editable(root: Path) -> None:
    client = TestClient(create_app(root=root))
    loaded = client.post("/api/load", json={"path": "calm-3.json"}).json()
    assert loaded["format"] == "calm"
    assert loaded["modelEditable"] is False
    assert client.get("/api/status").json()["modelEditable"] is False

    dsl = client.post("/api/load", json={"path": "example.dsl"}).json()
    assert dsl["modelEditable"] is True
    assert client.get("/api/status").json()["modelEditable"] is True


def test_source_is_served_read_only_with_locations(client: TestClient) -> None:
    body = client.get("/api/source").json()
    (file,) = body["files"]
    assert file["path"] == "calm-3.json"
    assert file["editable"] is False
    assert body["locations"], "go-to-definition needs the element lines"
    assert "calm-studio" in body["locations"]


def test_saving_the_architecture_is_refused(client: TestClient, root: Path) -> None:
    before = (root / "calm-3.json").read_text()
    response = client.put(
        "/api/source",
        json={"path": "calm-3.json", "content": before + " ", "force": True},
    )
    assert response.status_code == 403
    assert "read-only" in response.json()["detail"]
    assert (root / "calm-3.json").read_text() == before


def test_writing_calm_over_another_file_is_refused(
    client: TestClient, root: Path
) -> None:
    """A CALM document cannot be saved under a new name either."""
    content = json.dumps({"nodes": [], "relationships": []})
    response = client.put(
        "/api/source", json={"path": "new.json", "content": content, "force": True}
    )
    assert response.status_code == 403
    assert not (root / "new.json").exists()


def test_style_edits_are_refused(client: TestClient) -> None:
    response = client.post(
        "/api/style",
        json={
            "kind": "element",
            "property": "background",
            "value": "#ff0000",
            "tag": "x",
        },
    )
    assert response.status_code == 403


def test_the_layout_still_saves(client: TestClient, root: Path) -> None:
    saved = client.post(
        "/api/views/containers-architecture/layout",
        json={"positions": {"calm-studio": [10, 20]}},
    )
    assert saved.status_code == 200
    layout = json.loads((root / "calm-3.layout.json").read_text())
    assert layout["views"]["containers-architecture"]["calm-studio"] == [10, 20]
