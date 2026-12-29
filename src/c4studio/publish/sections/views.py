"""The ``views`` section: a page per view, its diagram inlined."""

from __future__ import annotations

import html
from dataclasses import replace
from typing import TYPE_CHECKING

from c4studio.graph.panels import panel_sets
from c4studio.graph.view_graph import build_view_graph, shown_properties
from c4studio.lint.model import ModelIndex
from c4studio.models import View, Workspace
from c4studio.publish.sections import Emit, Section
from c4studio.publish.site import (
    Page,
    Site,
    href,
    kind_label,
    page_list,
    property_value,
    slugify,
    target_id,
)
from c4studio.render import render_view

if TYPE_CHECKING:
    from c4studio.publish.template import SectionSpec


def properties_section(workspace: Workspace, view: View) -> str:
    """The properties of what ``view`` draws, or ``""`` if it has none.

    Elements in the diagram's own order, then relationships. A
    relationship is listed only when the view draws an edge between its
    own endpoints: a lifted edge — a container's call drawn between the
    systems that hold them — is not that relationship, and its properties
    are not the systems'.
    """
    data = build_view_graph(workspace, view)
    blocks: list[str] = []

    def block(title: str, kind: str, properties: dict[str, str]) -> None:
        rows = "".join(
            f'<tr><th scope="row">{html.escape(key)}</th>'
            f"<td>{property_value(value)}</td></tr>"
            for key, value in properties.items()
        )
        blocks.append(
            f"<h3>{html.escape(title)} "
            f'<span class="kind">{html.escape(kind)}</span></h3>'
            f"<table><tbody>{rows}</tbody></table>"
        )

    names: dict[str, str] = {}
    for node in data["nodes"]:
        element = workspace.find_element(node["id"])
        if element is None:
            continue
        names[element.id] = element.name
        shown = shown_properties(getattr(element, "properties", {}))
        if shown:
            block(element.name, kind_label(element), shown)

    # By endpoints, not by edge id: a relationship without an alias has
    # no id, and its edge is given a made-up one.
    drawn = {(edge["source"], edge["target"]) for edge in data["edges"]}
    for rel in workspace.relationships:
        if (
            rel.linked_relationship_id
            or (rel.source_id, rel.destination_id) not in drawn
        ):
            continue
        shown = shown_properties(rel.properties)
        if shown:
            source = names.get(rel.source_id, rel.source_id)
            target = names.get(rel.destination_id, rel.destination_id)
            title = f"{source} → {target}"
            if rel.description:
                title += f": {rel.description}"
            block(title, "Relationship", shown)

    if not blocks:
        return ""
    return (
        '<section class="properties"><h2>Properties</h2>'
        + "".join(blocks)
        + "</section>"
    )


def box_links(
    node_ids: list[str],
    current: str,
    index: ModelIndex,
    element_pages: dict[str, Page],
    zoom: dict[str, list[Page]],
) -> dict[str, str]:
    """Where each box in a diagram goes when clicked.

    The view that zooms into the element when there is one other than this
    page, otherwise the element's own page.
    """
    links: dict[str, str] = {}
    for node_id in node_ids:
        target = target_id(index, node_id)
        page = next(
            (p for p in zoom.get(target, []) if p.path != current),
            element_pages.get(target),
        )
        if page is not None:
            links[node_id] = href(current, page.path)
    return links


_PANELS_STYLE = (
    "display:grid;grid-auto-flow:column;grid-auto-columns:minmax(440px,1fr);"
    "gap:16px;align-items:start;overflow-x:auto"
)
_PANEL_HEADING_STYLE = (
    "font-size:16px;margin:0 0 8px;white-space:nowrap;overflow:hidden;"
    "text-overflow:ellipsis"
)


TIMELINE_PATH = "panels/timeline-moments.html"


def _side_by_side(title: str, panels: list[tuple[str, str]]) -> str:
    """A page of drawings in a row; each a heading, as HTML, and an SVG."""
    # Styled here, so a template's own stylesheet need not know of it. Wide
    # enough to read; more of them than fit are scrolled to.
    return (
        f'<h1>{html.escape(title)}</h1><div class="panels" style="{_PANELS_STYLE}">'
        + "".join(
            f'<section class="panel"><h2 style="{_PANEL_HEADING_STYLE}">{heading}</h2>'
            f'<div class="diagram">{svg}</div></section>'
            for heading, svg in panels
        )
        + "</div>"
    )


class ViewsSection(Section):
    """The views a template's section selects, a page each; every view a
    renderer can draw when it selects nothing."""

    def __init__(self, group: str = "Views", spec: SectionSpec | None = None) -> None:
        self.group = group
        self.spec = spec
        self.timeline: Page | None = None

    def _views(self, site: Site) -> list[tuple[View, Page]]:
        return [
            (view, replace(page, group=self.group))
            for view, page in site.views
            if self.spec is None or self.spec.selects(view)
        ]

    def _panels(self, site: Site) -> list[tuple[Page, list[tuple[View, Page]]]]:
        """A page for each panel set (PP-385) whose views are all here."""
        pages = {view.key: (view, page) for view, page in self._views(site)}
        return [
            (
                Page(
                    path=f"panels/{slugify(found.name)}.html",
                    title=found.name,
                    group=self.group,
                    subtitle="side by side",
                ),
                [pages[view.key] for view in found.views],
            )
            for found in panel_sets(site.workspace)
            if found.views and all(view.key in pages for view in found.views)
        ]

    def plan(self, site: Site) -> list[Page]:
        return [
            *(page for _, page in self._views(site)),
            *(page for page, _ in self._panels(site)),
            *self._timeline_page(site),
        ]

    def _timeline_page(self, site: Site) -> list[Page]:
        """The page for ``site.timeline``, in the first section of views."""
        if site.timeline is None or any(p.path == TIMELINE_PATH for p in site.pages):
            return []
        self.timeline = Page(
            path=TIMELINE_PATH,
            title=site.timeline[0],
            group=self.group,
            subtitle="over time",
        )
        return [self.timeline]

    def _write_panels(
        self, page: Page, views: list[tuple[View, Page]], site: Site, emit: Emit
    ) -> None:
        """One drawing a view, side by side, each linked to its own page."""
        parts = []
        for view, own in views:
            svg = render_view(
                site.workspace,
                view,
                layout_source=site.layout_source,
                perspective=site.perspective,
                show_title=False,
                links=box_links(
                    site.view_nodes[own.path],
                    page.path,
                    site.index,
                    site.element_pages,
                    site.zoom,
                ),
            )
            heading = (
                f'<a style="color:inherit" href="{href(page.path, own.path)}">'
                f"{html.escape(own.title)}</a>"
            )
            parts.append((heading, svg))
        emit(page, _side_by_side(page.title, parts))

    def _write_timeline(self, site: Site, emit: Emit) -> None:
        """Each moment's drawing. Nothing in one is a link: the site's
        pages are about the current moment, and not what a box was then."""
        if self.timeline is None or site.timeline is None:
            return
        title, panels = site.timeline
        parts = [
            (
                html.escape(panel.heading),
                render_view(
                    panel.workspace,
                    panel.view,
                    layout_source=panel.layout_source,
                    perspective=site.perspective,
                    show_title=False,
                ),
            )
            for panel in panels
        ]
        emit(self.timeline, _side_by_side(title, parts))

    def write(self, site: Site, emit: Emit) -> None:
        for panels, members in self._panels(site):
            self._write_panels(panels, members, site, emit)
        self._write_timeline(site, emit)
        index = site.index
        for view, page in self._views(site):
            svg = render_view(
                site.workspace,
                view,
                layout_source=site.layout_source,
                perspective=site.perspective,
                # The page supplies the heading, so the diagram need not.
                show_title=False,
                links=box_links(
                    site.view_nodes[page.path],
                    page.path,
                    index,
                    site.element_pages,
                    site.zoom,
                ),
            )
            body = [f"<h1>{html.escape(page.title)}</h1>"]
            if view.description:
                body.append(f'<p class="subtitle">{html.escape(view.description)}</p>')
            body.append(f'<div class="diagram">{svg}</div>')
            shown = [
                site.element_pages[target]
                for target in dict.fromkeys(
                    target_id(index, i) for i in site.view_nodes[page.path]
                )
                if target in site.element_pages
            ]
            if shown:
                body.append("<h2>In this view</h2>" + page_list(shown, page.path))
            body.append(properties_section(site.workspace, view))
            emit(page, "".join(body))
