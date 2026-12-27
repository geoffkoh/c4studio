"""Languages stand beside each other, and the old import paths still work."""

from __future__ import annotations

import ast
import importlib
import importlib.util
import re
from pathlib import Path

import pytest

import c4studio.languages

LANGUAGES = Path(c4studio.languages.__file__).parent
PACKAGE = LANGUAGES.parent


def _imports(path: Path) -> set[str]:
    """Every absolute module a file imports, wherever in it."""
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"{path}: import by the full name"
            found.add(node.module or "")
            found |= {f"{node.module}.{alias.name}" for alias in node.names}
    return found


def _within(module: str, package: str) -> bool:
    return module == package or module.startswith(f"{package}.")


@pytest.mark.parametrize("language", ["structurizr", "calm", "shared"])
def test_no_language_imports_another(language: str) -> None:
    others = {"structurizr", "calm"} - {language}
    files = sorted((LANGUAGES / language).rglob("*.py"))
    assert files
    for path in files:
        for module in _imports(path):
            for other in others:
                assert not _within(module, f"c4studio.languages.{other}"), path


def test_no_language_needs_the_web_app_or_the_cli() -> None:
    for path in LANGUAGES.rglob("*.py"):
        for module in _imports(path):
            assert not _within(module, "c4studio.webapp"), path
            assert not _within(module, "c4studio.cli"), path


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("c4studio.parser", "c4studio.languages.structurizr"),
        ("c4studio.parser.dsl", "c4studio.languages.structurizr.dsl"),
        ("c4studio.parser.json_parser", "c4studio.languages.structurizr.json_reader"),
        (
            "c4studio.generators.json_export",
            "c4studio.languages.structurizr.json_writer",
        ),
    ],
)
def test_an_old_import_gives_the_same_objects(old: str, new: str) -> None:
    before, after = importlib.import_module(old), importlib.import_module(new)
    assert before.__all__
    for name in before.__all__:
        assert getattr(before, name) is getattr(after, name)


def test_the_old_paths_are_for_others_not_for_us() -> None:
    old = ("c4studio.parser", "c4studio.generators.json_export")
    for path in PACKAGE.rglob("*.py"):
        if path.is_relative_to(PACKAGE / "parser"):
            continue
        for module in _imports(path):
            assert not any(_within(module, name) for name in old), path


def _resolves(name: str) -> bool:
    """Whether a dotted name is a module, or something in one."""
    module, _, last = name.rpartition(".")
    if hasattr(importlib.import_module(module), last):
        return True
    return importlib.util.find_spec(name) is not None


def test_every_name_on_the_python_api_page_exists() -> None:
    """The page is what `docs/compatibility.md` promises to keep, in prose
    as well as in its examples."""
    page = PACKAGE.parents[1] / "website" / "content" / "python-api.md"
    text = page.read_text(encoding="utf-8")
    names = set(re.findall(r"`(c4studio\.[\w.]+?)(?:\(\))?`", text))
    names.discard("c4studio.lint.json")  # a configuration file, not a module
    for module, imported in re.findall(
        r"^from (c4studio[\w.]*) import (.+)$", text, re.MULTILINE
    ):
        names |= {f"{module}.{name.strip()}" for name in imported.split(",")}
    assert "c4studio.parser.json_parser.parse_json_file" in names
    assert [name for name in sorted(names) if not _resolves(name)] == []
