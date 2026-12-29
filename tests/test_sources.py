"""Format detection and loading by content (PP-286)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from c4studio.languages.base import Language
from c4studio.languages.calm.language import CALM
from c4studio.languages.registry import language_of_json
from c4studio.languages.structurizr.language import DSL, STRUCTURIZR_JSON
from c4studio.sources import (
    WorkspaceLoadError,
    classify,
    detect_language,
    load_source,
    load_workspace,
)

FIXTURES = Path(__file__).parent / "fixtures"

ARCHITECTURE = {"nodes": [{"unique-id": "a", "node-type": "system", "name": "A"}]}


def _write(path: Path, data: object) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("data", "expected"),
    [
        ({"model": {}}, STRUCTURIZR_JSON),
        ({"views": {}}, STRUCTURIZR_JSON),
        ({"workspace": {"model": {}}}, STRUCTURIZR_JSON),
        (ARCHITECTURE, CALM),
        ({"relationships": []}, CALM),
        ({"elements": [], "relationships": [{"tag": "Relationship"}]}, None),
        ({"workspace": "x"}, None),
        ({"rules": []}, None),
        ([1, 2], None),
        ({"model": "not an object"}, None),
    ],
)
def test_language_of_json(data: object, expected: Language | None) -> None:
    assert language_of_json(data) is expected


def test_detect_language_by_suffix_and_content(tmp_path: Path) -> None:
    assert detect_language(tmp_path / "w.dsl") is DSL
    assert detect_language(tmp_path / "w.structurizr") is DSL
    assert detect_language(tmp_path / "notes.md") is None
    calm = _write(tmp_path / "arch.json", ARCHITECTURE)
    assert detect_language(calm) is CALM
    # An unsaved buffer wins over what is on disk.
    assert detect_language(calm, '{"model": {}}') is STRUCTURIZR_JSON
    assert detect_language(calm, "{not json") is None


def test_layout_files_are_never_sources(tmp_path: Path) -> None:
    layout = _write(tmp_path / "w.layout.json", {"views": {}})
    assert detect_language(layout) is None
    assert classify(layout) is None


def test_classify(tmp_path: Path) -> None:
    (tmp_path / "w.dsl").write_text('workspace "W" {\n}\n')
    (tmp_path / "frag.dsl").write_text("a = person A\n")
    assert classify(tmp_path / "w.dsl") == "workspace"
    assert classify(tmp_path / "frag.dsl") == "fragment"
    assert classify(_write(tmp_path / "ws.json", {"model": {}})) == "workspace"
    assert classify(_write(tmp_path / "arch.json", ARCHITECTURE)) == "workspace"
    assert classify(_write(tmp_path / "lint.json", {"ignore": []})) == "data"
    (tmp_path / "broken.json").write_text("{")
    assert classify(tmp_path / "broken.json") == "data"
    (tmp_path / "readme.md").write_text("#")
    assert classify(tmp_path / "readme.md") is None


def test_loads_dsl_and_structurizr_json(tmp_path: Path) -> None:
    dsl = load_source(FIXTURES / "example.dsl")
    assert dsl.language is DSL
    wrapped = shutil.copy(FIXTURES / "example.json", tmp_path / "example.json")
    loaded = load_source(Path(wrapped))
    assert loaded.language is STRUCTURIZR_JSON
    assert loaded.watched_files == [Path(wrapped)]


def test_calm_loads(tmp_path: Path) -> None:
    loaded = load_source(
        _write(
            tmp_path / "arch.json",
            ARCHITECTURE
            | {
                "nodes": [
                    {
                        "unique-id": "a",
                        "node-type": "system",
                        "name": "A",
                        "description": "",
                    }
                ]
            },
        )
    )
    assert loaded.language is CALM
    assert [s.id for s in loaded.workspace.software_systems] == ["a"]
    assert loaded.watched_files == [tmp_path / "arch.json"]


@pytest.mark.parametrize(
    ("data", "message"),
    [
        ({"ignore": ["orphan"]}, "lint configuration"),
        ({"rules": []}, "model schema"),
        (
            {
                "$schema": "https://calm.finos.org/release/1.2/meta/calm.json",
                "properties": {},
            },
            "CALM pattern",
        ),
        (
            {
                "$schema": "https://calm.finos.org/release/1.2/meta/flow.json",
                "transitions": [],
            },
            "CALM flow",
        ),
        ({"elements": [{"tag": "A"}], "relationships": [{"tag": "B"}]}, "a theme"),
        ({"name": "x"}, "neither a Structurizr `model` nor CALM `nodes`"),
    ],
)
def test_other_json_is_named(tmp_path: Path, data: object, message: str) -> None:
    with pytest.raises(WorkspaceLoadError, match="is not a workspace") as caught:
        load_workspace(_write(tmp_path / "other.json", data))
    assert message in str(caught.value)


def test_invalid_json_reports_its_position(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text('{\n  "model": ,\n}')
    with pytest.raises(WorkspaceLoadError, match="line 2, column"):
        load_workspace(bad)


def test_unsupported_suffix(tmp_path: Path) -> None:
    with pytest.raises(WorkspaceLoadError, match="Unsupported file type"):
        load_workspace(tmp_path / "w.yaml")
