"""Remote Structurizr theme loading.

A workspace can reference themes by URL (``theme "https://..."`` in the
DSL, or ``views.configuration.themes`` in JSON). Each theme is a JSON
document of tag-matched element/relationship styles — this is how the
official cloud-provider themes (AWS, Azure, GCP) attach service logos:
their element styles map tags like ``Amazon Web Services - Lambda`` to an
``icon`` image resolved relative to the theme URL.

Theme styles are merged *before* the workspace's own styles, so anything
declared in the workspace wins. Fetches are cached per process; a theme
that cannot be fetched or parsed is logged and skipped (the diagram
renders with local styles only), and the failure is cached too so an
offline session does not re-block on timeouts every render.
"""

from __future__ import annotations

import json
import logging
from functools import lru_cache
from pathlib import Path
from typing import Any
from urllib.parse import urljoin
from urllib.request import urlopen

from c4studio.icons import file_data_uri, is_web_url
from c4studio.models import (
    ElementStyle,
    RelationshipStyle,
    Shape,
    Styles,
    Workspace,
)

logger = logging.getLogger(__name__)

_FETCH_TIMEOUT_SECONDS = 5.0


class ThemeLoadError(Exception):
    """A theme document could not be fetched or parsed."""


def _shape(raw: str | None) -> Shape | None:
    if raw is None:
        return None
    try:
        return Shape(raw)
    except ValueError:
        return None


def _element_style(data: dict[str, Any], base_url: str) -> ElementStyle:
    icon = data.get("icon", "")
    if icon and base_url:
        icon = urljoin(base_url, icon)
    return ElementStyle(
        tag=data.get("tag", ""),
        width=data.get("width"),
        height=data.get("height"),
        background=data.get("background", ""),
        stroke=data.get("stroke", ""),
        stroke_width=data.get("strokeWidth"),
        color=data.get("color", ""),
        font_size=data.get("fontSize"),
        shape=_shape(data.get("shape")),
        icon=icon,
        opacity=data.get("opacity"),
        metadata=data.get("metadata"),
        description=data.get("description"),
    )


def _relationship_style(data: dict[str, Any]) -> RelationshipStyle:
    return RelationshipStyle(
        tag=data.get("tag", ""),
        thickness=data.get("thickness"),
        color=data.get("color", ""),
        font_size=data.get("fontSize"),
        width=data.get("width"),
        dashed=data.get("dashed"),
        opacity=data.get("opacity"),
    )


def parse_theme(text: str, base_url: str = "") -> Styles:
    """Parse a Structurizr theme JSON document into style rules.

    Args:
        text: The theme document.
        base_url: The theme's own URL; relative ``icon`` entries (as used
            by the official cloud-provider themes) are resolved against it.

    Returns:
        The theme's element and relationship styles.

    Raises:
        ThemeLoadError: If the document is not valid theme JSON.
    """
    try:
        data = json.loads(text)
    except ValueError as exc:
        raise ThemeLoadError(f"Theme is not valid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ThemeLoadError("Theme JSON must be an object.")
    return Styles(
        element_styles=[
            _element_style(e, base_url)
            for e in data.get("elements", [])
            if isinstance(e, dict)
        ],
        relationship_styles=[
            _relationship_style(r)
            for r in data.get("relationships", [])
            if isinstance(r, dict)
        ],
    )


def load_theme_file(path: Path) -> Styles:
    """Read a theme file, with every relative icon embedded.

    As structurizr-java's ``ThemeUtils.inlineAllStylesFromTheme``: a
    relative ``icon`` is read, relative to the theme file rather than to
    whatever uses it, into a ``data:`` URI, so a theme folder can be copied
    around as a unit and the result needs no file server or network. Shared
    by the DSL's ``theme <file>`` and a CALM architecture's
    ``c4studio.calm.theme`` (PP-303).

    Args:
        path: The theme file.

    Returns:
        The theme's styles.

    Raises:
        OSError: The file cannot be read.
        ThemeLoadError: It is not a valid theme.
    """
    styles = parse_theme(path.read_text(encoding="utf-8"))
    for style in styles.element_styles:
        icon = style.icon
        if icon and not icon.startswith(("http://", "https://", "data:")):
            style.icon = file_data_uri(path.parent / icon) or ""
    return styles


@lru_cache(maxsize=32)
def _fetch(url: str) -> Styles:
    """Fetch and parse one theme, caching the outcome (success or failure)."""
    if not is_web_url(url):
        logger.warning("Skipping theme %s: only http and https are fetched", url)
        return Styles()
    try:
        with urlopen(url, timeout=_FETCH_TIMEOUT_SECONDS) as response:
            text = response.read().decode("utf-8", errors="replace")
        return parse_theme(text, base_url=url)
    except (OSError, ValueError, ThemeLoadError) as exc:
        logger.warning("Skipping theme %s: %s", url, exc)
        return Styles()


def theme_styles(workspace: Workspace) -> Styles:
    """Resolve every theme the workspace references into merged styles.

    Args:
        workspace: The workspace whose ``configuration.themes`` to load.

    Returns:
        Every fetched theme's styles in declaration order, then the styles
        inlined from theme files at parse time; empty when the workspace
        references no (reachable) themes.
    """
    configuration = workspace.views.configuration
    merged = Styles()
    for url in configuration.themes:
        styles = _fetch(url)
        merged.element_styles.extend(styles.element_styles)
        merged.relationship_styles.extend(styles.relationship_styles)
    merged.element_styles.extend(configuration.theme_file_styles.element_styles)
    merged.relationship_styles.extend(
        configuration.theme_file_styles.relationship_styles
    )
    return merged
