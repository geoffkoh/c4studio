"""The tutorials build ``samples/online-shop/``, so the two must agree (PP-422)."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest

from c4studio.lint.model import ModelIndex
from c4studio.sources import load_workspace

ROOT = Path(__file__).resolve().parent.parent.parent
SHOP = ROOT / "samples" / "online-shop"
CONTENT = ROOT / "website" / "content"

_BLOCK = re.compile(r"^```(\w+)\n(.*?)^```$", re.MULTILINE | re.DOTALL)
_FILE = re.compile(r"as `([^`]+)`:\n\n```\w+\n(.*?)^```$", re.MULTILINE | re.DOTALL)


def _page(name: str) -> str:
    return (CONTENT / name).read_text(encoding="utf-8")


def _files() -> list[tuple[str, str]]:
    """Every whole file a tutorial tells the reader to save, but the CALM
    architecture, which that tutorial goes on to add to."""
    return [
        (name.removeprefix("shop/"), text)
        for page in ("tutorial-calm.md", "tutorial-publishing.md")
        for name, text in _FILE.findall(_page(page))
        if not name.endswith(".architecture.json")
    ]


@pytest.mark.parametrize(("name", "text"), _files(), ids=[n for n, _ in _files()])
def test_a_file_in_a_tutorial_is_the_sample_s(name: str, text: str) -> None:
    assert (SHOP / name).read_text(encoding="utf-8") == text


def test_the_publishing_tutorial_writes_every_text_file() -> None:
    shown = {name for name, _ in _files()}
    for folder in ("docs", "decisions", "requirements"):
        for path in (SHOP / folder).glob("*.md"):
            assert path.relative_to(SHOP).as_posix() in shown


def _built_by_the_calm_tutorial() -> dict[str, Any]:
    """The architecture its steps add up to."""
    blocks = [text for kind, text in _BLOCK.findall(_page("tutorial-calm.md"))]
    built: dict[str, Any] = {}
    for text in blocks:
        if text.startswith('"'):  # a key to add: flows, or a node's controls
            part = json.loads("{" + text + "}")
            if "controls" in part:
                next(n for n in built["nodes"] if n["unique-id"] == "db").update(part)
            elif "c4studio.calm.views" in part:
                built["metadata"].update(part)
            else:
                built.update(part)
        elif text.startswith("{"):
            part = json.loads(text)
            if "nodes" in part:
                built = part
            elif "node-type" in part:
                built["nodes"].append(part)
            elif "relationship-type" in part:
                built["relationships"].append(part)
            elif "c4studio.calm.theme" in part:
                built["metadata"].update(part)
    return built


def _by_id(items: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {item["unique-id"]: item for item in items}


def test_the_calm_tutorial_adds_up_to_the_sample() -> None:
    sample = json.loads((SHOP / "shop.architecture.json").read_text(encoding="utf-8"))
    # What the publishing tutorial adds.
    for key in ("c4studio.calm.docs", "c4studio.calm.adrs"):
        del sample["metadata"][key]
    del sample["metadata"]["c4studio.publish.template"]
    for item in [*sample["nodes"], *sample["relationships"]]:
        metadata = item.get("metadata", {})
        if metadata.pop("c4studio.badges", None) and not metadata:
            del item["metadata"]

    built = _built_by_the_calm_tutorial()
    for part in ("nodes", "relationships", "flows"):
        assert _by_id(built[part]) == _by_id(sample[part])
    assert built["metadata"] == sample["metadata"]


def test_both_languages_have_the_same_shop() -> None:
    dsl, calm = (
        load_workspace(SHOP / name)
        for name in ("workspace.dsl", "shop.architecture.json")
    )
    names = [
        {e.name for e in ModelIndex(w).elements if "Instance" not in type(e).__name__}
        for w in (dsl, calm)
    ]
    assert names[0] == names[1]
    for workspace in (dsl, calm):
        assert workspace.diagnostics == []
        assert workspace.documentation is not None
        assert [s.title for s in workspace.documentation.sections] == [
            "Overview",
            "How a checkout works",
        ]
        assert [d.status.split()[0] for d in workspace.documentation.decisions] == [
            "Superseded",
            "Accepted",
        ]


def test_a_part_with_no_system_goes_in_the_stand_in(tmp_path: Path) -> None:
    """What step 2 of the CALM tutorial says the reader sees half way."""
    built = _built_by_the_calm_tutorial()
    built["relationships"] = []
    del built["flows"], built["metadata"]["c4studio.calm.views"]
    path = tmp_path / "shop.architecture.json"
    path.write_text(json.dumps(built), encoding="utf-8")
    elements = ModelIndex(load_workspace(path)).elements
    assert [e.id for e in elements if e.name == "Acme Shop"] == [
        "calm:architecture",
        "shop",
    ]
