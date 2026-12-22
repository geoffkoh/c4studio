"""A FINOS CALM architecture is editable in the Studio (PP-322).

As text, like DSL: the editor's buffer is written byte for byte, never
re-serialised, and invalid JSON still saves while the last good drawing
stays. An architecture another tool generates locks itself with
``c4studio.calm.readOnly: true``; the server then refuses the write,
whatever the client offers. The details card's recolouring still edits DSL
only.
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


def _locked(text: str, value: object = True) -> str:
    """``text`` with ``c4studio.calm.readOnly`` set in its metadata."""
    data = json.loads(text)
    metadata = data.get("metadata")
    if isinstance(metadata, list):
        metadata.append({"c4studio.calm.readOnly": value})
    else:
        data["metadata"] = {**(metadata or {}), "c4studio.calm.readOnly": value}
    return json.dumps(data, indent=2)


@pytest.fixture()
def root(tmp_path: Path) -> Path:
    shutil.copy(SAMPLE, tmp_path / "calm-3.json")
    (tmp_path / "locked.json").write_text(_locked(SAMPLE.read_text()))
    shutil.copy(FIXTURES / "example.dsl", tmp_path / "example.dsl")
    return tmp_path


@pytest.fixture()
def client(root: Path) -> TestClient:
    client = TestClient(create_app(root=root))
    assert client.post("/api/load", json={"path": "calm-3.json"}).status_code == 200
    return client


def _save(client: TestClient, path: str, content: str) -> dict[str, object]:
    fingerprint = next(
        f["fingerprint"]
        for f in client.get("/api/source").json()["files"]
        if f["path"] == path
    )
    response = client.put(
        "/api/source",
        json={"path": path, "content": content, "fingerprint": fingerprint},
    )
    assert response.status_code == 200, response.text
    body: dict[str, object] = response.json()
    return body


def test_load_and_status_say_the_model_is_editable(root: Path) -> None:
    client = TestClient(create_app(root=root))
    loaded = client.post("/api/load", json={"path": "calm-3.json"}).json()
    assert loaded["format"] == "calm"
    assert loaded["modelEditable"] is True
    assert loaded["styleEditable"] is False
    status = client.get("/api/status").json()
    assert status["modelEditable"] is True
    assert status["styleEditable"] is False

    dsl = client.post("/api/load", json={"path": "example.dsl"}).json()
    assert dsl["modelEditable"] is True
    assert dsl["styleEditable"] is True
    assert client.get("/api/status").json()["styleEditable"] is True


def test_source_is_served_editable_with_locations(client: TestClient) -> None:
    body = client.get("/api/source").json()
    (file,) = body["files"]
    assert file["path"] == "calm-3.json"
    assert file["editable"] is True
    assert body["locations"], "go-to-definition needs the element lines"
    assert "calm-studio" in body["locations"]


def test_a_save_writes_the_bytes_sent_and_redraws(
    client: TestClient, root: Path
) -> None:
    """Never re-serialised: odd spacing and key order survive (E2)."""
    before = (root / "calm-3.json").read_text()
    edited = before.replace(
        '"unique-id": "calm-studio"', '"unique-id"  :  "calm-studio"'
    )
    edited = edited.replace('"name": "CALM CLI"', '"name": "Renamed CLI"', 1)
    assert edited != before
    _save(client, "calm-3.json", edited)
    assert (root / "calm-3.json").read_text() == edited

    view = client.get("/api/views/containers-architecture/graph").json()
    names = {n["data"].get("label") for n in view["nodes"]}
    assert "Renamed CLI" in names


def test_invalid_json_saves_and_the_last_good_drawing_stays(
    client: TestClient, root: Path
) -> None:
    good = (root / "calm-3.json").read_text()
    views = client.get("/api/views").json()
    body = _save(client, "calm-3.json", good[:-20])
    assert (root / "calm-3.json").read_text() == good[:-20]
    assert body["error"], "the save reports what is wrong"
    status = client.get("/api/status").json()
    assert status["error"]
    assert client.get("/api/views").json() == views

    _save(client, "calm-3.json", good)
    assert client.get("/api/status").json()["error"] is None


def test_a_new_calm_file_can_be_saved(client: TestClient, root: Path) -> None:
    content = json.dumps({"nodes": [], "relationships": []})
    response = client.put(
        "/api/source", json={"path": "new.json", "content": content, "force": True}
    )
    assert response.status_code == 200
    assert (root / "new.json").read_text() == content


def test_a_locked_architecture_is_not_editable(root: Path) -> None:
    client = TestClient(create_app(root=root))
    loaded = client.post("/api/load", json={"path": "locked.json"}).json()
    assert loaded["modelEditable"] is False
    assert client.get("/api/status").json()["modelEditable"] is False
    (file,) = client.get("/api/source").json()["files"]
    assert file["editable"] is False

    before = (root / "locked.json").read_text()
    response = client.put(
        "/api/source",
        json={"path": "locked.json", "content": before + " ", "force": True},
    )
    assert response.status_code == 403
    assert "c4studio.calm.readOnly" in response.json()["detail"]
    assert (root / "locked.json").read_text() == before


def test_the_lock_cannot_be_removed_from_the_studio(
    client: TestClient, root: Path
) -> None:
    """Whoever generates the file unlocks it, not an edit in the Studio."""
    response = client.put(
        "/api/source",
        json={"path": "locked.json", "content": SAMPLE.read_text(), "force": True},
    )
    assert response.status_code == 403


def test_saving_the_lock_locks_the_file(client: TestClient, root: Path) -> None:
    text = (root / "calm-3.json").read_text()
    _save(client, "calm-3.json", _locked(text))
    assert client.get("/api/status").json()["modelEditable"] is False


def test_a_lock_that_is_not_a_boolean_warns_and_does_not_lock(root: Path) -> None:
    (root / "quoted.json").write_text(_locked(SAMPLE.read_text(), "true"))
    client = TestClient(create_app(root=root))
    loaded = client.post("/api/load", json={"path": "quoted.json"}).json()
    assert loaded["modelEditable"] is True
    codes = [d.get("code") for d in client.get("/api/status").json()["diagnostics"]]
    assert "calm:read-only" in codes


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
    assert "theme" in response.json()["detail"]


def test_the_layout_still_saves(client: TestClient, root: Path) -> None:
    saved = client.post(
        "/api/views/containers-architecture/layout",
        json={"positions": {"calm-studio": [10, 20]}},
    )
    assert saved.status_code == 200
    layout = json.loads((root / "calm-3.layout.json").read_text())
    assert layout["views"]["containers-architecture"]["calm-studio"] == [10, 20]
