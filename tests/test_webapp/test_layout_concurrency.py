"""Layout saves that overlap keep each other's work (PP-345)."""

from __future__ import annotations

import json
import sys
import threading
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from c4studio.atomic import atomic_write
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
        systemContext a "C" {
            include *
        }
    }
}
"""


@pytest.fixture
def layout(tmp_path: Path) -> Path:
    (tmp_path / "w.dsl").write_text(WORKSPACE, encoding="utf-8")
    return tmp_path / "w.layout.json"


@pytest.fixture
def client(layout: Path) -> TestClient:
    return TestClient(create_app(layout.parent, layout.parent / "w.dsl"))


@pytest.fixture
def busy_threads() -> Iterator[None]:
    """Switch threads often, so an unguarded read-change-write is caught."""
    interval = sys.getswitchinterval()
    sys.setswitchinterval(1e-6)
    yield
    sys.setswitchinterval(interval)


@pytest.mark.usefixtures("busy_threads")
def test_overlapping_saves_lose_nothing(client: TestClient, layout: Path) -> None:
    client.post("/api/views/L/layout", json={"positions": {"a": [1, 2]}})
    client.post("/api/views/L/layouts", json={"name": "keep"})
    failures: list[str] = []

    def save(number: int) -> None:
        name = f"n{number}"
        response = client.post("/api/views/L/layouts", json={"name": name})
        if response.status_code != 200:
            failures.append(response.text)
        client.post("/api/views/C/layout", json={"positions": {"b": [number, 0]}})
        client.post("/api/views/L/expansion", json={"expanded": ["a"]})

    threads = [threading.Thread(target=save, args=(n,)) for n in range(24)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert not failures
    document = json.loads(layout.read_text(encoding="utf-8"))
    names = set(document["snapshots"]["L"])
    assert names == {"keep", *(f"n{n}" for n in range(24))}
    assert document["views"]["L"] == {"a": [1, 2]}
    assert "b" in document["views"]["C"]


def test_an_unreadable_layout_file_is_kept(client: TestClient, layout: Path) -> None:
    broken = '{"views": {"L": {"a": [1, 2]}},'
    layout.write_text(broken, encoding="utf-8")
    client.post("/api/views/L/layout", json={"positions": {"a": [5, 6]}})
    assert json.loads(layout.read_text(encoding="utf-8"))["views"]["L"]["a"] == [5, 6]
    kept = layout.with_name("w.broken.layout.json")
    assert kept.read_text(encoding="utf-8") == broken
    listed = [entry["path"] for entry in client.get("/api/files").json()]
    assert listed == ["w.dsl"]


@pytest.mark.skipif(sys.platform == "win32", reason="POSIX permissions")
def test_a_rewritten_file_keeps_its_permissions(tmp_path: Path) -> None:
    path = tmp_path / "private.dsl"
    path.write_text("old", encoding="utf-8")
    path.chmod(0o600)
    atomic_write(path, "new")
    assert path.read_text(encoding="utf-8") == "new"
    assert path.stat().st_mode & 0o777 == 0o600
    assert [p.name for p in tmp_path.iterdir()] == ["private.dsl"]
