"""The browser's readers against Python's (PP-427).

``packages/browser`` reads Structurizr DSL and CALM a second time, in
TypeScript, so two readers can drift. Here both are given the same sources,
and the graph each makes of every view must be equal: the samples, the
starters, the fixtures, and every workspace written in the docs and in the
other tests, which is how a change to Python's reader finds its way here.

What the browser does not support it must refuse, never draw wrongly. The
samples it refuses are listed in :data:`SAMPLES_REFUSED`, and refusing another
one fails.

The readers are built by ``npm run build``, so without that these tests are
skipped. CI's frontend job sets ``C4STUDIO_BROWSER_CHECK`` and cannot skip.
"""

from __future__ import annotations

import ast
import copy
import json
import os
import re
import subprocess
import warnings
from pathlib import Path
from typing import Any

import pytest

from c4studio import themes
from c4studio.graph.titles import shown_title
from c4studio.languages.structurizr.dsl.errors import UnsupportedFeatureWarning
from c4studio.models import Styles
from c4studio.render import (
    RenderError,
    _payload_with_layout,
    node_executable,
)
from c4studio.sources import load_workspace

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "packages" / "browser"
READER = PACKAGE / "dist" / "reader.mjs"
REQUIRED = "C4STUDIO_BROWSER_CHECK"

#: The samples the browser cannot draw, and why. Shrink it, never grow it.
SAMPLES_REFUSED = {
    "samples/structurizr/features/full-dsl-tour/workspace.dsl": "icon",
    "samples/structurizr/rendering-checks/icons-and-groups/workspace.dsl": "icon",
    "samples/structurizr/rendering-checks/icon-positions/workspace.dsl": "icon",
}

#: Stands in for every theme named by a web address, on both sides: a test
#: must not depend on the network, and its icon is relative, as AWS's are.
WEB_THEME = json.dumps(
    {
        "elements": [
            {"tag": "Element", "stroke": "#123456"},
            {
                "tag": "Container",
                "icon": "box.png",
                "strokeWidth": 3,
                "iconPosition": "Left",
            },
        ],
        "relationships": [{"tag": "Relationship", "thickness": 3}],
    }
)


@pytest.fixture(scope="module", autouse=True)
def built() -> None:
    """Skip without a build, unless this run promised one; refuse an old one."""
    missing = ""
    if not READER.is_file():
        missing = "packages/browser is not built: run `npm run build`"
    else:
        try:
            node_executable()
        except RenderError as error:
            missing = str(error)
    if missing and os.environ.get(REQUIRED):
        pytest.fail(missing)
    if missing:
        pytest.skip(missing)
    newest = max(f.stat().st_mtime for f in (PACKAGE / "src").glob("*.ts"))
    if newest > READER.stat().st_mtime:
        pytest.fail("packages/browser has changed since it was built: `npm run build`")


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        themes, "_fetch", lambda url: themes.parse_theme(WEB_THEME, base_url=url)
    )


def _python(path: Path) -> dict[str, Any]:
    """What Python makes of a file, in the shape the browser's script answers."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UnsupportedFeatureWarning)
        try:
            workspace = load_workspace(path)
        except Exception as error:  # noqa: BLE001 - any refusal is a refusal
            return {"error": str(error)}
    views = [
        {
            "type": view.type.value,
            "key": view.key,
            "title": shown_title(workspace, view) or view.key,
            "payload": _payload_with_layout(workspace, view, None),
        }
        for view in workspace.views
    ]
    found: dict[str, Any] = json.loads(json.dumps({"views": views}))
    return found


def _given(path: Path) -> dict[str, Any]:
    """A file's text and the files it could name, as a page would have them."""
    files: dict[str, str] = {}
    for beside in path.parent.rglob("*"):
        if beside.suffix in (".json", ".dsl") and not beside.name.endswith(
            ".layout.json"
        ):
            name = beside.relative_to(path.parent).as_posix()
            files[name] = files[f"./{name}"] = beside.read_text(encoding="utf-8")
    source = path.read_text(encoding="utf-8")
    for text in [source, *files.values()]:
        files.update(dict.fromkeys(re.findall(r"https?://[^\s\"]+", text), WEB_THEME))
    files["https://static.structurizr.com/themes/default/theme.json"] = WEB_THEME
    return {"source": source, "files": files, "name": path.name.split(".")[0]}


def _run(given: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """What the browser's readers make of each source, run in Node."""
    done = subprocess.run(
        [node_executable(), str(PACKAGE / "scripts" / "payloads.mjs")],
        input=json.dumps(given),
        capture_output=True,
        encoding="utf-8",
        timeout=120,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    found: list[dict[str, Any]] = json.loads(done.stdout)
    return found


def _differences(python: Any, browser: Any, at: str = "") -> list[str]:
    """Where two JSON values differ, a line for each place."""
    if isinstance(python, dict) and isinstance(browser, dict):
        return [
            line
            for key in sorted(python.keys() | browser.keys())
            for line in (
                [f"{at}.{key}: only Python has it: {python[key]!r}"]
                if key not in browser
                else [f"{at}.{key}: only the browser has it: {browser[key]!r}"]
                if key not in python
                else _differences(python[key], browser[key], f"{at}.{key}")
            )
        ]
    if (
        isinstance(python, list)
        and isinstance(browser, list)
        and len(python) == len(browser)
    ):
        pairs = enumerate(zip(python, browser, strict=True))
        return [x for i, (p, b) in pairs for x in _differences(p, b, f"{at}[{i}]")]
    # `True == 1` in Python, and not in JSON.
    if python == browser and isinstance(python, bool) == isinstance(browser, bool):
        return []
    return [f"{at}: Python {python!r}, the browser {browser!r}"]


def _compare(paths: list[Path]) -> tuple[list[str], dict[Path, str], int]:
    """The problems, what the browser refused, and how many views were equal."""
    problems: list[str] = []
    refused: dict[Path, str] = {}
    equal = 0
    for path, browser in zip(paths, _run([_given(p) for p in paths]), strict=True):
        python = _python(path)
        if browser.get("crash"):
            problems.append(f"{path}: the browser crashed: {browser['crash']}")
        elif "error" in python:
            if "views" in browser:
                problems.append(f"{path}: only Python refuses it: {python['error']}")
        elif "unsupported" in browser:
            refused[path] = browser["unsupported"]
        elif "error" in browser:
            problems.append(f"{path}: only the browser refuses it: {browser['error']}")
        else:
            keys = [
                [(v["type"], v["key"]) for v in r["views"]] for r in (python, browser)
            ]
            if keys[0] != keys[1]:
                problems.append(f"{path}: views {keys[0]} and {keys[1]}")
                continue
            for p, b in zip(python["views"], browser["views"], strict=True):
                if "unsupported" in b:
                    refused[path] = b["unsupported"]
                    continue
                found = _differences(p, b)
                equal += not found
                problems += [f"{path} {p['key']}{line}" for line in found[:5]]
    return problems, refused, equal


def _architectures(folder: Path) -> list[Path]:
    """The workspaces and JSON under ``folder``, without what describes them."""
    aside = (".layout.json", ".theme.json", ".schema.json", "c4studio.lint.json")
    return sorted(
        path
        for path in folder.rglob("*")
        if path.suffix in (".dsl", ".json") and not path.name.endswith(aside)
    )


def _written(source: str) -> bool:
    text = source.lstrip()
    return bool(re.match(r"workspace\b[^\n]*\{", text) and "view" in text) or (
        text.startswith("{") and '"nodes"' in text
    )


def _in_docs_and_tests() -> list[str]:
    """Every whole workspace or architecture written in the docs and tests."""
    found: dict[str, None] = {}
    for page in [*(ROOT / "docs").glob("*.md"), *(ROOT / "website").rglob("*.md")]:
        text = page.read_text(encoding="utf-8")
        found.update(dict.fromkeys(re.findall(r"```\w*\n(.*?)```", text, re.DOTALL)))
    for module in (ROOT / "tests").rglob("*.py"):
        for node in ast.walk(ast.parse(module.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                found[node.value] = None
    return [source for source in found if _written(source)]


def test_every_sample_and_starter_is_the_same() -> None:
    paths = [
        *_architectures(ROOT / "samples"),
        *_architectures(ROOT / "src" / "c4studio" / "templates"),
    ]
    problems, refused, equal = _compare(paths)
    assert not problems, "\n".join(problems)
    names = {path.relative_to(ROOT).as_posix(): why for path, why in refused.items()}
    assert names.keys() == SAMPLES_REFUSED.keys(), names
    for name, why in names.items():
        assert SAMPLES_REFUSED[name] in why
    assert equal >= 220


def test_every_fixture_is_the_same() -> None:
    problems, _, equal = _compare(_architectures(ROOT / "tests" / "fixtures"))
    assert not problems, "\n".join(problems)
    assert equal


def test_every_workspace_in_the_docs_and_tests_is_the_same(tmp_path: Path) -> None:
    paths = []
    for number, source in enumerate(_in_docs_and_tests()):
        # A folder each: a file beside one must not be read as its include.
        folder = tmp_path / str(number)
        folder.mkdir()
        path = folder / ("w.json" if source.lstrip().startswith("{") else "w.dsl")
        path.write_text(source, encoding="utf-8")
        paths.append(path)
    problems, _, equal = _compare(paths)
    assert not problems, "\n".join(
        f"{problem}\n{Path(problem.split(' ')[0].rstrip(':')).read_text('utf-8')}"
        for problem in problems[:5]
    )
    assert equal >= 190


def test_calm_views_leave_out_the_same_relationships(tmp_path: Path) -> None:
    shop = ROOT / "samples" / "online-shop" / "shop.architecture.json"
    architecture = json.loads(shop.read_text("utf-8"))
    connects = [
        r for r in architecture["relationships"] if "connects" in r["relationship-type"]
    ]
    connects[0].setdefault("metadata", {})["c4studio.tags"] = ["Quiet"]
    # Two between one pair: a deployment draws a line while either is left.
    twin = {**copy.deepcopy(connects[0]), "unique-id": "twin", "metadata": {}}
    architecture["relationships"].append(twin)
    everything = [r["unique-id"] for r in architecture["relationships"]]
    terms = [*([x] for x in everything), ["tag:Quiet"], ["tag:Quiet", "twin"]]
    terms += [everything, ["nope"]]
    del architecture["metadata"]["c4studio.calm.theme"]
    architecture["metadata"]["c4studio.calm.views"] = [
        {"key": f"{kind}-{n}", "type": kind, "exclude": term}
        for kind in ("landscape", "containers", "deployment")
        for n, term in enumerate(terms)
    ]
    path = tmp_path / "shop.architecture.json"
    path.write_text(json.dumps(architecture), "utf-8")
    problems, refused, equal = _compare([path])
    assert not problems, "\n".join(problems)
    assert not refused
    assert equal >= 3 * len(terms)


@pytest.mark.parametrize(
    "theme",
    ["theme default", 'theme "https://x.test/t.json"', 'theme "gone.json"', "theme x"],
)
def test_a_theme_that_cannot_be_had_is_left_out(
    theme: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(themes, "_fetch", lambda url: Styles())
    path = tmp_path / "w.dsl"
    shop = (ROOT / "samples" / "online-shop" / "workspace.dsl").read_text("utf-8")
    path.write_text(shop.replace("views {", f"views {{\n{theme}", 1), "utf-8")
    given = _given(path)
    given["files"] = {**dict.fromkeys(given["files"]), "gone.json": None}
    browser = _run([given])[0]
    assert browser["views"]
    assert _differences(_python(path), browser) == []


def test_the_comparison_sees_a_difference() -> None:
    shop = ROOT / "samples" / "online-shop" / "workspace.dsl"
    python = _python(shop)
    changed = copy.deepcopy(python)
    assert _differences(python, changed) == []
    changed["views"][0]["payload"]["nodes"][0]["data"]["color"] = "#000001"
    del changed["views"][1]["payload"]["edges"][0]["label"]
    changed["views"][2]["payload"]["edges"].pop()
    assert len(_differences(python, changed)) == 3
