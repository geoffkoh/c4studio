"""Tests for the bang-directive dispatcher and the parse-warnings channel."""

import pytest

from c4studio.languages.structurizr.dsl import UnsupportedFeatureWarning, parse_dsl
from c4studio.languages.structurizr.json_writer import workspace_to_json


def test_identifiers_directive_is_consumed_silently() -> None:
    dsl = """
    workspace "W" {
        !identifiers hierarchical
        model {
            u = person "User"
            s = softwareSystem "S"
            u -> s "Uses"
        }
    }
    """
    ws = parse_dsl(dsl)
    assert len(ws.people) == 1
    assert len(ws.software_systems) == 1
    assert len(ws.relationships) == 1
    assert ws.parse_warnings == []


def test_unknown_directive_with_argument_warns_and_skips() -> None:
    dsl = """
    workspace "W" {
        model {
            !someUnknownDirective false
            u = person "User"
            s = softwareSystem "S"
            u -> s "Uses"
        }
    }
    """
    with pytest.warns(UnsupportedFeatureWarning, match="someUnknownDirective"):
        ws = parse_dsl(dsl)
    assert len(ws.people) == 1
    assert len(ws.relationships) == 1
    assert any("someUnknownDirective" in w for w in ws.parse_warnings)


def test_unknown_directive_with_block_is_skipped() -> None:
    dsl = """
    workspace "W" {
        model {
            u = person "User"
            !plugin com.example.Plugin {
                key value
            }
            s = softwareSystem "S"
        }
    }
    """
    with pytest.warns(UnsupportedFeatureWarning, match="plugin"):
        ws = parse_dsl(dsl)
    assert [p.name for p in ws.people] == ["User"]
    assert [s.name for s in ws.software_systems] == ["S"]


def test_unknown_directive_inside_views_and_view_body() -> None:
    dsl = """
    workspace "W" {
        model {
            s = softwareSystem "S"
        }
        views {
            !script groovy {
                foo bar
            }
            systemContext s "ctx" {
                !unknownViewDirective
                include *
            }
        }
    }
    """
    with pytest.warns(UnsupportedFeatureWarning):
        ws = parse_dsl(dsl)
    assert len(ws.views) == 1
    assert ws.views[0].key == "ctx"
    assert ws.views[0].include_all is True


def test_parse_warnings_empty_by_default() -> None:
    dsl = """
    workspace "W" {
        model {
            u = person "User"
        }
    }
    """
    ws = parse_dsl(dsl)
    assert ws.parse_warnings == []


def test_parse_warnings_not_included_in_json_export() -> None:
    dsl = """
    workspace "W" {
        model {
            !plugin com.example.Plugin
            u = person "User"
        }
    }
    """
    with pytest.warns(UnsupportedFeatureWarning):
        ws = parse_dsl(dsl)
    assert ws.parse_warnings
    data = workspace_to_json(ws)
    assert "parse_warnings" not in data
    assert "parseWarnings" not in data


RELATIONSHIP_DIRECTIVE = """
workspace "W" {{
    model {{
        a = softwareSystem "A"
        b = softwareSystem "B"
        r = a -> b "x"
        !relationship {ref} {{
            {body}
        }}
    }}
}}
"""


def test_relationship_directive_applies_the_model_item_vocabulary() -> None:
    """`!relationship <alias>` is not a no-op — it never was.

    Reported as doing nothing, on the strength of a `technology` line. The
    directive works; `technology` is simply not one of the four properties a
    relationship block accepts, here or upstream.
    """
    ws = parse_dsl(
        RELATIONSHIP_DIRECTIVE.format(
            ref="r",
            body='tags "bulk"\n            url "https://example.com"\n'
            '            properties { "k" "v" }',
        )
    )

    [rel] = ws.relationships
    assert rel.tags == ["bulk"]
    assert rel.url == "https://example.com"
    assert rel.properties == {"k": "v"}
    assert ws.diagnostics == []


def test_relationship_technology_is_reported_rather_than_dropped() -> None:
    """The silence is the bug, not the ignoring.

    A relationship block is a ModelItemDslContext upstream, which gates
    exactly tags/url/properties/perspectives — so ignoring `technology` is
    correct. Dropping it without a word is what made the whole directive
    look broken.
    """
    with pytest.warns(UnsupportedFeatureWarning):
        ws = parse_dsl(RELATIONSHIP_DIRECTIVE.format(ref="r", body='technology "grpc"'))

    [diagnostic] = ws.diagnostics
    assert diagnostic.code == "unknown-relationship-property"
    assert "technology" in diagnostic.message
    # The message has to say where technology *does* go, or the reader is
    # left with a rejection and no route forward.
    assert "!relationships" in diagnostic.message
    assert ws.relationships[0].technology == ""


def test_unknown_relationship_alias_is_reported() -> None:
    """A typo'd alias used to be indistinguishable from a directive applied."""
    with pytest.warns(UnsupportedFeatureWarning):
        ws = parse_dsl(RELATIONSHIP_DIRECTIVE.format(ref="typo", body='tags "bulk"'))

    [diagnostic] = ws.diagnostics
    assert diagnostic.code == "unknown-relationship-alias"
    # Naming the aliases that *are* in scope is most of the value: the usual
    # cause is referring to a relationship that was never given an alias.
    assert "'r'" in diagnostic.message or "r" in diagnostic.message
    assert ws.relationships[0].tags == []
