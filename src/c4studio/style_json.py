"""Style rules as Structurizr JSON writes them.

A workspace's ``styles`` and a theme file hold the same objects, so both are
read here. They were read by two functions once, and the theme's fell
behind: a theme's ``border`` and line ``style`` were dropped without a word.
"""

from __future__ import annotations

from enum import Enum
from typing import Any

from c4studio.models import (
    Border,
    ColorScheme,
    ElementStyle,
    IconPosition,
    LineStyle,
    RelationshipStyle,
    Routing,
    Shape,
)


def _member[E: Enum](kind: type[E], value: Any) -> E | None:
    """The member of ``kind`` for ``value``; ``None`` when absent or unknown."""
    try:
        return kind(value)
    except ValueError:
        return None


def _properties(data: dict[str, Any]) -> dict[str, str]:
    value = data.get("properties")
    return dict(value) if isinstance(value, dict) else {}


def element_style_from_json(data: dict[str, Any]) -> ElementStyle:
    """An element style rule from its JSON object."""
    return ElementStyle(
        tag=data.get("tag", ""),
        background=data.get("background", ""),
        stroke=data.get("stroke", ""),
        color=data.get("color", ""),
        shape=_member(Shape, data.get("shape")),
        border=_member(Border, data.get("border")),
        icon=data.get("icon", ""),
        width=data.get("width"),
        height=data.get("height"),
        stroke_width=data.get("strokeWidth"),
        font_size=data.get("fontSize"),
        opacity=data.get("opacity"),
        metadata=data.get("metadata"),
        description=data.get("description"),
        color_scheme=_member(ColorScheme, data.get("colorScheme")),
        icon_position=_member(IconPosition, data.get("iconPosition")),
        properties=_properties(data),
    )


def relationship_style_from_json(data: dict[str, Any]) -> RelationshipStyle:
    """A relationship style rule from its JSON object."""
    return RelationshipStyle(
        tag=data.get("tag", ""),
        color=data.get("color", ""),
        thickness=data.get("thickness"),
        font_size=data.get("fontSize"),
        width=data.get("width"),
        dashed=data.get("dashed"),
        style=_member(LineStyle, data.get("style")),
        routing=_member(Routing, data.get("routing")),
        jump=data.get("jump"),
        position=data.get("position"),
        opacity=data.get("opacity"),
        metadata=data.get("metadata"),
        description=data.get("description"),
        color_scheme=_member(ColorScheme, data.get("colorScheme")),
        properties=_properties(data),
    )
