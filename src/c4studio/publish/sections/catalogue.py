"""The ``catalogue`` section: an index of every element, and a page each.

An element page says what the element is, what it contains, where it is
deployed, what it uses and what uses it (lifted through containment, as
the views lift edges), and which diagrams draw it.
"""

from __future__ import annotations

import html
from collections.abc import Sequence

from c4studio.graph.view_graph import shown_properties
from c4studio.lint.model import (
    ELEMENT_KINDS,
    ModelElement,
    ModelIndex,
    ModelRelationship,
)
from c4studio.publish.sections import Emit, Section
from c4studio.publish.site import (
    INSTANCE_KINDS,
    Page,
    Site,
    badges_of,
    element_link,
    href,
    kind_name,
    page_list,
    property_value,
)

#: Where the index of every element is written.
CATALOGUE_PATH = "elements/index.html"


def relationship_table(
    title: str,
    rows_in: list[tuple[ModelRelationship, str]],
    direction: str,
    element_id: str,
    current: str,
    index: ModelIndex,
    element_pages: dict[str, Page],
) -> str:
    """Relationships out of or into an element's subtree, as a table."""
    if not rows_in:
        return ""
    heading = "To" if direction == "out" else "From"
    via_column = any(near != element_id for _, near in rows_in)
    rows = []
    for rel, near in rows_in:
        other = rel.destination_id if direction == "out" else rel.source_id
        via = ""
        if via_column:
            via = (
                "<td>"
                + (
                    element_link(near, current, index, element_pages)
                    if near != element_id
                    else ""
                )
                + "</td>"
            )
        rows.append(
            f"<tr><td>{element_link(other, current, index, element_pages)}</td>"
            f"<td>{html.escape(rel.description)}</td>"
            f"<td>{html.escape(rel.technology)}</td>{via}</tr>"
        )
    via_head = "<th>Via</th>" if via_column else ""
    return (
        f"<h2>{html.escape(title)}</h2>"
        f'<table class="related"><thead><tr><th>{heading}</th>'
        f"<th>Description</th><th>Technology</th>{via_head}</tr></thead>"
        f"<tbody>{''.join(rows)}</tbody></table>"
    )


def lifted(
    index: ModelIndex, element_id: str, direction: str
) -> list[tuple[ModelRelationship, str]]:
    """Relationships crossing the edge of ``element_id``'s subtree.

    Containment counts, as it does in the diagrams: a container whose calls
    are all written on its components still uses what they use. Each is
    paired with the end inside the subtree, so the page can say which
    component the line comes from. Copies onto deployment instances are
    left out; the element they copy carries the original. One row per far
    end, description, technology and inner end.
    """
    inside = {element_id} | {
        e.id
        for e in index.elements
        if any(a.id == element_id for a in index.ancestors(e.id))
    }
    seen: set[tuple[str, str, str, str]] = set()
    kept: list[tuple[ModelRelationship, str]] = []
    for rel in index.relationships:
        near, far = (
            (rel.source_id, rel.destination_id)
            if direction == "out"
            else (rel.destination_id, rel.source_id)
        )
        if near not in inside or far in inside:
            continue
        ends = (index.by_id.get(rel.source_id), index.by_id.get(rel.destination_id))
        if any(e is not None and e.kind in INSTANCE_KINDS for e in ends):
            continue
        key = (far, rel.description, rel.technology, near)
        if key not in seen:
            seen.add(key)
            kept.append((rel, near))
    return kept


def element_body(
    element: ModelElement,
    page: Page,
    index: ModelIndex,
    element_pages: dict[str, Page],
    zoom: dict[str, list[Page]],
    drawn_in: list[Page],
    traces: list[tuple[str, Page]] | None = None,
    badges: Sequence[str] = (),
) -> str:
    """The catalogue page for one element.

    ``traces`` are the pages of other sections that name it, such as
    records and capabilities, each with its section's title, which heads
    them. ``badges`` are its badges, as HTML.
    """
    current = page.path
    body = [f"<h1>{html.escape(page.title)}</h1>"]

    trail = [
        element_link(ancestor.id, current, index, element_pages)
        for ancestor in reversed(list(index.ancestors(element.id)))
    ]
    crumb = html.escape(page.subtitle)
    if trail:
        crumb += " in " + " › ".join(trail)
    body.append(f'<p class="breadcrumb">{crumb}</p>')
    if element.description:
        body.append(f"<p>{html.escape(element.description)}</p>")

    facts: list[tuple[str, str]] = []
    if element.technology:
        facts.append(("Technology", html.escape(element.technology)))
    if element.environment:
        facts.append(("Environment", html.escape(element.environment)))
    if element.tags:
        facts.append(
            (
                "Tags",
                "".join(
                    f'<span class="tag">{html.escape(tag)}</span>'
                    for tag in element.tags
                ),
            )
        )
    if badges:
        facts.append(("Badges", "".join(badges)))
    for key, value in shown_properties(element.properties).items():
        facts.append((html.escape(key), property_value(value)))
    if facts:
        rows = "".join(
            f'<tr><th scope="row">{k}</th><td>{v}</td></tr>' for k, v in facts
        )
        body.append(f'<table class="facts"><tbody>{rows}</tbody></table>')

    zooms = zoom.get(element.id, [])
    if zooms:
        body.append("<h2>Zoom in</h2>" + page_list(zooms, current))

    children = [
        element_pages[child.id]
        for child in index.elements
        if child.parent_id == element.id and child.id in element_pages
    ]
    if children:
        body.append("<h2>Contains</h2>" + page_list(children, current))

    instances = [other for other in index.elements if other.instance_of == element.id]
    if instances:
        items = []
        for instance in instances:
            host = (
                element_link(instance.parent_id, current, index, element_pages)
                if instance.parent_id
                else ""
            )
            where = f" on {host}" if host else ""
            env = (
                f' <span class="kind">{html.escape(instance.environment)}</span>'
                if instance.environment
                else ""
            )
            items.append(f"<li>{kind_name(instance.kind)}{where}{env}</li>")
        body.append(f'<h2>Deployed</h2><ul class="elements">{"".join(items)}</ul>')

    for title, direction in (("Uses", "out"), ("Used by", "in")):
        body.append(
            relationship_table(
                title,
                lifted(index, element.id, direction),
                direction,
                element.id,
                current,
                index,
                element_pages,
            )
        )

    by_section: dict[str, list[Page]] = {}
    for title, traced in traces or []:
        by_section.setdefault(title, []).append(traced)
    for title, traced_pages in by_section.items():
        body.append(f"<h2>{html.escape(title)}</h2>" + page_list(traced_pages, current))

    if drawn_in:
        body.append("<h2>Drawn in</h2>" + page_list(drawn_in, current))
    return "".join(body)


def catalogue_body(
    index: ModelIndex, element_pages: dict[str, Page], current: str
) -> str:
    """Every element, grouped by kind in the order the model declares kinds."""
    body = [
        "<h1>Elements</h1>",
        (
            '<p class="subtitle">Everything in the model, by kind. Each page lists '
            "what an element uses, what uses it, and the diagrams it appears in.</p>"
        ),
    ]
    for kind in ELEMENT_KINDS:
        members = [
            element
            for element in index.elements
            if element.kind == kind and element_pages.get(element.id) is not None
        ]
        if not members:
            continue
        items = "".join(
            f'<li><a href="{href(current, element_pages[m.id].path)}">'
            f"{html.escape(element_pages[m.id].title)}</a>"
            + (
                f' <span class="kind">{html.escape(m.description)}</span>'
                if m.description
                else ""
            )
            + "</li>"
            for m in members
        )
        body.append(
            f'<h2>{html.escape(kind_name(kind))}</h2><ul class="elements">{items}</ul>'
        )
    return "".join(body)


class CatalogueSection(Section):
    """The element index in the navigation, and every element's page."""

    def __init__(self, group: str = "Start") -> None:
        self.group = group

    def plan(self, site: Site) -> list[Page]:
        if not site.element_pages:
            return []
        return [Page(path=CATALOGUE_PATH, title="Elements", group=self.group)]

    def write(self, site: Site, emit: Emit) -> None:
        index = site.index
        for element in index.elements:
            page = site.element_pages.get(element.id)
            if page is None:
                continue
            if index.by_id.get(element.id) is not element:
                continue  # a duplicate id: the first declaration has the page
            emit(
                page,
                element_body(
                    element,
                    page,
                    index,
                    site.element_pages,
                    site.zoom,
                    site.drawn_in.get(element.id, []),
                    site.traces.get(element.id, []),
                    [
                        site.badge_ref(text, page.path)
                        for text in badges_of(element.properties)
                    ],
                ),
            )
        for page in self.plan(site):
            emit(page, catalogue_body(index, site.element_pages, page.path))
