"""JSON pointer → line and column (PP-287)."""

from __future__ import annotations

import json
import random
from pathlib import Path
from typing import Any

import pytest

from c4studio.languages.calm.locator import (
    Locator,
    dotted,
    format_pointer,
    parse_pointer,
)

RECORDED = Path(__file__).parents[2] / "fixtures" / "calm" / "recorded" / "validate"
SAMPLES = Path(__file__).parents[3] / "samples" / "calm" / "finos"


def _pointers(value: Any, here: tuple[str, ...] = ()) -> list[tuple[str, ...]]:
    found = [here]
    if isinstance(value, dict):
        for key, child in value.items():
            found += _pointers(child, (*here, key))
    elif isinstance(value, list):
        for index, child in enumerate(value):
            found += _pointers(child, (*here, str(index)))
    return found


def _at(value: Any, pointer: tuple[str, ...]) -> Any:
    for part in pointer:
        value = value[int(part)] if isinstance(value, list) else value[part]
    return value


def _random_json(rng: random.Random, depth: int = 0) -> Any:
    choice = rng.randrange(8 if depth < 4 else 5)
    if choice == 0:
        return rng.choice([True, False, None])
    if choice == 1:
        return rng.choice([0, -1, 3.5, 1e10, -2.5e-3, 42])
    if choice in (2, 3, 4):
        return "".join(rng.choice('ab "\\/\n\té€😀~') for _ in range(rng.randrange(6)))
    if choice in (5, 6):
        keys = ["a", "b/c", "d~e", "", "ünï", "a"]
        return {
            rng.choice(keys): _random_json(rng, depth + 1)
            for _ in range(rng.randrange(4))
        }
    return [_random_json(rng, depth + 1) for _ in range(rng.randrange(4))]


@pytest.mark.parametrize("seed", range(60))
@pytest.mark.parametrize("indent", [None, 2, "\t"])
def test_every_value_starts_where_the_locator_says(seed: int, indent: Any) -> None:
    """Property: decoding at each recorded offset yields the value there."""
    data = _random_json(random.Random(seed))
    text = json.dumps(data, indent=indent, ensure_ascii=seed % 2 == 0)
    locator = Locator(text)
    decoder = json.JSONDecoder()
    for pointer in _pointers(data):
        offset = locator.offset(pointer)
        assert offset is not None, pointer
        assert decoder.raw_decode(text, offset)[0] == _at(data, pointer)
        line, column = locator.position(pointer) or (0, 0)
        assert text.splitlines()[line - 1][column - 1 :].startswith(text[offset])


def test_duplicate_keys_keep_the_last_value_like_json_loads() -> None:
    text = '{"a": {"x": 1, "y": 2},\n "a": {"x": 3}}'
    locator = Locator(text)
    assert locator.position("/a/x") == (2, 13)
    assert locator.position("/a/y") is None


def test_text_that_cannot_be_scanned_locates_nothing() -> None:
    locator = Locator('{"a": 1} trailing')
    assert len(locator) == 0
    assert locator.position("/a") is None
    assert locator.nearest("/a") is None


def test_nearest_falls_back_to_the_enclosing_value() -> None:
    locator = Locator('{\n  "nodes": [\n    {"name": "x"}\n  ]\n}')
    assert locator.position("/nodes/0/unique-id") is None
    assert locator.nearest("/nodes/0/unique-id") == (3, 5)


def test_array_items_can_be_named_by_unique_id() -> None:
    text = '{"nodes": [{"unique-id": "a"},\n {"unique-id": "b", "name": "B"}]}'
    locator = Locator(text)
    assert locator.position("/nodes/b/name") == locator.position("/nodes/1/name")
    assert locator.position("/nodes/b/name") == (2, 29)
    assert locator.position("/nodes/zzz/name") is None


def test_pointer_helpers() -> None:
    assert parse_pointer("/a~1b/0/c~0d") == ("a/b", "0", "c~d")
    assert format_pointer(["a/b", 0, "c~d"]) == "/a~1b/0/c~0d"
    assert parse_pointer("") == ()
    assert dotted(["relationships", 3, "relationship-type", "connects"]) == (
        "relationships[3].relationship-type.connects"
    )
    assert dotted([]) == "(document)"


def _recorded_findings() -> list[tuple[str, dict[str, Any]]]:
    return [
        (path.stem, finding)
        for path in sorted(RECORDED.glob("*.json"))
        for finding in json.loads(path.read_text())["spectralSchemaValidationOutputs"]
        if "line_start" in finding
    ]


def _sample(stem: str) -> Path:
    [found] = [p for p in SAMPLES.rglob("*.json") if p.name.split(".")[0] == stem]
    return found


@pytest.mark.parametrize(("stem", "finding"), _recorded_findings())
def test_agrees_with_the_calm_cli(stem: str, finding: dict[str, Any]) -> None:
    """The CALM CLI's own positions (1-based lines, 0-based characters)."""
    locator = Locator(_sample(stem).read_text())
    assert locator.position(finding["path"]) == (
        finding["line_start"],
        finding["character_start"] + 1,
    )


def test_recorded_findings_exist() -> None:
    """Guard: the comparison above must not pass by having nothing to compare."""
    assert len(_recorded_findings()) >= 3
