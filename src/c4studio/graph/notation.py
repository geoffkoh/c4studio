"""The ``c4studio.*`` keys that say how an element or a line is drawn.

One table per place a key can be written: an element style's
``properties``, a relationship style's. Each entry knows how to read its
value and how to say what it expects, so the graph, which ignores what it
cannot use, and ``c4 lint``, which reports it, cannot disagree about which
values are good (PP-363; plan in ``docs/notation-plan.md``).

An element's or a relationship's own properties reach them as
``data["marks"]``. What a style sets reaches the renderers as ``data["notation"]``, present
only when some rule set something.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from c4studio.models import Shape

#: Where the renderers find what the styles set.
NOTATION = "notation"

#: And what an element's or relationship's own properties set (PP-367).
MARKS = "marks"

_NUMBER = re.compile(r"\d+(?:\.\d+)?|\.\d+")

_HEX = re.compile(r"#(?:[0-9A-Fa-f]{3}|[0-9A-Fa-f]{6})")

#: The widest line worth drawing; Structurizr stops at 10.
_MAX_WIDTH = 20


@dataclass(frozen=True)
class Setting:
    """One ``c4studio.*`` key.

    Attributes:
        key: The property's name.
        field: What the renderers call it.
        read: Turns the written text into the value drawn; ``None`` when it
            is not one c4studio understands.
        expects: What a good value is, to finish "… is not".
        replaces: The standard field this one stands in for. It takes the
            value too, and a later rule that sets the standard keyword
            wins it back.
    """

    key: str
    field: str
    read: Callable[[str], Any]
    expects: str
    replaces: str = ""


def _width(value: str) -> float | int | None:
    if not _NUMBER.fullmatch(value):
        return None
    number = float(value)
    if not 0 < number <= _MAX_WIDTH:
        return None
    return int(number) if number.is_integer() else number


def _fraction(value: str) -> float | int | None:
    if not _NUMBER.fullmatch(value):
        return None
    number = float(value)
    if number > 1:
        return None
    return int(number) if number.is_integer() else number


def _one_of(*allowed: str) -> tuple[Callable[[str], Any], str]:
    """A reader for one of a few words, any case, and how to say so."""

    def read(value: str) -> str | None:
        word = value.lower()
        return word if word in allowed else None

    return read, "one of " + ", ".join(allowed)


def _colour(value: str) -> str | None:
    return value.lower() if _HEX.fullmatch(value) else None


#: Shapes c4studio draws that Structurizr has no keyword for.
OWN_SHAPES = ("Pill", "Chevron", "Document", "Parallelogram", "Card", "Node")

_SHAPES = {name.lower(): name for name in (*(s.value for s in Shape), *OWN_SHAPES)}


def _shape(value: str) -> str | None:
    return _SHAPES.get(value.lower())


def _texts(value: str) -> list[str] | None:
    """Comma-separated texts, blanks and repeats dropped."""
    return list(dict.fromkeys(t for t in map(str.strip, value.split(",")) if t)) or None


#: The signs a glyph can be, by the corner they go in.
_GLYPHS = {
    "?": "state",
    "hourglass": "state",
    "cross": "state",
    "+": "change",
    "~": "change",
    "-": "change",
}


def _glyph(value: str) -> dict[str, str] | None:
    """One sign, or one for each corner; ``none`` is no sign in either."""
    if value.lower() == "none":
        return {}
    signs = _texts(value.lower()) or []
    if not signs or any(sign not in _GLYPHS for sign in signs):
        return None
    found = {_GLYPHS[sign]: sign for sign in signs}
    return found if len(found) == len(signs) else None


def _line_colour(value: str) -> str | None:
    return "line" if value.lower() == "line" else _colour(value)


def _by_prefix(
    read: Callable[[str], str | None],
) -> Callable[[str], str | dict[str, str] | None]:
    """A reader for one value, or values by the letters a badge starts with.

    ``"#b3261e, ASM: #e8741c"``: the plain value, under the empty prefix,
    is for every badge no prefix names.
    """

    def read_each(value: str) -> str | dict[str, str] | None:
        found: dict[str, str] = {}
        for part in value.split(","):
            prefix, _, written = part.rpartition(":")
            one = read(written.strip())
            if one is None or (":" in part and not prefix.strip()):
                return None
            found[prefix.strip()] = one
        return _simplest(found)

    return read_each


def _simplest(values: dict[str, str]) -> str | dict[str, str]:
    return values[""] if values.keys() == {""} else values


def _merged_prefixes(
    under: str | dict[str, str], over: str | dict[str, str]
) -> str | dict[str, str]:
    """Two rules' values by prefix: the later wins prefix by prefix."""
    each = [c if isinstance(c, dict) else {"": c} for c in (under, over)]
    return _simplest({**each[0], **each[1]})


def badge_look(under: Mapping[str, Any], over: Mapping[str, Any]) -> dict[str, Any]:
    """``over`` with the badge settings of ``under`` beneath its own."""
    found = dict(over)
    for name in (BADGES_COLOUR.field, BADGES_STYLE.field):
        if name in under:
            found[name] = (
                _merged_prefixes(under[name], over[name])
                if name in over
                else under[name]
            )
    return found


def _switch(value: str) -> bool | None:
    return {"true": True, "false": False}.get(value.lower())


_COLOUR_EXPECTS = "a #rgb or #rrggbb colour"
_WIDTH_EXPECTS = f"a width in pixels, such as 1.5 (at most {_MAX_WIDTH})"

SHAPE = Setting(
    "c4studio.shape",
    "shape",
    _shape,
    f"{', '.join(OWN_SHAPES)} or a shape Structurizr has",
    replaces="shape",
)

FILL_PATTERN = Setting(
    "c4studio.fill.pattern", "fillPattern", *_one_of("hatch", "none")
)

LABEL_POSITION = Setting(
    "c4studio.label.position", "labelPosition", *_one_of("below", "inside")
)

#: Shapes drawn at the size their style gives; any shape is when its text is
#: under it (PP-401).
SIZED_SHAPES = frozenset({"Circle", "Ellipse", "Diamond"})

GLYPH = Setting(
    "c4studio.glyph",
    "glyph",
    _glyph,
    'one of ?, hourglass, cross, or of +, ~, -, or one of each such as "+, hourglass"; none for no sign',
)


def _type(value: str) -> str | None:
    """Words for the type line, which has its own brackets."""
    return value.removeprefix("[").removesuffix("]").strip() or None


#: Stands in for the ``[Container: Java]`` line, for a house's own words.
TYPE = Setting("c4studio.type", "type", _type, "the words to show, such as L4 function")

BADGES_COLOUR = Setting(
    "c4studio.badges.color",
    "badgesColor",
    _by_prefix(_colour),
    f'{_COLOUR_EXPECTS}, or colours by prefix, such as "#b3261e, ASM: #e8741c"',
)

_badge_style, _BADGE_STYLES = _one_of("solid", "outline", "dashed")

#: So that kinds of record differ in more than colour (PP-416).
BADGES_STYLE = Setting(
    "c4studio.badges.style",
    "badgesStyle",
    _by_prefix(_badge_style),
    f'{_BADGE_STYLES}, or styles by prefix, such as "ASM: outline, OPN: dashed"',
)

#: False for a boundary whose name says enough without ``[Group]`` (PP-408).
BOUNDARY_TYPE = Setting(
    "c4studio.boundary.type", "boundaryType", _switch, "true or false"
)

ELEMENT_STYLE: tuple[Setting, ...] = (
    SHAPE,
    Setting(
        "c4studio.strokeWidth",
        "strokeWidth",
        _width,
        _WIDTH_EXPECTS,
        replaces="strokeWidth",
    ),
    Setting(
        "c4studio.fill.opacity",
        "fillOpacity",
        _fraction,
        "a number from 0 (no fill) to 1",
    ),
    FILL_PATTERN,
    LABEL_POSITION,
    Setting("c4studio.color.secondary", "secondaryColor", _colour, _COLOUR_EXPECTS),
    Setting(
        "c4studio.boundary.label",
        "boundaryLabel",
        *_one_of("top-left", "bottom-left"),
    ),
    BADGES_COLOUR,
    BADGES_STYLE,
    GLYPH,
    TYPE,
    BOUNDARY_TYPE,
    Setting("c4studio.boundary.style", "boundaryStyle", *_one_of("zone", "outline")),
    Setting("c4studio.boundary.tab", "tabColor", _colour, _COLOUR_EXPECTS),
)

RELATIONSHIP_STYLE: tuple[Setting, ...] = (
    Setting(
        "c4studio.thickness",
        "thickness",
        _width,
        _WIDTH_EXPECTS,
        replaces="thickness",
    ),
    Setting(
        "c4studio.arrowhead",
        "arrowhead",
        *_one_of("filled", "open", "hollow", "none"),
    ),
    Setting(
        "c4studio.label.color",
        "labelColor",
        _line_colour,
        f"{_COLOUR_EXPECTS}, or line for the line's own",
    ),
    BADGES_COLOUR,
    BADGES_STYLE,
    GLYPH,
)

BADGES = Setting(
    "c4studio.badges",
    "badges",
    _texts,
    'a list of short texts, such as "OPN-002, ASM-008"',
)

#: As many tags as fit beside each other in a box.
_MAX_TAGS = 2


#: Which tags an element shows is settled by :func:`tags_shown`.
TAGS_SHOW = Setting(
    "c4studio.tags.show",
    "tags",
    _texts,
    'one or two short texts, such as "SaaS, on-prem"',
)

#: Tags every element that has one shows, whatever else it shows (PP-412).
#: Written on the workspace: a mark for AI or for secret data is a house's
#: rule, not something each element may leave out.
TAGS_PROTECTED = Setting(
    "c4studio.tags.protected",
    "protectedTags",
    _texts,
    'a list of tags, such as "AI, EUC, Secret"',
)

#: Written on the workspace alone.
WORKSPACE_SETTINGS: tuple[Setting, ...] = (TAGS_PROTECTED,)


def tags_shown(
    asked: Sequence[str], carried: Collection[str], protected: Sequence[str]
) -> tuple[list[str], bool]:
    """The tags to draw, and whether ``asked`` was usable.

    The protected tags the element carries, or asks for, come first, in the
    order the workspace lists them; then what it asks for, one or two. More
    than two is unusable, as ever, and leaves the protected ones.
    """
    first = [tag for tag in protected if tag in carried or tag in asked]
    rest = [tag for tag in asked if tag not in protected]
    usable = len(rest) <= _MAX_TAGS
    return [*first, *(rest if usable else [])], usable


#: Prints an identifier above the name. `with_identifier` says whose.
LABEL_ID = "c4studio.label.id"


def _identifier(value: str) -> str | None:
    return "" if value.lower() == "false" else value or None


def with_identifier(properties: Mapping[str, str], own: str) -> Mapping[str, str]:
    """``properties``, with ``own`` where they ask for the element's own id.

    Done for each element before an instance's properties are laid over its
    element's, so an instance shows the identifier of whichever asked.
    """
    if properties.get(LABEL_ID, "").strip().lower() != "true":
        return properties
    return {**properties, LABEL_ID: own}


#: Written on an element itself, not in a style.
ELEMENT_MARKS: tuple[Setting, ...] = (
    BADGES,
    GLYPH,
    TYPE,
    Setting(
        LABEL_ID,
        "labelId",
        _identifier,
        '"true" for the element\'s own identifier, "false", or the text to show',
    ),
    Setting("c4studio.proposed", "proposed", _switch, "true or false"),
    TAGS_SHOW,
)

#: A reference is a number small enough to print on a line.
_MAX_REF = 99


def _reference(value: str) -> int | None:
    if not value.isascii() or not value.isdigit():
        return None
    return int(value) if 0 < int(value) <= _MAX_REF else None


#: Written on a relationship itself.
RELATIONSHIP_MARKS: tuple[Setting, ...] = (
    BADGES,
    GLYPH,
    Setting("c4studio.ref", "ref", _reference, f"a whole number from 1 to {_MAX_REF}"),
    Setting("c4studio.initiator", "initiator", *_one_of("source", "target")),
)


#: What the key has a row for: each look a box or line has, or, as ``cues``,
#: each rule that gives them one.
LEGEND_MODE = Setting("c4studio.legend.mode", "legendMode", *_one_of("styles", "cues"))


def _signs(value: str) -> list[str] | None:
    """Some of the signs, or ``none`` of them."""
    if value.lower() == "none":
        return []
    signs = _texts(value.lower())
    return signs if signs and all(sign in _GLYPHS for sign in signs) else None


#: Signs a view leaves out, so that what changed shows only where asked.
GLYPHS_HIDE = Setting(
    "c4studio.glyphs.hide",
    "hiddenGlyphs",
    _signs,
    f'some of {", ".join(_GLYPHS)}, such as "+, ~, -", or none',
)


def _terms(value: str) -> list[str] | None:
    return [] if value.lower() == "none" else _texts(value)


#: What a view is about: all else in it is faded (PP-413).
HIGHLIGHT = Setting(
    "c4studio.highlight",
    "highlight",
    _terms,
    'a tag, as "tag:Retiring", or elements, as "hub, ledger", or none',
)

#: Written on a view, or on the workspace for every view.
VIEW_SETTINGS: tuple[Setting, ...] = (LEGEND_MODE, GLYPHS_HIDE, HIGHLIGHT)


def read_settings(
    settings: tuple[Setting, ...], properties: Mapping[str, str]
) -> dict[str, Any]:
    """The values ``properties`` sets, by field; unusable ones left out."""
    found: dict[str, Any] = {}
    for setting in settings:
        written = properties.get(setting.key)
        if written is None:
            continue
        value = setting.read(written.strip())
        if value is not None:
            found[setting.field] = value
    return found


def problems(
    settings: tuple[Setting, ...], properties: Mapping[str, str]
) -> Iterator[str]:
    """What is wrong with the values ``properties`` gives ``settings``."""
    for setting in settings:
        written = properties.get(setting.key)
        if written is not None and setting.read(written.strip()) is None:
            yield f"{setting.key} {written!r} is not {setting.expects}"


def over_sign(under: Any, own: dict[str, str]) -> dict[str, str]:
    """A sign laid over a broader one's: corner by corner, or neither."""
    return {**(under or {}), **own} if own else {}


def apply_style(
    data: dict[str, Any],
    settings: tuple[Setting, ...],
    properties: Mapping[str, str],
    standard: Mapping[str, Any],
) -> None:
    """Add one style rule's settings to a node's or line's ``data``.

    Rules arrive weakest first. ``standard`` holds the standard keywords
    this rule set, already applied to ``data``: one that a setting stands in
    for takes the field back from an earlier rule's setting, and loses it to
    this rule's own.
    """
    drawn: dict[str, Any] = dict(data.get(NOTATION, {}))
    for setting in settings:
        if setting.replaces and standard.get(setting.replaces) is not None:
            drawn.pop(setting.field, None)
    values = read_settings(settings, properties)
    values = badge_look(drawn, values)
    if GLYPH.field in values:
        values[GLYPH.field] = over_sign(drawn.get(GLYPH.field), values[GLYPH.field])
    drawn.update(values)
    for setting in settings:
        if setting.replaces and setting.field in values:
            data[setting.replaces] = values[setting.field]
    if drawn:
        data[NOTATION] = drawn
    else:
        data.pop(NOTATION, None)
