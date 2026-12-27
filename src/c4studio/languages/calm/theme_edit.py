"""Recolour a CALM architecture through its theme file, as text (PP-324).

CALM has no styling of its own, and FINOS's tools reject fields they do not
know, so a colour chosen on the details card never goes into the
architecture: it goes into the Structurizr theme file the architecture
names with ``c4studio.calm.theme`` (``docs/calm-editing-plan.md``, E5).
That file may be shared with DSL workspaces, which read it through the same
loader.

As :mod:`c4studio.languages.structurizr.style_edit` does for DSL, every function takes a file's
text and returns new text, editing only the place that changes so the rest
of the file keeps its formatting. Nothing is written here. What cannot be
edited safely raises :class:`~c4studio.languages.shared.style_values.StyleEditError`.
"""

from __future__ import annotations

import json
import re
from typing import Any

from c4studio.languages.calm.locator import Locator
from c4studio.languages.shared.style_values import StyleEditError, check_value
from c4studio.line_ends import keeps_line_ends

#: The theme's array for each kind of rule.
ARRAYS = {"element": "elements", "relationship": "relationships"}

_DECODER = json.JSONDecoder()


def json_value(kind: str, prop: str, value: str | None) -> str | None:
    """A checked value as a theme file spells it: ``#rrggbb``, ``Dashed``, a path.

    Raises:
        StyleEditError: A property the card does not edit, or a bad value.
    """
    checked = check_value(kind, prop, value)
    if checked is None:
        return None
    # check_value spells it for the DSL, where an icon is quoted.
    return checked[1:-1] if prop == "icon" else checked


def _parse(text: str, what: str) -> Any:
    try:
        return json.loads(text)
    except ValueError as exc:
        raise StyleEditError(f"{what} is not valid JSON: {exc}") from exc


def _end(text: str, start: int) -> int:
    """Where the JSON value starting at ``start`` ends."""
    return _DECODER.raw_decode(text, start)[1]


def _indent_of(text: str, offset: int) -> str:
    line_start = text.rfind("\n", 0, offset) + 1
    return re.match(r"[ \t]*", text[line_start:]).group(0)  # type: ignore[union-attr]


def _insert_member(text: str, start: int, key: str, value: Any) -> str:
    """Add ``"key": value`` as the last member of the object at ``start``."""
    end = _end(text, start)
    close = end - 1
    inner = text[start + 1 : close]
    member = f"{json.dumps(key)}: {json.dumps(value)}"
    if not inner.strip():
        return text[: start + 1] + member + text[close:]
    last = start + 1 + len(inner.rstrip())
    if "\n" in text[start:end]:
        # One member per line: line up with the last one.
        indent = _indent_of(text, last - 1)
        return text[:last] + f",\n{indent}{member}" + text[last:]
    return text[:last] + f", {member}" + text[last:]


def _append_item(text: str, start: int, value: Any) -> str:
    """Add ``value`` as the last item of the array at ``start``."""
    end = _end(text, start)
    close = end - 1
    inner = text[start + 1 : close]
    item = json.dumps(value)
    if not inner.strip():
        if "\n" in text[start:end]:
            indent = _indent_of(text, close)
            return text[: start + 1] + f"\n{indent}  {item}\n{indent}" + text[close:]
        return text[: start + 1] + item + text[close:]
    last = start + 1 + len(inner.rstrip())
    if "\n" in text[start:end]:
        indent = _indent_of(text, last - 1)
        return text[:last] + f",\n{indent}{item}" + text[last:]
    return text[:last] + f", {item}" + text[last:]


def _remove_member(text: str, object_start: int, key: str, value_start: int) -> str:
    """Remove ``"key": value`` from the object at ``object_start``.

    Takes the comma before the member if there is one, else the one after
    it, so the object stays valid and the other members keep their lines.
    """
    value_end = _end(text, value_start)
    key_start = text.rfind(json.dumps(key), object_start, value_start)
    if key_start < 0:
        raise StyleEditError(f"could not find {key!r} to remove it")
    head = text[:key_start]
    if head.rstrip().endswith(","):
        comma = len(head.rstrip()) - 1
        return text[:comma] + text[value_end:]
    after = text[value_end:].lstrip()
    if after.startswith(","):
        return head + after[1:].lstrip()
    # The only member: leave the object empty.
    return text[: object_start + 1] + after


def _rule_index(data: Any, kind: str, tag: str) -> int | None:
    """The last rule for ``tag`` in the theme: the one that wins."""
    rules = data.get(ARRAYS[kind]) if isinstance(data, dict) else None
    if not isinstance(rules, list):
        return None
    found = None
    for index, rule in enumerate(rules):
        if isinstance(rule, dict) and rule.get("tag") == tag:
            found = index
    return found


def has_rule(text: str, kind: str, tag: str) -> bool:
    """Whether a theme's text has a rule for ``tag``; ``False`` if unreadable."""
    try:
        data = json.loads(text)
    except ValueError:
        return False
    return _rule_index(data, kind, tag) is not None


@keeps_line_ends
def set_property(text: str, kind: str, tag: str, prop: str, value: str | None) -> str:
    """Set (or, with ``None``, remove) a property of ``tag``'s last rule.

    Raises:
        StyleEditError: There is no rule for the tag, or the edit is unsafe.
    """
    written = json_value(kind, prop, value)
    data = _parse(text, "The theme file")
    index = _rule_index(data, kind, tag)
    if index is None:
        raise StyleEditError(f"the theme has no {kind} rule for {tag!r}")
    locator = Locator(text, data)
    array = ARRAYS[kind]
    rule_start = locator.offset((array, index))
    if rule_start is None:
        raise StyleEditError("the theme file could not be read for editing")
    value_start = locator.offset((array, index, prop))
    if written is None:
        if value_start is None:
            return text
        return _remove_member(text, rule_start, prop, value_start)
    if value_start is not None:
        return (
            text[:value_start] + json.dumps(written) + text[_end(text, value_start) :]
        )
    return _insert_member(text, rule_start, prop, written)


@keeps_line_ends
def add_rule(text: str, kind: str, tag: str, prop: str, value: str | None) -> str:
    """Add a rule for ``tag`` after every other, so it wins.

    Raises:
        StyleEditError: The theme cannot be read, or the value is bad.
    """
    written = json_value(kind, prop, value)
    rule: dict[str, str] = {"tag": tag}
    if written is not None:
        rule[prop] = written
    data = _parse(text, "The theme file")
    if not isinstance(data, dict):
        raise StyleEditError("a theme file must be a JSON object")
    locator = Locator(text, data)
    array = ARRAYS[kind]
    if isinstance(data.get(array), list):
        start = locator.offset((array,))
        if start is None:
            raise StyleEditError("the theme file could not be read for editing")
        return _append_item(text, start, rule)
    if array in data:
        raise StyleEditError(f"the theme's {array!r} is not a list")
    root = locator.offset(())
    if root is None:
        raise StyleEditError("the theme file could not be read for editing")
    return _insert_member(text, root, array, [rule])


def new_theme(name: str, kind: str, tag: str, prop: str, value: str | None) -> str:
    """The text of a new theme file holding one rule."""
    written = json_value(kind, prop, value)
    rule: dict[str, str] = {"tag": tag}
    if written is not None:
        rule[prop] = written
    return json.dumps({"name": name, ARRAYS[kind]: [rule]}, indent=2) + "\n"


@keeps_line_ends
def add_theme_reference(text: str, key: str, reference: str) -> str:
    """Name a theme file in an architecture's top-level metadata.

    ``metadata`` may be an object, an array of objects (CALM allows both),
    or absent.

    Raises:
        StyleEditError: The architecture cannot be read, or its metadata is
            something else.
    """
    data = _parse(text, "The architecture")
    if not isinstance(data, dict):
        raise StyleEditError("a CALM architecture must be a JSON object")
    locator = Locator(text, data)
    metadata = data.get("metadata")
    if metadata is None and "metadata" not in data:
        root = locator.offset(())
        if root is None:
            raise StyleEditError("the architecture could not be read for editing")
        return _insert_member(text, root, "metadata", {key: reference})
    start = locator.offset(("metadata",))
    if start is None:
        raise StyleEditError("the architecture could not be read for editing")
    if isinstance(metadata, dict):
        return _insert_member(text, start, key, reference)
    if isinstance(metadata, list):
        return _append_item(text, start, {key: reference})
    raise StyleEditError("the architecture's metadata is neither an object nor a list")


def rule_locations(text: str) -> list[tuple[str, str, int]]:
    """Where each rule in a theme file is written: ``(kind, tag, line)``.

    In file order, which is resolution order. Unreadable text has none.
    """
    try:
        data = json.loads(text)
    except ValueError:
        return []
    if not isinstance(data, dict):
        return []
    locator = Locator(text, data)
    found: list[tuple[str, str, int]] = []
    for kind, array in ARRAYS.items():
        rules = data.get(array)
        if not isinstance(rules, list):
            continue
        for index, rule in enumerate(rules):
            if not isinstance(rule, dict) or not isinstance(rule.get("tag"), str):
                continue
            position = locator.position((array, index, "tag")) or locator.position(
                (array, index)
            )
            if position is not None:
                found.append((kind, rule["tag"], position[0]))
    return found
