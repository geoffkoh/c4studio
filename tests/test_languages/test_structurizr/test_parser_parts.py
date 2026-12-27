"""The parser is one class per part of the language, put together (PP-355)."""

from __future__ import annotations

from collections import defaultdict

from c4studio.languages.structurizr.dsl.workspace import _Parser


def test_no_two_parts_define_the_same_name() -> None:
    """Python would keep one and drop the other without a word."""
    owners: dict[str, list[str]] = defaultdict(list)
    for part in _Parser.__mro__[:-1]:
        for name in vars(part):
            if not name.startswith("__"):
                owners[name].append(part.__name__)
    assert len(owners) > 80
    assert {name: who for name, who in owners.items() if len(who) > 1} == {}


def test_every_directive_has_its_handler() -> None:
    """``_parse_directive`` finds a handler by its name, so one that is
    misspelt or in a part left out would read as an unknown directive."""
    handlers = {
        name.removeprefix("_directive_")
        for name in dir(_Parser)
        if name.startswith("_directive_")
    }
    assert handlers == {
        "adrs",
        "decisions",
        "docs",
        "element",
        "elements",
        "identifiers",
        "impliedrelationships",
        "relationship",
        "relationships",
    }
