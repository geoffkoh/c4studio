"""The notation samples use everything ``c4studio.*`` can draw (PP-388).

``samples/notation/`` is the reference for a house notation: a workspace in DSL,
the same said in CALM metadata, and one theme that gives both their look. The
settings come from the tables the code reads them with, so a new one fails
here until the samples show it.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

import pytest

from c4studio.graph.notation import (
    ELEMENT_MARKS,
    ELEMENT_STYLE,
    GLYPH,
    OWN_SHAPES,
    RELATIONSHIP_MARKS,
    RELATIONSHIP_STYLE,
    TYPE,
    VIEW_SETTINGS,
    WORKSPACE_SETTINGS,
    Setting,
)
from c4studio.graph.panels import panel_sets
from c4studio.graph.react_flow import react_flow_graph
from c4studio.lint import lint
from c4studio.lint.model import ModelIndex
from c4studio.models import Workspace
from c4studio.publish.records import load_records
from c4studio.publish.site import badge_uses
from c4studio.sources import load_workspace
from c4studio.themes import theme_styles

SAMPLES = Path(__file__).parents[2] / "samples"
DSL = SAMPLES / "notation/workspace.dsl"
CALM = SAMPLES / "notation/payments-hub.architecture.json"


def _payloads(path: Path) -> dict[str, dict[str, Any]]:
    workspace = load_workspace(path)
    return {view.key: react_flow_graph(workspace, view) for view in workspace.views}


@pytest.fixture(scope="module")
def dsl() -> dict[str, dict[str, Any]]:
    return _payloads(DSL)


@pytest.fixture(scope="module")
def calm() -> dict[str, dict[str, Any]]:
    return _payloads(CALM)


def _drawn(
    payloads: Mapping[str, dict[str, Any]], kind: str, place: str
) -> Iterator[dict[str, Any]]:
    """What reaches the renderers: every box's or line's ``place``."""
    for payload in payloads.values():
        for item in payload[kind]:
            yield item.get("data", item).get(place, {})


def _unused(
    payloads: Mapping[str, dict[str, Any]],
    kind: str,
    place: str,
    settings: tuple[Setting, ...],
) -> set[str]:
    if place == "notation":
        # A style's sign and type are drawn with the element's own marks.
        settings = tuple(s for s in settings if s not in (GLYPH, TYPE))
    shown = {field for found in _drawn(payloads, kind, place) for field in found}
    return {s.key for s in settings if s.field not in shown}


@pytest.mark.parametrize("path", [DSL, CALM], ids=lambda p: p.name)
def test_the_samples_are_clean(path: Path) -> None:
    workspace = load_workspace(path)
    assert workspace.diagnostics == []
    assert [d for d in lint(workspace) if d.code == "invalid-notation"] == []


def test_every_setting_is_drawn_from_dsl(dsl: dict[str, dict[str, Any]]) -> None:
    assert _unused(dsl, "nodes", "notation", ELEMENT_STYLE) == set()
    assert _unused(dsl, "nodes", "marks", ELEMENT_MARKS) == set()
    assert _unused(dsl, "edges", "notation", RELATIONSHIP_STYLE) == set()
    assert _unused(dsl, "edges", "marks", RELATIONSHIP_MARKS) == set()


def test_every_setting_is_drawn_from_calm(calm: dict[str, dict[str, Any]]) -> None:
    assert _unused(calm, "nodes", "notation", ELEMENT_STYLE) == set()
    assert _unused(calm, "nodes", "marks", ELEMENT_MARKS) == set()
    assert _unused(calm, "edges", "notation", RELATIONSHIP_STYLE) == set()
    assert _unused(calm, "edges", "marks", RELATIONSHIP_MARKS) == set()


def test_every_shape_and_sign_is_drawn(dsl: dict[str, dict[str, Any]]) -> None:
    shapes = {found.get("shape") for found in _drawn(dsl, "nodes", "notation")}
    assert set(OWN_SHAPES) <= shapes
    signs = {
        sign
        for found in _drawn(dsl, "nodes", "marks")
        for sign in found.get("glyph", {}).values()
    }
    assert signs == {"?", "hourglass", "cross", "+", "~", "-"}
    heads = {found.get("arrowhead") for found in _drawn(dsl, "edges", "notation")}
    assert {"filled", "open", "hollow", "none"} <= heads
    ends = {found.get("initiator") for found in _drawn(dsl, "edges", "marks")}
    assert {"source", "target"} <= ends


def test_the_views_the_notation_was_asked_for() -> None:
    workspace: Workspace = load_workspace(DSL)
    assert {view.key for view in workspace.views} == {
        "Context",
        "Containers",
        "Deployment",
        "Traceability",
        "Process",
        "Functions",
        "Today",
        "Interim",
        "Target",
        "Retiring",
    }
    [panels] = panel_sets(workspace)
    assert [view.key for view in panels.views] == ["Today", "Interim", "Target"]
    written = {**workspace.properties}
    for view in workspace.views:
        written.update(view.properties)
    assert {setting.key for setting in VIEW_SETTINGS} <= written.keys()
    whole = {setting.key for setting in WORKSPACE_SETTINGS}
    assert whole <= workspace.properties.keys()
    assert whole <= load_workspace(CALM).properties.keys()


def test_calm_defines_the_views_it_does_not_get() -> None:
    workspace = load_workspace(CALM)
    assert {view.key for view in workspace.views} == {
        "landscape",
        "context-hub",
        "containers-hub",
        "change",
        "retiring",
        "deployment",
        "traceability",
        "process",
    }


@pytest.mark.parametrize(
    ("theirs", "ours"),
    [
        ("containers-hub", "Containers"),
        ("traceability", "Traceability"),
        ("retiring", "Retiring"),
        ("process", "Process"),
    ],
)
def test_the_same_boxes_and_zones_from_either_language(
    theirs: str,
    ours: str,
    dsl: dict[str, dict[str, Any]],
    calm: dict[str, dict[str, Any]],
) -> None:
    def boxes(payload: dict[str, Any]) -> set[tuple[str, str]]:
        names = {node["id"]: node["data"]["label"] for node in payload["nodes"]}
        return {
            (name, names.get(node.get("parentId", ""), ""))
            for node in payload["nodes"]
            for name in [names[node["id"]]]
        }

    assert boxes(calm[theirs]) == boxes(dsl[ours])


@pytest.mark.parametrize("language", ["dsl", "calm"])
def test_one_view_is_about_what_retires(
    language: str, request: pytest.FixtureRequest
) -> None:
    payloads = request.getfixturevalue(language)
    lit = {
        key: {n["data"]["label"] for n in found["nodes"] if "muted" not in n["data"]}
        for key, found in payloads.items()
        if any("muted" in item for item in (*found["edges"],))
    }
    assert list(lit.values()) == [{"Core banking", "Payments batch", "Card network"}]


def test_only_the_change_view_marks_what_changed(
    calm: dict[str, dict[str, Any]],
) -> None:
    marked = {
        key
        for key, payload in calm.items()
        for node in payload["nodes"]
        if "change" in node["data"].get("marks", {}).get("glyph", {})
    }
    assert marked == {"change"}


def test_a_box_is_drawn_the_same_from_either_language(
    dsl: dict[str, dict[str, Any]], calm: dict[str, dict[str, Any]]
) -> None:
    """The system context, box by box: the same style and the same marks."""

    def boxes(payload: dict[str, Any]) -> dict[str, Any]:
        same = ("background", "textColor", "stroke", "border", "notation", "marks")
        return {
            node["data"]["label"]: {key: node["data"].get(key) for key in same}
            for node in payload["nodes"]
        }

    assert boxes(calm["context-hub"]) == boxes(dsl["Context"])


def test_the_key_says_what_the_author_wrote(
    dsl: dict[str, dict[str, Any]], calm: dict[str, dict[str, Any]]
) -> None:
    """A CALM line's id and type are for the details card, not the key."""
    for payload in (dsl["Containers"], calm["containers-hub"]):
        first = payload["notes"][0]["relationships"][0]
        assert first["properties"] == {"Volume": "4 million a day"}


def test_both_languages_use_the_one_theme() -> None:
    folder = DSL.parent
    assert CALM.parent == folder
    assert [p.name for p in folder.glob("*.theme.json")] == ["notation.theme.json"]
    styles = [theme_styles(load_workspace(path)) for path in (DSL, CALM)]
    assert styles[0].element_styles and styles[0].relationship_styles
    assert styles[0] == styles[1]


def test_every_badge_has_a_record_in_both() -> None:
    """``records.json`` explains every badge, and has none left over."""
    ids = {r.id for r in load_records(DSL.with_name("records.json"))}
    for path in (DSL, CALM):
        uses = badge_uses(ModelIndex(load_workspace(path)))
        assert {use.text for use in uses.values()} == ids


def test_both_have_the_documentation_and_decisions() -> None:
    dsl, calm = (load_workspace(path).documentation for path in (DSL, CALM))
    assert [s.title for s in dsl.sections] == [s.title for s in calm.sections]
    assert [d.title for d in dsl.decisions] == [d.title for d in calm.decisions]
    assert len(dsl.sections) == 3
    assert len(dsl.decisions) == 3
