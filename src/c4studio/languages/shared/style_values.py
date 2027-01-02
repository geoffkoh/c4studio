"""The style values the Studio's details card may write, and their checks.

A CALM architecture's theme file takes the same values as the DSL's style
rules, so both editors check them here.
"""

from __future__ import annotations

import re

#: The style properties the card edits, by rule kind. ``style`` is the
#: relationship's dash pattern (Solid, Dashed, Dotted).
EDITABLE: dict[str, frozenset[str]] = {
    "element": frozenset({"background", "color", "stroke", "icon", "iconPosition"}),
    "relationship": frozenset({"color", "style"}),
}

_HEX = re.compile(r"#[0-9A-Fa-f]{6}")
_DASH = frozenset({"solid", "dashed", "dotted"})
_ICON_POSITIONS = frozenset({"top", "bottom", "left"})


class StyleEditError(Exception):
    """The edit cannot be made safely; nothing should be written."""


def check_value(kind: str, prop: str, value: str | None) -> str | None:
    """Validate one property value, returning it as the DSL spells it.

    Raises:
        StyleEditError: for a property the card does not edit, or a value
            it would not write (a colour that is not ``#rrggbb``).
    """
    if prop not in EDITABLE.get(kind, frozenset()):
        raise StyleEditError(f"{kind} style property {prop!r} is not editable")
    if value is None:
        return None
    if prop == "icon":
        # A path relative to the rule's file, or a URL: written quoted, so
        # a quote, a backslash or a line break could not be.
        if not value or any(c in value for c in '"\\\n\r'):
            raise StyleEditError(f"icon must be a path or a URL: {value!r}")
        return f'"{value}"'
    if prop == "iconPosition":
        if value.lower() not in _ICON_POSITIONS:
            raise StyleEditError(
                f"icon position must be top, bottom or left: {value!r}"
            )
        return value.capitalize()
    if prop == "style":
        if value.lower() not in _DASH:
            raise StyleEditError(
                f"line style must be solid, dashed or dotted: {value!r}"
            )
        return value.capitalize()
    if not _HEX.fullmatch(value):
        raise StyleEditError(f"colour must be #rrggbb: {value!r}")
    return value.lower()
