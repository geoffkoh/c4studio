"""How text becomes tokens, and what one bad statement costs (PP-348)."""

from __future__ import annotations

from pathlib import Path

import pytest
from click.testing import CliRunner

from c4studio.cli.main import cli
from c4studio.languages.structurizr.dsl import (
    ParseError,
    UnsupportedFeatureWarning,
    parse_dsl,
    parse_dsl_file,
)
from c4studio.models import Workspace


def _model(body: str, before: str = "") -> Workspace:
    return parse_dsl(f"workspace {{\n{before}\nmodel {{\n{body}\n}}\n}}\n")


# --- names and strings ----------------------------------------------------


def test_an_identifier_may_have_hyphens() -> None:
    ws = _model(
        'web-app = softwareSystem "Web"\ndb-1 = softwareSystem "DB"\n'
        'web-app->db-1 "reads"'
    )
    assert [s.id for s in ws.software_systems] == ["web-app", "db-1"]
    [rel] = ws.relationships
    assert (rel.source_id, rel.destination_id) == ("web-app", "db-1")


def test_quotes_and_line_breaks_are_unescaped() -> None:
    ws = _model(r'a = person "The \"boss\"" "Says \"hi\"\nand leaves"')
    [person] = ws.people
    assert person.name == 'The "boss"'
    assert person.description == 'Says "hi"\nand leaves'


def test_an_escaped_quote_survives_a_constant() -> None:
    ws = _model('a = person "${WHO}"', before=r'!const WHO "The \"boss\""')
    assert ws.people[0].name == 'The "boss"'


def test_an_unquoted_address_is_one_value() -> None:
    ws = _model(
        'a = softwareSystem "A" {\nurl https://example.com/a?b=c#d\n'
        "properties {\nhome https://example.com/x // a note\n}\n}"
    )
    [system] = ws.software_systems
    assert system.url == "https://example.com/a?b=c#d"
    assert system.properties["home"] == "https://example.com/x"


def test_a_missing_quote_ends_with_its_line() -> None:
    with pytest.warns(UnsupportedFeatureWarning, match="closing quote"):
        ws = _model('a = person "Ann\nb = person "Bob"')
    assert [p.name for p in ws.people] == ["Ann", "Bob"]
    [found] = ws.diagnostics
    assert (found.line, found.code) == (4, "unterminated-string")


@pytest.mark.parametrize("change", [str, lambda t: "﻿" + t.replace("\n", "\r\n")])
def test_windows_text_reads_the_same(change) -> None:  # type: ignore[no-untyped-def]
    text = 'workspace {\nmodel {\na = person "A" """\n  One\n  Two\n"""\n}\n}\n'
    assert parse_dsl(change(text)).people[0].description == "One\nTwo"


# --- constants and scripts ------------------------------------------------


def test_a_constant_may_use_the_ones_before_it() -> None:
    ws = _model(
        'a = person "${FULL}"', before='!const FIRST "Ann"\n!const FULL "${FIRST} Lee"'
    )
    assert ws.people[0].name == "Ann Lee"


def test_a_variable_has_the_value_it_was_last_given() -> None:
    ws = _model('!var N "One"\na = person "${N}"\n!var N "Two"\nb = person "${N}"')
    assert [p.name for p in ws.people] == ["One", "Two"]


def test_redefining_a_constant_names_its_line() -> None:
    with pytest.raises(ParseError) as caught:
        _model("", before='!const A "1"\n!const A "2"')
    assert caught.value.line == 3


@pytest.mark.parametrize(
    "script",
    [
        "// don't stop here\nx = 1",
        "/* it's { */",
        "s = '{'\nt = \"}\"",
        "s = '''\nit's {\n'''",
        "if (x) {\n  y()\n}",
    ],
)
def test_a_script_ends_where_it_ends(script: str) -> None:
    with pytest.warns(UnsupportedFeatureWarning):
        ws = _model(f'!script groovy {{\n{script}\n}}\na = person "A"')
    assert [p.name for p in ws.people] == ["A"]


# --- recovery -------------------------------------------------------------


@pytest.mark.parametrize("block", ['group "G" {', 'deploymentEnvironment "Live" {'])
def test_a_mistake_in_a_block_costs_only_its_statement(block: str) -> None:
    with pytest.raises(ParseError) as caught:
        _model(f'{block}\na -> 5\nb = person "B"\nc -> 5\n}}\nd -> 5')
    assert [d.line for d in caught.value.diagnostics] == [5, 7, 9]


def test_a_mistake_in_the_views_leaves_the_rest_checked() -> None:
    with pytest.raises(ParseError) as caught:
        parse_dsl(
            'workspace {\nmodel {\na = softwareSystem "A"\n}\nviews {\n'
            "dynamic * {\na -> 5\na -> 5\n}\nsystemLandscape {\ninclude *\n}\n"
            "dynamic * {\na -> 5\n}\n}\n}\n"
        )
    assert [d.line for d in caught.value.diagnostics] == [7, 8, 14]


def test_a_statement_that_fails_inside_its_own_block_is_skipped_whole() -> None:
    """Its closing brace used to end the model, and hide what followed."""
    with pytest.raises(ParseError) as caught:
        _model('group "G" {\nenterprise {\n}\n}\na -> 5 {\nb = person "B"\n}\nc -> 5')
    assert [d.line for d in caught.value.diagnostics] == [8, 11]


# --- files ----------------------------------------------------------------


def test_a_file_that_is_not_utf8_is_a_parse_error(tmp_path: Path) -> None:
    source = tmp_path / "w.dsl"
    source.write_text('workspace "Café" {\n}\n', encoding="latin-1")
    with pytest.raises(ParseError, match="utf-8"):
        parse_dsl_file(source)
    result = CliRunner().invoke(cli, ["check", str(source)])
    assert result.exit_code == 1
    assert "utf-8" in result.output
    assert not isinstance(result.exception, UnicodeDecodeError)


def test_the_cli_says_a_warning_once(tmp_path: Path) -> None:
    source = tmp_path / "w.dsl"
    source.write_text("workspace {\nmodel {\n!foo bar\n}\n}\n", encoding="utf-8")
    result = CliRunner().invoke(cli, ["check", str(source)])
    assert result.output.count("!foo") == 1
