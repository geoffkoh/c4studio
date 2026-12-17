"""A static site for the model (PP-188).

c4studio has a complete authoring loop — write, see, arrange, render,
commit — and no consumption loop: reading the model has meant installing
c4studio and opening a file. This is the other half. Every view as a
page, the `!docs` prose and the ADRs beside them, navigation between, and
nothing to install for whoever reads it.

**One page per view, not one page with a switcher.** The test is whether
a link survives being pasted into a ticket or a wiki: a page per view can
be linked to, bookmarked and diffed; a switcher makes every diagram the
same URL.

**Self-contained by construction.** Diagrams are inlined SVG, and the
renderer already embeds theme icons as `data:` URIs, so a published
folder has no external references at all — no CDN, no fonts, no network.
Open it from a file:// path on a locked-down laptop and it is the same
site.
"""

from __future__ import annotations

import html
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

from c4studio.graph.view_graph import (
    build_view_graph,
    shown_properties,
    workspace_icon,
)
from c4studio.icons import data_uri
from c4studio.lint_model import (
    ELEMENT_KINDS,
    IMPLICIT_KIND_TAGS,
    ModelElement,
    ModelIndex,
    ModelRelationship,
)
from c4studio.markdown import render as render_markdown
from c4studio.models import View, Workspace, endpoint_group
from c4studio.models.enums import ViewType
from c4studio.render import render_view
from c4studio.webapp.graph import is_supported

#: One stylesheet for the site, written once and linked by every page.
STYLESHEET = """\
:root {
  --bg: #ffffff;
  --text: #1c2530;
  --muted: #6b7684;
  --border: #e2e5ea;
  --accent: #1976d2;
  --sidebar: 260px;
}
* { box-sizing: border-box; }
body {
  margin: 0;
  font: 15px/1.6 -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto,
        Helvetica, Arial, sans-serif;
  color: var(--text);
  background: var(--bg);
}
.layout { display: flex; min-height: 100vh; align-items: stretch; }
nav {
  width: var(--sidebar);
  flex: 0 0 var(--sidebar);
  border-right: 1px solid var(--border);
  padding: 24px 20px;
  overflow-y: auto;
}
nav h1 { font-size: 16px; margin: 0 0 4px; }
nav h1 .logo { display: block; max-width: 100%; max-height: 40px; margin-bottom: 8px; }
nav .subtitle { color: var(--muted); font-size: 13px; margin-bottom: 20px; }
nav h2 {
  font-size: 11px;
  text-transform: uppercase;
  letter-spacing: 0.08em;
  color: var(--muted);
  margin: 20px 0 8px;
}
nav ul { list-style: none; margin: 0; padding: 0; }
nav li { margin: 2px 0; }
nav a { color: var(--text); text-decoration: none; display: block; padding: 3px 0; }
nav a:hover { color: var(--accent); }
nav a.current { color: var(--accent); font-weight: 600; }
nav .kind { color: var(--muted); font-size: 12px; }
main { flex: 1; padding: 32px 40px; min-width: 0; max-width: 1100px; }
main h1 { font-size: 24px; margin: 0 0 4px; }
main .subtitle { color: var(--muted); margin: 0 0 24px; }
.diagram { border: 1px solid var(--border); border-radius: 8px; padding: 16px; }
.diagram svg { width: 100%; height: auto; display: block; }
table { border-collapse: collapse; margin: 16px 0; }
th, td { border: 1px solid var(--border); padding: 6px 10px; text-align: left; }
th { background: #f5f6f8; }
pre {
  background: #f5f6f8;
  border: 1px solid var(--border);
  border-radius: 6px;
  padding: 12px;
  overflow-x: auto;
}
code { font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 13px; }
pre code { font-size: 12.5px; }
blockquote {
  margin: 16px 0;
  padding: 4px 16px;
  border-left: 3px solid var(--border);
  color: var(--muted);
}
.status {
  display: inline-block;
  font-size: 12px;
  padding: 2px 8px;
  border-radius: 10px;
  background: #e8f1fb;
  color: var(--accent);
}
.properties h3 { font-size: 15px; margin: 20px 0 6px; }
.properties h3 .kind { color: var(--muted); font-size: 12px; font-weight: 400; }
.properties table { width: 100%; margin: 0 0 8px; table-layout: fixed; }
.properties th { width: 28%; vertical-align: top; background: none; }
.properties td { vertical-align: top; overflow-wrap: anywhere; }
.properties td > :first-child { margin-top: 0; }
.properties td > :last-child { margin-bottom: 0; }
.properties td :is(h1, h2, h3, h4, h5, h6) { font-size: 14px; margin: 10px 0 4px; }
.diagram a.c4-link { cursor: pointer; }
.diagram a.c4-link:hover > * { filter: brightness(0.92); }
.facts th { background: none; width: 140px; vertical-align: top; }
.related { width: 100%; }
.related td, .related th { vertical-align: top; }
ul.elements { padding-left: 20px; }
ul.elements .kind, .breadcrumb { color: var(--muted); font-size: 13px; }
.tag {
  display: inline-block;
  font-size: 12px;
  padding: 1px 8px;
  margin: 0 4px 2px 0;
  border-radius: 10px;
  background: #f0f1f4;
}
footer { color: var(--muted); font-size: 12px; margin-top: 40px; }
@media (max-width: 800px) {
  .layout { display: block; }
  nav { width: auto; border-right: none; border-bottom: 1px solid var(--border); }
  main { padding: 24px 20px; }
}
"""


@dataclass(frozen=True)
class Page:
    """One page of the site.

    Attributes:
        path: Where it is written, relative to the output directory.
        title: Its heading and nav label.
        group: Which nav section it belongs to.
        subtitle: Small print under the nav label, such as a view type.
    """

    path: str
    title: str
    group: str
    subtitle: str = ""


def _slug(text: str) -> str:
    """A filename-safe form of ``text``."""
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", text.strip()).strip("-")
    return cleaned.lower() or "untitled"


def _logo(workspace: Workspace) -> str:
    """The ``Workspace:Icon`` logo before the site's name, if there is one.

    Upstream shows it on its static site too (PP-237). Embedded as the
    renderer embeds icons, so the site keeps working offline; a logo that
    cannot be fetched is left out rather than drawn broken.
    """
    icon = workspace_icon(workspace)
    if not icon:
        return ""
    embedded = data_uri(icon)
    if embedded is None:
        return ""
    return f'<img class="logo" src="{html.escape(embedded)}" alt="">'


def _nav(pages: list[Page], current: str, workspace: Workspace) -> str:
    """The navigation column, identical on every page."""
    groups: dict[str, list[Page]] = {}
    for page in pages:
        groups.setdefault(page.group, []).append(page)

    parts = [
        "<nav>",
        f"<h1>{_logo(workspace)}{html.escape(workspace.name or 'Workspace')}</h1>",
    ]
    if workspace.description:
        parts.append(
            f'<div class="subtitle">{html.escape(workspace.description)}</div>'
        )
    for group, items in groups.items():
        parts.append(f"<h2>{html.escape(group)}</h2><ul>")
        for page in items:
            depth = current.count("/")
            href = ("../" * depth) + page.path
            css = ' class="current"' if page.path == current else ""
            label = html.escape(page.title)
            subtitle = (
                f'<div class="kind">{html.escape(page.subtitle)}</div>'
                if page.subtitle
                else ""
            )
            parts.append(f'<li><a href="{href}"{css}>{label}{subtitle}</a></li>')
        parts.append("</ul>")
    parts.append("</nav>")
    return "".join(parts)


def _page(
    *,
    title: str,
    body: str,
    pages: list[Page],
    current: str,
    workspace: Workspace,
) -> str:
    """Wrap ``body`` in the site's chrome."""
    depth = current.count("/")
    stylesheet = ("../" * depth) + "site.css"
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n<head>\n'
        '<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{html.escape(title)}</title>\n"
        f'<link rel="stylesheet" href="{stylesheet}">\n'
        "</head>\n<body>\n"
        '<div class="layout">'
        + _nav(pages, current, workspace)
        + f"<main>{body}</main>"
        + "</div>\n</body>\n</html>\n"
    )


_URL = re.compile(r"^https?://\S+$")


def _property_value(value: str) -> str:
    """One property value as HTML.

    A value written over several lines — a text block — is Markdown, and
    is rendered as such. A one-line value is shown as written, except that
    a bare URL becomes a link: ``"owner" "*team*"`` is a name with
    asterisks in it far more often than it is emphasis.
    """
    if "\n" in value:
        return render_markdown(value)
    escaped = html.escape(value)
    if _URL.match(value):
        return f'<a href="{escaped}">{escaped}</a>'
    return escaped


def _kind_label(element: object) -> str:
    """``SoftwareSystem`` → ``Software System``."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", type(element).__name__)


def _properties_section(workspace: Workspace, view: View) -> str:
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
            f"<td>{_property_value(value)}</td></tr>"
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
            block(element.name, _kind_label(element), shown)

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


def _view_pages(workspace: Workspace) -> list[tuple[View, Page]]:
    """A page for every view a renderer can draw."""
    found: list[tuple[View, Page]] = []
    for view in workspace.views:
        if not is_supported(view):
            continue
        page = Page(
            path=f"views/{_slug(view.key)}.html",
            title=view.title or view.key,
            group="Views",
            subtitle=view.type.value,
        )
        found.append((view, page))
    return found


#: Instances are drawn in deployment views but get no page of their own:
#: a box for one links to the element it instantiates.
_INSTANCE_KINDS = frozenset({"softwareSystemInstance", "containerInstance"})


def _href(current: str, target: str) -> str:
    """``target`` relative to the page at ``current``."""
    return ("../" * current.count("/")) + target


def _kind_name(kind: str) -> str:
    """``softwareSystem`` → ``Software System``; a custom element is ``Element``."""
    return IMPLICIT_KIND_TAGS.get(kind, "Element")


def _element_pages(index: ModelIndex) -> dict[str, Page]:
    """A page for every element that is not an instance, keyed by id.

    The file is named after the element's id — the DSL alias, or the CALM
    ``unique-id`` — so a link to it survives a rename of the element and
    a republish. Two ids that differ only in characters a filename cannot
    hold get a numeric suffix, in declaration order.
    """
    pages: dict[str, Page] = {}
    used: set[str] = set()
    for element in index.elements:
        if element.kind in _INSTANCE_KINDS or element.id in pages:
            continue
        base = _slug(element.id)
        slug, n = base, 2
        while slug in used or slug == "index":
            slug, n = f"{base}-{n}", n + 1
        used.add(slug)
        pages[element.id] = Page(
            path=f"elements/{slug}.html",
            title=element.name or element.id,
            group="Elements",
            subtitle=_kind_name(element.kind),
        )
    return pages


def _zoom_views(views: list[tuple[View, Page]]) -> dict[str, list[Page]]:
    """Element id → the view pages that zoom into it, best first.

    The rule the Structurizr viewer follows when a box is opened: a
    software system opens its container view, or failing that its system
    context view; a container opens its component view.
    """
    rank = {ViewType.CONTAINER: 0, ViewType.SYSTEM_CONTEXT: 1, ViewType.COMPONENT: 0}
    found: dict[str, list[tuple[int, int, Page]]] = {}
    for order, (view, page) in enumerate(views):
        if view.type not in rank:
            continue
        scope = view.container_id or view.element_id
        if scope:
            found.setdefault(scope, []).append((rank[view.type], order, page))
    return {key: [page for *_, page in sorted(items)] for key, items in found.items()}


def _target_id(index: ModelIndex, element_id: str) -> str:
    """The element a box or a relationship end stands for: an instance's
    element, or the element itself."""
    element = index.by_id.get(element_id)
    if element is not None and element.instance_of:
        return element.instance_of
    return element_id


def _box_links(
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
        target = _target_id(index, node_id)
        page = next(
            (p for p in zoom.get(target, []) if p.path != current),
            element_pages.get(target),
        )
        if page is not None:
            links[node_id] = _href(current, page.path)
    return links


def _element_link(
    element_id: str,
    current: str,
    index: ModelIndex,
    element_pages: dict[str, Page],
) -> str:
    """A relationship end as HTML: a link to its element's page, or the
    group or id it names when it has no page."""
    group = endpoint_group(element_id)
    if group is not None:
        return f'{html.escape(group)} <span class="kind">group</span>'
    target = _target_id(index, element_id)
    page = element_pages.get(target)
    if page is None:
        return html.escape(element_id)
    return f'<a href="{_href(current, page.path)}">{html.escape(page.title)}</a>'


def _relationship_table(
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
                    _element_link(near, current, index, element_pages)
                    if near != element_id
                    else ""
                )
                + "</td>"
            )
        rows.append(
            f"<tr><td>{_element_link(other, current, index, element_pages)}</td>"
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


def _lifted(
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
        if any(e is not None and e.kind in _INSTANCE_KINDS for e in ends):
            continue
        key = (far, rel.description, rel.technology, near)
        if key not in seen:
            seen.add(key)
            kept.append((rel, near))
    return kept


def _page_list(pages: list[Page], current: str) -> str:
    """A bulleted list of links to ``pages``."""
    items = "".join(
        f'<li><a href="{_href(current, page.path)}">{html.escape(page.title)}</a>'
        + (
            f' <span class="kind">{html.escape(page.subtitle)}</span>'
            if page.subtitle
            else ""
        )
        + "</li>"
        for page in pages
    )
    return f'<ul class="elements">{items}</ul>'


def _element_body(
    element: ModelElement,
    page: Page,
    index: ModelIndex,
    element_pages: dict[str, Page],
    zoom: dict[str, list[Page]],
    drawn_in: list[Page],
) -> str:
    """The catalogue page for one element."""
    current = page.path
    body = [f"<h1>{html.escape(page.title)}</h1>"]

    trail = [
        _element_link(ancestor.id, current, index, element_pages)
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
    for key, value in shown_properties(element.properties).items():
        facts.append((html.escape(key), _property_value(value)))
    if facts:
        rows = "".join(
            f'<tr><th scope="row">{k}</th><td>{v}</td></tr>' for k, v in facts
        )
        body.append(f'<table class="facts"><tbody>{rows}</tbody></table>')

    zooms = zoom.get(element.id, [])
    if zooms:
        body.append("<h2>Zoom in</h2>" + _page_list(zooms, current))

    children = [
        element_pages[child.id]
        for child in index.elements
        if child.parent_id == element.id and child.id in element_pages
    ]
    if children:
        body.append("<h2>Contains</h2>" + _page_list(children, current))

    instances = [other for other in index.elements if other.instance_of == element.id]
    if instances:
        items = []
        for instance in instances:
            host = (
                _element_link(instance.parent_id, current, index, element_pages)
                if instance.parent_id
                else ""
            )
            where = f" on {host}" if host else ""
            env = (
                f' <span class="kind">{html.escape(instance.environment)}</span>'
                if instance.environment
                else ""
            )
            items.append(f"<li>{_kind_name(instance.kind)}{where}{env}</li>")
        body.append(f'<h2>Deployed</h2><ul class="elements">{"".join(items)}</ul>')

    for title, direction in (("Uses", "out"), ("Used by", "in")):
        body.append(
            _relationship_table(
                title,
                _lifted(index, element.id, direction),
                direction,
                element.id,
                current,
                index,
                element_pages,
            )
        )

    if drawn_in:
        body.append("<h2>Drawn in</h2>" + _page_list(drawn_in, current))
    return "".join(body)


def _catalogue_body(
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
            f'<li><a href="{_href(current, element_pages[m.id].path)}">'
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
            f'<h2>{html.escape(_kind_name(kind))}</h2><ul class="elements">{items}</ul>'
        )
    return "".join(body)


def publish(
    workspace: Workspace,
    out_dir: Path,
    *,
    layout_source: Path | None = None,
    perspective: str | None = None,
    clean: bool = False,
) -> list[Path]:
    """Write a self-contained site for ``workspace``.

    Args:
        workspace: The parsed workspace.
        out_dir: Directory to write into; created if absent.
        layout_source: Root source file whose layout sidecar to honour,
            so published diagrams match what was arranged. ``None``
            renders a fresh auto-layout.
        perspective: Draw every diagram with this perspective shown.
        clean: Remove ``out_dir`` first. Off by default: publishing into
            a directory should not be a way to lose what is already in
            it.

    Returns:
        Every file written, in the order it was written.

    Raises:
        RenderError: If Node is unavailable or a view fails to render —
            a site with a missing diagram is worse than no site.
    """
    if clean and out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    views = _view_pages(workspace)
    sections = sorted(workspace.documentation.sections, key=lambda s: s.order)
    decisions = workspace.documentation.decisions

    index = ModelIndex(workspace)
    element_pages = _element_pages(index)
    zoom = _zoom_views(views)
    catalogue = Page(path="elements/index.html", title="Elements", group="Start")
    # Each view's boxes, asked of the graph builder once: the links in its
    # diagram and every element's "Drawn in" list both come from it.
    view_nodes: dict[str, list[str]] = {}
    drawn_in: dict[str, list[Page]] = {}
    for view, page in views:
        ids = [node["id"] for node in build_view_graph(workspace, view)["nodes"]]
        view_nodes[page.path] = ids
        for target in dict.fromkeys(_target_id(index, i) for i in ids):
            drawn_in.setdefault(target, []).append(page)

    pages: list[Page] = [Page(path="index.html", title="Overview", group="Start")]
    if element_pages:
        pages.append(catalogue)
    pages.extend(page for _, page in views)
    section_pages = [
        (
            section,
            Page(
                path=f"docs/{index + 1:02d}-{_slug(section.title)}.html",
                title=section.title or f"Section {index + 1}",
                group="Documentation",
            ),
        )
        for index, section in enumerate(sections)
    ]
    pages.extend(page for _, page in section_pages)
    decision_pages = [
        (
            decision,
            Page(
                path=f"decisions/{_slug(decision.id or str(index + 1))}.html",
                title=decision.title or f"Decision {decision.id}",
                group="Decisions",
                subtitle=decision.status,
            ),
        )
        for index, decision in enumerate(decisions)
    ]
    pages.extend(page for _, page in decision_pages)

    written: list[Path] = []

    def write(relative: str, text: str) -> None:
        target = out_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        written.append(target)

    write("site.css", STYLESHEET)

    # Views.
    for view, page in views:
        svg = render_view(
            workspace,
            view,
            layout_source=layout_source,
            perspective=perspective,
            # The page supplies the heading, so the diagram need not.
            show_title=False,
            links=_box_links(
                view_nodes[page.path], page.path, index, element_pages, zoom
            ),
        )
        body = [f"<h1>{html.escape(page.title)}</h1>"]
        if view.description:
            body.append(f'<p class="subtitle">{html.escape(view.description)}</p>')
        body.append(f'<div class="diagram">{svg}</div>')
        shown = [
            element_pages[target]
            for target in dict.fromkeys(
                _target_id(index, i) for i in view_nodes[page.path]
            )
            if target in element_pages
        ]
        if shown:
            body.append("<h2>In this view</h2>" + _page_list(shown, page.path))
        body.append(_properties_section(workspace, view))
        write(
            page.path,
            _page(
                title=page.title,
                body="".join(body),
                pages=pages,
                current=page.path,
                workspace=workspace,
            ),
        )

    # Documentation.
    for section, page in section_pages:
        # A section that opens with its own `# Heading` supplies the
        # title; adding ours as well printed it twice.
        own_heading = section.content.lstrip().startswith("# ")
        heading = "" if own_heading else f"<h1>{html.escape(page.title)}</h1>"
        write(
            page.path,
            _page(
                title=page.title,
                body=heading + render_markdown(section.content),
                pages=pages,
                current=page.path,
                workspace=workspace,
            ),
        )

    # Decisions.
    for decision, page in decision_pages:
        intro: list[str] = [
            f"<h1>{html.escape(page.title)}</h1>",
            '<p class="subtitle">',
        ]
        if decision.status:
            intro.append(f'<span class="status">{html.escape(decision.status)}</span>')
        if decision.date:
            intro.append(f" {html.escape(decision.date)}")
        intro.append("</p>")
        write(
            page.path,
            _page(
                title=page.title,
                body="".join(intro) + render_markdown(decision.content),
                pages=pages,
                current=page.path,
                workspace=workspace,
            ),
        )

    # The element catalogue.
    for element in index.elements:
        element_page = element_pages.get(element.id)
        if element_page is None:
            continue
        if index.by_id.get(element.id) is not element:
            continue  # a duplicate id: the first declaration has the page
        write(
            element_page.path,
            _page(
                title=element_page.title,
                body=_element_body(
                    element,
                    element_page,
                    index,
                    element_pages,
                    zoom,
                    drawn_in.get(element.id, []),
                ),
                pages=pages,
                current=element_page.path,
                workspace=workspace,
            ),
        )
    if element_pages:
        write(
            catalogue.path,
            _page(
                title="Elements",
                body=_catalogue_body(index, element_pages, catalogue.path),
                pages=pages,
                current=catalogue.path,
                workspace=workspace,
            ),
        )

    # The overview goes last: it counts what the rest of the run produced.
    summary = [
        f"<h1>{html.escape(workspace.name or 'Workspace')}</h1>",
    ]
    if workspace.description:
        summary.append(f'<p class="subtitle">{html.escape(workspace.description)}</p>')
    summary.append(
        "<table><thead><tr><th>Views</th><th>Elements</th><th>Documentation</th>"
        "<th>Decisions</th></tr></thead><tbody><tr>"
        f'<td>{len(views)}</td><td><a href="{catalogue.path}">{len(element_pages)}</a></td>'
        f"<td>{len(section_pages)}</td>"
        f"<td>{len(decision_pages)}</td></tr></tbody></table>"
    )
    if views:
        summary.append("<h2>Views</h2><ul>")
        for _, page in views:
            summary.append(
                f'<li><a href="{page.path}">{html.escape(page.title)}</a> '
                f'<span class="kind">{html.escape(page.subtitle)}</span></li>'
            )
        summary.append("</ul>")
    summary.append(
        "<footer>Generated by c4studio. Every diagram is inlined SVG, so this "
        "folder needs no network and no server.</footer>"
    )
    write(
        "index.html",
        _page(
            title=workspace.name or "Workspace",
            body="".join(summary),
            pages=pages,
            current="index.html",
            workspace=workspace,
        ),
    )
    return written
