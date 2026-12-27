"""A language is a package and a line in the registry, and nothing else (PP-359)."""

from __future__ import annotations

import ast
import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner
from fastapi.testclient import TestClient

import c4studio
from c4studio.cli.main import cli
from c4studio.diagnostics import Diagnostic
from c4studio.languages import registry
from c4studio.languages.base import (
    Checked,
    Language,
    Refusal,
    StylePlan,
    StyleRefusedError,
    StyleRequest,
)
from c4studio.languages.registry import LANGUAGES
from c4studio.models import SoftwareSystem, Workspace
from c4studio.sources import (
    WorkspaceLoadError,
    classify,
    detect_language,
    element_locations,
    load_source,
    load_workspace,
)
from c4studio.webapp.server import create_app

PACKAGE = Path(c4studio.__file__).parent


class Boxes(Language):
    """``{"boxes": ["Name", ...]}``, and only what a language must write."""

    name = "boxes"
    title = "Boxes"
    json_sign = "Boxes `boxes`"

    def recognises(self, data: Any) -> bool:
        return isinstance(data, dict) and isinstance(data.get("boxes"), list)

    def load(self, path: Path) -> Workspace:
        names = json.loads(path.read_text(encoding="utf-8"))["boxes"]
        if not names:
            raise ValueError("no boxes")
        workspace = Workspace(name="Boxes")
        for name in names:
            workspace.model.software_systems.append(
                SoftwareSystem(id=name.lower(), name=name)
            )
        return workspace

    def check(
        self,
        text: str,
        path: Path | None,
        overlay: Mapping[Path, str] | None = None,
    ) -> Checked:
        if json.loads(text)["boxes"]:
            return Checked([])
        problem = Diagnostic("no boxes", path=path, code="boxes:none")
        return Checked([problem])


class LockedBoxes(Boxes):
    """The same, with the optional answers given."""

    styles_editable = True
    can_lock = True

    def element_locations(self, path: Path) -> dict[str, tuple[Path, int]]:
        return {"shop": (path, 1)}

    def lock_reason(self, text: str) -> str | None:
        return "Boxes are locked" if "locked" in json.loads(text) else None

    def plan_style(self, request: StyleRequest) -> StylePlan:
        if request.element is not None:
            raise StyleRefusedError(Refusal.MISSING, "No such box")
        return StylePlan([("a.json", f"{request.value}")], request.tag or "")


def _add(monkeypatch: pytest.MonkeyPatch, language: Language) -> None:
    monkeypatch.setattr(registry, "LANGUAGES", (*LANGUAGES, language))


def _write(path: Path, data: object) -> Path:
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_the_least_a_language_writes_is_enough(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    source = _write(tmp_path / "a.json", {"boxes": ["Shop"]})
    assert classify(source) == "data"
    boxes = Boxes()
    _add(monkeypatch, boxes)

    assert classify(source) == "workspace"
    loaded = load_source(source)
    assert loaded.language is boxes
    assert loaded.watched_files == [source]
    assert [s.name for s in loaded.workspace.model.software_systems] == ["Shop"]
    assert element_locations(source) == {}
    with pytest.raises(WorkspaceLoadError, match="Failed to load .*: no boxes"):
        load_workspace(_write(tmp_path / "none.json", {"boxes": []}))
    with pytest.raises(WorkspaceLoadError, match="`nodes` nor Boxes `boxes`"):
        load_workspace(_write(tmp_path / "other.json", {"x": 1}))


def test_the_cli_reads_a_new_language(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _add(monkeypatch, Boxes())
    source = str(_write(tmp_path / "a.json", {"boxes": ["Shop"]}))
    assert CliRunner().invoke(cli, ["check", source]).exit_code == 0
    exported = CliRunner().invoke(cli, ["export", source])
    systems = json.loads(exported.stdout)["workspace"]["model"]["softwareSystems"]
    assert [s["name"] for s in systems] == ["Shop"]

    empty = str(_write(tmp_path / "none.json", {"boxes": []}))
    refused = CliRunner().invoke(cli, ["check", empty, "--json"])
    assert refused.exit_code == 1
    assert json.loads(refused.stdout)[0]["code"] == "boxes:none"


def test_the_studio_serves_a_new_language(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _add(monkeypatch, Boxes())
    text = _write(tmp_path / "a.json", {"boxes": ["Shop"]}).read_text(encoding="utf-8")
    client = TestClient(create_app(tmp_path))
    assert client.get("/api/files").json()[0]["format"] == "boxes"
    loaded = client.post("/api/load", json={"path": "a.json"}).json()
    assert loaded["format"] == "boxes"
    assert loaded["modelEditable"] is True
    assert loaded["styleEditable"] is False

    source = client.get("/api/source").json()
    assert [f["path"] for f in source["files"]] == ["a.json"]
    assert source["locations"] == {}
    checked = client.post(
        "/api/check", json={"path": "a.json", "content": '{"boxes": []}'}
    ).json()
    assert [d["code"] for d in checked["diagnostics"]] == ["boxes:none"]
    saved = client.put(
        "/api/source",
        json={
            "path": "a.json",
            "content": text.replace("Shop", "Bank"),
            "fingerprint": source["files"][0]["fingerprint"],
        },
    ).json()
    assert saved["reloaded"] is True
    assert saved["error"] is None
    # What it does not answer is refused, not guessed.
    recolour = {"kind": "element", "property": "color", "value": "#123456"}
    refused = client.post("/api/style", json={**recolour, "tag": "Element"})
    assert refused.status_code == 409


def test_the_studio_asks_the_optional_questions_too(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _add(monkeypatch, LockedBoxes())
    source = _write(tmp_path / "a.json", {"boxes": ["Shop"]})
    client = TestClient(create_app(tmp_path))
    client.post("/api/load", json={"path": "a.json"})
    assert client.get("/api/status").json()["styleEditable"] is True
    located = client.get("/api/source").json()["locations"]
    assert located == {"shop": {"path": "a.json", "line": 1}}
    recolour = {"kind": "element", "property": "color", "value": "#123456"}
    planned = client.post("/api/style", json={**recolour, "tag": "Element"}).json()
    assert planned["files"] == [{"path": "a.json", "content": "#123456"}]
    missing = client.post("/api/style", json={**recolour, "element": "x"})
    assert (missing.status_code, missing.json()["detail"]) == (404, "No such box")

    _write(source, {"boxes": ["Shop"], "locked": True})
    client.post("/api/load", json={"path": "a.json"})
    assert client.get("/api/status").json()["modelEditable"] is False
    refused = client.put(
        "/api/source", json={"path": "a.json", "content": "{}", "force": True}
    )
    assert (refused.status_code, refused.json()["detail"]) == (403, "Boxes are locked")


@pytest.mark.parametrize("language", LANGUAGES, ids=lambda lang: lang.name)
def test_what_a_language_says_it_does_it_does(language: Language) -> None:
    """A flag without its method would be offered and then fail."""

    def written(method: str) -> bool:
        return getattr(type(language), method) is not getattr(Language, method)

    assert language.name and language.title
    assert bool(language.suffixes) != written("recognises")
    assert written("recognises") == (language.json_sign is not None)
    assert language.styles_editable == written("plan_style")
    assert language.can_lock == written("lock_reason")
    assert (language.export_format is not None) == written("export")
    if language.element_styles_editable:
        assert language.styles_editable


def test_language_names_are_unique() -> None:
    names = [language.name for language in LANGUAGES]
    assert len(set(names)) == len(names)
    suffixes = [suffix for language in LANGUAGES for suffix in language.suffixes]
    assert len(set(suffixes)) == len(suffixes)
    assert ".json" not in suffixes


#: Where a language may be named outside ``languages/``, and why.
NAMED = {
    # The public API: `from c4studio import parse_dsl`.
    "__init__.py",
    # `c4 lint --calm-pattern` is CALM's own, and the DSL parser's warnings
    # are turned off so that they are printed once.
    "cli/main.py",
    # Forwarding modules.
    "parser/__init__.py",
    "parser/dsl.py",
    "parser/json_parser.py",
    "generators/json_export.py",
}


def test_nothing_else_asks_which_language_it_is() -> None:
    for path in PACKAGE.rglob("*.py"):
        name = path.relative_to(PACKAGE).as_posix()
        if name.startswith("languages/") or name in NAMED:
            continue
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.ImportFrom):
                module = node.module or ""
                assert not module.startswith("c4studio.languages.calm"), name
                assert not module.startswith("c4studio.languages.structurizr"), name


def test_an_unknown_suffix_is_no_language(tmp_path: Path) -> None:
    assert detect_language(tmp_path / "a.txt") is None
