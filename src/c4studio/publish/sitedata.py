"""The model an interactive site's viewer reads: ``model.js`` (PP-313).

A template that says ``interactive: true`` gets c4studio's viewer, which
makes each diagram something to zoom into and click: a click opens a
drawer with what is known about the element, which the page's SVG alone
cannot hold. That knowledge is written once per site, here, as
``window.C4STUDIO_SITE = {…}``.

**A script, not JSON.** A browser refuses ``fetch`` on a ``file://``
page, and a published site must work opened from disk; a ``<script
src>`` loads either way.

**Nothing in it can end the script.** ``json.dumps(ensure_ascii=True)``
writes every character past ASCII as an escape, U+2028 and U+2029
included, and every ``<`` is written ``\\u003c``, so no name or
description can break out of the literal, even were it ever inlined in a
page, where ``</script>`` would end it.

Paths in it are relative to the site's top folder; the viewer works out
how far its page is from there.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Mapping
from typing import Any

from c4studio.graph.titles import shown_title
from c4studio.graph.view_graph import shown_properties
from c4studio.publish.sections import Section
from c4studio.publish.site import Page, Site, badges_of, kind_name
from c4studio.publish.template import Template

#: Bumped when the shape of ``model.js`` changes incompatibly.
SITE_DATA_VERSION = 1

#: The global the viewer reads.
SITE_GLOBAL = "C4STUDIO_SITE"


def compact(entry: Mapping[str, Any]) -> dict[str, Any]:
    """``entry`` without its empty values, which the viewer reads as
    absent: a model of a thousand elements need not spell out a thousand
    empty descriptions."""
    return {
        key: value
        for key, value in entry.items()
        if value is not None and value != "" and value != [] and value != {}
    }


def site_data(
    site: Site,
    template: Template,
    sections: Iterable[tuple[str, str, Section]],
    pages: Iterable[tuple[Page, str, str]],
) -> dict[str, Any]:
    """Everything the viewer needs to know about the site.

    Args:
        site: The site, with every section prepared.
        template: The template it was built from.
        sections: Each section's title, kind and section.
        pages: Every page written, with the title and kind of the section
            that wrote it.

    Returns:
        A JSON-ready dictionary: the workspace, its elements and
        relationships, the published views, every page, and what each
        section adds (capability maps, records, data).
    """
    workspace = site.workspace
    data: dict[str, Any] = {
        "version": SITE_DATA_VERSION,
        "template": template.name,
        "workspace": compact(
            {
                "name": workspace.name or "Workspace",
                "description": workspace.description,
            }
        ),
        "sections": [{"title": title, "kind": kind} for title, kind, _ in sections],
        "elements": _elements(site),
        "relationships": _relationships(site),
        "views": _views(site),
        "pages": [
            compact(
                {
                    "path": page.path,
                    "title": page.title,
                    "subtitle": page.subtitle,
                    "section": title,
                    "kind": kind,
                }
            )
            for page, title, kind in pages
        ],
    }
    for _, _, section in sections:
        for key, items in section.data(site).items():
            data.setdefault(key, []).extend(items)
    return data


def _elements(site: Site) -> dict[str, dict[str, Any]]:
    """Every element by id, the first declaration of an id winning, as
    every other lookup in the site does."""
    found: dict[str, dict[str, Any]] = {}
    for element in site.index.elements:
        if element.id in found or site.index.by_id.get(element.id) is not element:
            continue
        page = site.element_pages.get(element.id)
        found[element.id] = compact(
            {
                "name": element.name or element.id,
                "kind": element.kind,
                "kindLabel": kind_name(element.kind),
                "description": element.description,
                "technology": element.technology,
                "tags": list(element.tags),
                "badges": badges_of(element.properties),
                "properties": shown_properties(element.properties),
                "parent": element.parent_id,
                "instanceOf": element.instance_of,
                "environment": element.environment,
                "page": page.path if page else None,
                "zoom": [p.path for p in site.zoom.get(element.id, [])],
                "drawnIn": [p.path for p in site.drawn_in.get(element.id, [])],
                "related": [
                    {"section": title, "title": p.title, "page": p.path}
                    for title, p in site.traces.get(element.id, [])
                ],
            }
        )
    return found


def _relationships(site: Site) -> list[dict[str, Any]]:
    """Every relationship, in model order. ``derived`` marks one the
    model implies from another, which a view may draw but a list of what
    an element uses should not repeat."""
    return [
        compact(
            {
                "id": relationship.id,
                "source": relationship.source_id,
                "target": relationship.destination_id,
                "description": relationship.description,
                "technology": relationship.technology,
                "tags": list(relationship.tags),
                "badges": badges_of(relationship.properties),
                "properties": shown_properties(relationship.properties),
                "derived": relationship.derived or None,
            }
        )
        for relationship in site.index.relationships
    ]


def _views(site: Site) -> dict[str, dict[str, Any]]:
    """Every published view by key: its page and the boxes it draws."""
    return {
        view.key: compact(
            {
                "title": shown_title(site.workspace, view) or view.key,
                "type": view.type.value,
                "description": view.description,
                "page": page.path,
                "nodes": site.view_nodes.get(page.path, []),
            }
        )
        for view, page in site.views
    }


def model_script(data: Mapping[str, Any]) -> str:
    """``data`` as the script a page loads before the viewer."""
    literal = json.dumps(data, ensure_ascii=True, separators=(",", ":"))
    # In JSON a "<" can only be inside a string, where its escape means
    # the same thing.
    literal = literal.replace("<", "\\u003c")
    return f"window.{SITE_GLOBAL} = {literal};\n"
