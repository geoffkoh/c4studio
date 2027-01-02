"""Text edits to a Structurizr theme file (PP-324).

Each edit changes only its place, so a hand-formatted theme stays as its
author wrote it, and every result is still a valid theme.
"""

from __future__ import annotations

import json

import pytest

from c4studio.languages.calm.theme_edit import (
    add_rule,
    add_theme_reference,
    new_theme,
    rule_locations,
    set_property,
)
from c4studio.languages.shared.style_values import StyleEditError
from c4studio.themes import parse_theme

THEME = """{
  "name": "house",
  "elements": [
    {
      "tag": "CALM:service",
      "background": "#000000"
    }
  ]
}
"""


def test_a_property_is_changed_in_place() -> None:
    edited = set_property(THEME, "element", "CALM:service", "background", "#11AA22")
    assert edited == THEME.replace("#000000", "#11aa22")


def test_a_new_property_lines_up_with_the_others() -> None:
    edited = set_property(THEME, "element", "CALM:service", "color", "#ffffff")
    assert '      "background": "#000000",\n      "color": "#ffffff"\n' in edited
    assert parse_theme(edited).element_styles[0].color == "#ffffff"


@pytest.mark.parametrize(
    "theme",
    [
        THEME,
        '{"elements": [{"tag": "CALM:service", "background": "#000000"}]}',
        '{"elements": [{"background": "#000000", "tag": "CALM:service"}]}',
        '{"elements": [{"background": "#000000"  ,  "tag": "CALM:service"}]}',
    ],
)
def test_a_removed_property_leaves_valid_json(theme: str) -> None:
    edited = set_property(theme, "element", "CALM:service", "background", None)
    assert json.loads(edited)["elements"] == [{"tag": "CALM:service"}]


def test_a_rule_is_added_after_the_others() -> None:
    edited = add_rule(THEME, "element", "CALM:database", "stroke", "#123456")
    rules = json.loads(edited)["elements"]
    assert rules[-1] == {"tag": "CALM:database", "stroke": "#123456"}
    assert edited.startswith(THEME[: THEME.index("    }")])


def test_a_relationship_rule_starts_the_list_it_needs() -> None:
    edited = add_rule(
        '{"name": "t"}', "relationship", "Relationship", "style", "dashed"
    )
    assert json.loads(edited)["relationships"] == [
        {"tag": "Relationship", "style": "Dashed"}
    ]


def test_the_last_rule_for_a_tag_is_the_one_edited() -> None:
    theme = '{"elements": [{"tag": "A", "color": "#000000"}, {"tag": "A", "color": "#111111"}]}'
    edited = json.loads(set_property(theme, "element", "A", "color", "#222222"))
    assert [r["color"] for r in edited["elements"]] == ["#000000", "#222222"]


def test_bad_values_and_missing_rules_are_refused() -> None:
    with pytest.raises(StyleEditError):
        set_property(THEME, "element", "CALM:service", "background", "red")
    with pytest.raises(StyleEditError):
        set_property(THEME, "element", "CALM:nothing", "background", "#000000")
    with pytest.raises(StyleEditError):
        add_rule("{ not json", "element", "A", "color", "#000000")


def test_an_icons_position_is_spelled_as_a_theme_does() -> None:
    edited = add_rule(THEME, "element", "A", "iconPosition", "left")
    assert json.loads(edited)["elements"][-1] == {"tag": "A", "iconPosition": "Left"}


def test_a_new_theme_and_its_reference() -> None:
    assert json.loads(new_theme("t", "element", "A", "icon", "icons/a.svg")) == {
        "name": "t",
        "elements": [{"tag": "A", "icon": "icons/a.svg"}],
    }
    for architecture, expected in [
        ('{\n  "nodes": []\n}', {"c4studio.calm.theme": "t.json"}),
        (
            '{"nodes": [], "metadata": {"a": 1}}',
            {"a": 1, "c4studio.calm.theme": "t.json"},
        ),
        (
            '{"nodes": [], "metadata": [{"a": 1}]}',
            [{"a": 1}, {"c4studio.calm.theme": "t.json"}],
        ),
    ]:
        edited = add_theme_reference(architecture, "c4studio.calm.theme", "t.json")
        assert json.loads(edited)["metadata"] == expected


def test_rules_are_located_by_line() -> None:
    assert rule_locations(THEME) == [("element", "CALM:service", 5)]
    assert rule_locations("{ nope") == []
