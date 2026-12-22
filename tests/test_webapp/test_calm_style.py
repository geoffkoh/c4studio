"""Recolouring a CALM architecture from the details card (PP-324).

The rule goes in the Structurizr theme file the architecture names with
``c4studio.calm.theme``, never in the architecture itself, which FINOS's
tools would reject. With no theme named, one is created beside the
architecture and named. The route writes nothing: it returns each file's
new text, which the client saves; here the tests save it as the client does.
"""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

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


def _with_metadata(text: str, **metadata: object) -> str:
    data = json.loads(text)
    data["metadata"] = {**(data.get("metadata") or {}), **metadata}
    return json.dumps(data, indent=2)


@pytest.fixture()
def root(tmp_path: Path) -> Path:
    shutil.copy(SAMPLE, tmp_path / "calm-3.json")
    return tmp_path


def _client(root: Path, path: str = "calm-3.json") -> TestClient:
    client = TestClient(create_app(root=root))
    assert client.post("/api/load", json={"path": path}).status_code == 200
    return client


def _plan(client: TestClient, **body: Any) -> dict[str, Any]:
    response = client.post("/api/style", json={"kind": "element", **body})
    assert response.status_code == 200, response.text
    plan: dict[str, Any] = response.json()
    return plan


def _apply(client: TestClient, plan: dict[str, Any]) -> None:
    """Save each file as the client does: with the fingerprint it knows."""
    known = {
        f["path"]: f["fingerprint"] for f in client.get("/api/source").json()["files"]
    }
    for file in plan["files"]:
        saved = client.put(
            "/api/source",
            json={
                "path": file["path"],
                "content": file["content"],
                "fingerprint": known.get(file["path"]),
            },
        )
        assert saved.status_code == 200, saved.text


def _background(client: TestClient, element: str) -> str | None:
    view = client.get("/api/views/containers-architecture/graph").json()
    (node,) = [n for n in view["nodes"] if n["id"] == element]
    background: str | None = node["data"].get("background")
    return background


def test_with_no_theme_one_is_created_and_named(root: Path) -> None:
    client = _client(root)
    plan = _plan(client, property="background", value="#AA0000", tag="CALM:service")
    assert [f["path"] for f in plan["files"]] == ["calm-3.theme.json", "calm-3.json"]
    assert plan["theme"] == "calm-3.theme.json"
    theme = json.loads(plan["files"][0]["content"])
    assert theme["elements"] == [{"tag": "CALM:service", "background": "#aa0000"}]
    architecture = plan["files"][1]["content"]
    before = (root / "calm-3.json").read_text()
    # Only the metadata gains a line; the rest of the file is as it was.
    assert (
        json.loads(architecture)["metadata"]["c4studio.calm.theme"]
        == "calm-3.theme.json"
    )
    assert len(architecture.splitlines()) - len(before.splitlines()) <= 1
    assert not (root / "calm-3.theme.json").exists(), "the route writes nothing"

    _apply(client, plan)
    assert _background(client, "calm-cli") == "#aa0000"
    assert _background(client, "calm-server") == "#aa0000"


def test_a_named_theme_is_edited_in_place(root: Path) -> None:
    theme = '{\n  "name": "house",\n  "elements": [\n    {"tag": "CALM:service", "color": "#ffffff"}\n  ]\n}\n'
    (root / "house.json").write_text(theme)
    text = _with_metadata(SAMPLE.read_text(), **{"c4studio.calm.theme": "house.json"})
    (root / "calm-3.json").write_text(text)
    client = _client(root)

    plan = _plan(client, property="background", value="#00aa00", tag="CALM:service")
    assert [f["path"] for f in plan["files"]] == ["house.json"]
    edited = json.loads(plan["files"][0]["content"])
    assert edited["elements"] == [
        {"tag": "CALM:service", "color": "#ffffff", "background": "#00aa00"}
    ]
    _apply(client, plan)
    assert _background(client, "calm-cli") == "#00aa00"

    # A tag with no rule yet gets one, after the others.
    plan = _plan(client, property="background", value="#0000aa", tag="CALM:database")
    rules = json.loads(plan["files"][0]["content"])["elements"]
    assert rules[-1] == {"tag": "CALM:database", "background": "#0000aa"}

    # And a property set to nothing is taken out of the rule.
    plan = _plan(client, property="color", value=None, tag="CALM:service")
    rules = json.loads(plan["files"][0]["content"])["elements"]
    assert rules[0] == {"tag": "CALM:service", "background": "#00aa00"}


def test_the_theme_and_its_rules_are_offered_with_the_source(root: Path) -> None:
    (root / "house.json").write_text('{"elements": [{"tag": "CALM:service"}]}')
    text = _with_metadata(SAMPLE.read_text(), **{"c4studio.calm.theme": "house.json"})
    (root / "calm-3.json").write_text(text)
    body = _client(root).get("/api/source").json()
    paths = {f["path"]: f["editable"] for f in body["files"]}
    assert paths == {"calm-3.json": True, "house.json": True}
    assert body["styles"] == [
        {"kind": "element", "tag": "CALM:service", "path": "house.json", "line": 1}
    ]


def test_one_element_alone_is_refused(root: Path) -> None:
    response = _client(root).post(
        "/api/style",
        json={
            "kind": "element",
            "property": "background",
            "value": "#000000",
            "element": "calm-cli",
        },
    )
    assert response.status_code == 409
    assert "node type" in response.json()["detail"]


def test_a_theme_outside_the_folder_is_not_edited(root: Path) -> None:
    folder = root / "arch"
    folder.mkdir()
    (root / "outside.json").write_text('{"elements": []}')
    text = _with_metadata(
        SAMPLE.read_text(), **{"c4studio.calm.theme": "../outside.json"}
    )
    (folder / "calm-3.json").write_text(text)
    client = TestClient(create_app(root=folder))
    assert client.post("/api/load", json={"path": "calm-3.json"}).status_code == 200
    response = client.post(
        "/api/style",
        json={
            "kind": "element",
            "property": "background",
            "value": "#000000",
            "tag": "CALM:service",
        },
    )
    assert response.status_code == 409
    assert "outside" in response.json()["detail"]


def test_a_locked_architecture_is_not_restyled(root: Path) -> None:
    text = _with_metadata(SAMPLE.read_text(), **{"c4studio.calm.readOnly": True})
    (root / "calm-3.json").write_text(text)
    response = _client(root).post(
        "/api/style",
        json={
            "kind": "element",
            "property": "background",
            "value": "#000000",
            "tag": "CALM:service",
        },
    )
    assert response.status_code == 403


def test_unsaved_edits_to_the_architecture_are_kept(root: Path) -> None:
    """The metadata line is added to what the editor shows, not to the disk."""
    client = _client(root)
    unsaved = SAMPLE.read_text().replace('"name": "CALM CLI"', '"name": "Unsaved CLI"')
    response = client.post(
        "/api/style",
        json={
            "kind": "element",
            "property": "background",
            "value": "#aa0000",
            "tag": "CALM:service",
            "buffers": {"calm-3.json": unsaved},
        },
    )
    architecture = response.json()["files"][1]["content"]
    assert '"name": "Unsaved CLI"' in architecture
