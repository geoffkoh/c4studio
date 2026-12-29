"""``samples/README.md`` lists every sample, and tells the truth (PP-392)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from c4studio.lint.model import ModelIndex
from c4studio.sources import load_workspace

SAMPLES = Path(__file__).resolve().parent.parent.parent / "samples"
CATALOGUE = (SAMPLES / "README.md").read_text(encoding="utf-8")

#: A row of a sample table: the folder or file it links to, its elements and views.
ROWS = {
    folder.rstrip("/"): (int(elements), int(views))
    for folder, elements, views in re.findall(
        r"^\| \[[^\]]+\]\(([^)]+)\) \|.*\| (\d+) \| (\d+) \|$", CATALOGUE, re.MULTILINE
    )
}


def _source(folder: Path) -> Path:
    """The one file in a sample that opens as a model."""
    if folder.is_file():
        return folder
    [source] = [*folder.glob("workspace.dsl"), *folder.glob("*.architecture.json")]
    return source


def _samples() -> list[str]:
    folders = [
        *(SAMPLES / "structurizr").glob("*/*"),
        *(SAMPLES / "calm" / "start-here").iterdir(),
    ]
    # Two folders with a model in each language, so their rows are files.
    both = [
        path
        for name in ("notation", "online-shop")
        for pattern in ("*.dsl", "*.architecture.json")
        for path in (SAMPLES / name).glob(pattern)
    ]
    found = [*(p for p in folders if p.is_dir()), *both]
    return sorted(p.relative_to(SAMPLES).as_posix() for p in found)


def test_every_sample_is_listed() -> None:
    assert sorted(ROWS) == _samples()


@pytest.mark.parametrize("sample", _samples())
def test_a_sample_is_the_size_it_says(sample: str) -> None:
    workspace = load_workspace(_source(SAMPLES / sample))
    size = len(ModelIndex(workspace).elements), len(workspace.views)
    assert ROWS[sample] == size


def test_every_link_leads_somewhere() -> None:
    links = [
        link
        for link in re.findall(r"\]\(([^)]+)\)", CATALOGUE)
        if not link.startswith("https://")
    ]
    assert links
    assert [link for link in links if not (SAMPLES / link).exists()] == []


def test_internet_banking_is_the_same_model_in_both_languages() -> None:
    dsl, calm = (
        ModelIndex(
            load_workspace(_source(SAMPLES / f"{lang}/start-here/internet-banking"))
        )
        for lang in ("structurizr", "calm")
    )

    def lines(index: ModelIndex) -> set[tuple[str, str, str, str | None]]:
        return {
            (
                index.by_id[r.source_id].name,
                index.by_id[r.destination_id].name,
                r.description or "",
                r.technology or None,
            )
            for r in index.relationships
            if not r.derived  # one c4studio works out from another
        }

    assert {(e.name, e.description) for e in dsl.elements} == {
        (e.name, e.description) for e in calm.elements
    }
    assert lines(dsl) == lines(calm)
