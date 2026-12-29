"""The site model: its pages, and the facts about the model every section shares.

A site is built in two passes. First every section says which pages it
adds to the navigation (``Section.plan``), so each page can carry the
whole navigation; then each section writes its pages' bodies, and the
layout wraps them in the site's frame. The facts several sections need,
such as which element has a page, which view zooms into a box, and which
views draw an element, are worked out once, here.
"""

from __future__ import annotations

import html
import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING

from c4studio.graph.react_flow import is_supported
from c4studio.graph.titles import shown_title
from c4studio.graph.view_graph import build_view_graph
from c4studio.lint.model import IMPLICIT_KIND_TAGS, ModelIndex
from c4studio.markdown import render as render_markdown
from c4studio.models import View, Workspace, endpoint_group
from c4studio.models.enums import ViewType

if TYPE_CHECKING:
    from c4studio.publish.sections import Summary
    from c4studio.render import Panel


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


def slugify(text: str) -> str:
    """A filename-safe form of ``text``."""
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", text.strip()).strip("-")
    return cleaned.lower() or "untitled"


def href(current: str, target: str) -> str:
    """``target`` relative to the page at ``current``."""
    return ("../" * current.count("/")) + target


def page_list(pages: list[Page], current: str) -> str:
    """A bulleted list of links to ``pages``."""
    items = "".join(
        f'<li><a href="{href(current, page.path)}">{html.escape(page.title)}</a>'
        + (
            f' <span class="kind">{html.escape(page.subtitle)}</span>'
            if page.subtitle
            else ""
        )
        + "</li>"
        for page in pages
    )
    return f'<ul class="elements">{items}</ul>'


_URL = re.compile(r"^https?://\S+$")


def property_value(value: str) -> str:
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


def kind_label(element: object) -> str:
    """``SoftwareSystem`` → ``Software System``."""
    return re.sub(r"(?<=[a-z])(?=[A-Z])", " ", type(element).__name__)


def kind_name(kind: str) -> str:
    """``softwareSystem`` → ``Software System``; a custom element is ``Element``."""
    return IMPLICIT_KIND_TAGS.get(kind, "Element")


#: Instances are drawn in deployment views but get no page of their own:
#: a box for one links to the element it instantiates.
INSTANCE_KINDS = frozenset({"softwareSystemInstance", "containerInstance"})


def target_id(index: ModelIndex, element_id: str) -> str:
    """The element a box or a relationship end stands for: an instance's
    element, or the element itself."""
    element = index.by_id.get(element_id)
    if element is not None and element.instance_of:
        return element.instance_of
    return element_id


def element_link(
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
    target = target_id(index, element_id)
    page = element_pages.get(target)
    if page is None:
        return html.escape(element_id)
    return f'<a href="{href(current, page.path)}">{html.escape(page.title)}</a>'


def element_page_map(index: ModelIndex) -> dict[str, Page]:
    """A page for every element that is not an instance, keyed by id.

    The file is named after the element's id — the DSL alias, or the CALM
    ``unique-id`` — so a link to it survives a rename of the element and
    a republish. Two ids that differ only in characters a filename cannot
    hold get a numeric suffix, in declaration order.
    """
    pages: dict[str, Page] = {}
    used: set[str] = set()
    for element in index.elements:
        if element.kind in INSTANCE_KINDS or element.id in pages:
            continue
        base = slugify(element.id)
        slug, n = base, 2
        while slug in used or slug == "index":
            slug, n = f"{base}-{n}", n + 1
        used.add(slug)
        pages[element.id] = Page(
            path=f"elements/{slug}.html",
            title=element.name or element.id,
            group="Elements",
            subtitle=kind_name(element.kind),
        )
    return pages


def view_pages(workspace: Workspace) -> list[tuple[View, Page]]:
    """A page for every view a renderer can draw."""
    found: list[tuple[View, Page]] = []
    for view in workspace.views:
        if not is_supported(view):
            continue
        page = Page(
            path=f"views/{slugify(view.key)}.html",
            title=shown_title(workspace, view) or view.key,
            group="Views",
            subtitle=view.type.value,
        )
        found.append((view, page))
    return found


def zoom_views(views: list[tuple[View, Page]]) -> dict[str, list[Page]]:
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


@dataclass
class Site:
    """One publish run: the workspace, how to draw it, and shared facts.

    Attributes:
        workspace: The parsed workspace.
        layout_source: Root source file whose layout sidecar to honour,
            or ``None`` for a fresh auto-layout.
        perspective: Draw every diagram with this perspective shown.
        index: The whole model, flattened.
        views: Every view a renderer can draw, with its page.
        element_pages: Element id → its catalogue page.
        zoom: Element id → the view pages that zoom into it, best first.
        view_nodes: View page path → the ids of the boxes it draws.
        drawn_in: Element id → the view pages that draw it.
        catalogue: Whether elements have pages; when not, nothing links
            to one.
        source_dir: The workspace file's folder, which the files a
            template reads are relative to; ``None`` means the current one.
        pages: The navigation, in order, once every section has planned.
        traces: Element id → the pages of other sections that name it,
            such as records and capabilities, each with the title of its
            section, which heads them on the element's page. Filled as
            sections prepare (``Site.trace``).
        warnings: What a reader of the site should fix but need not stop
            a publish, such as a record naming no element.
        summaries: What each section holds, in the template's order, for
            a ``dashboard`` (PP-316). Filled once every section has
            planned.
        timeline: As ``publish``'s ``timeline``.
    """

    workspace: Workspace
    layout_source: Path | None
    perspective: str | None
    index: ModelIndex
    views: list[tuple[View, Page]]
    element_pages: dict[str, Page]
    zoom: dict[str, list[Page]]
    view_nodes: dict[str, list[str]]
    drawn_in: dict[str, list[Page]]
    catalogue: bool = True
    source_dir: Path | None = None
    pages: list[Page] = field(default_factory=list)
    traces: dict[str, list[tuple[str, Page]]] = field(default_factory=dict)
    warnings: list[str] = field(default_factory=list)
    summaries: list[Summary] = field(default_factory=list)
    timeline: tuple[str, Sequence[Panel]] | None = None

    def trace(self, element_id: str, title: str, page: Page) -> None:
        """List ``page`` on the page of the element ``element_id`` stands
        for, under ``title``; once, however often it is named."""
        pages = self.traces.setdefault(target_id(self.index, element_id), [])
        if (title, page) not in pages:
            pages.append((title, page))

    def element_ref(self, element_id: str, current: str) -> str:
        """An element named by another section, as HTML: a link to its
        page, else its name, else the id as written."""
        if element_id not in self.index.by_id:
            return html.escape(element_id)
        target = target_id(self.index, element_id)
        page = self.element_pages.get(target)
        if page is not None:
            return f'<a href="{href(current, page.path)}">{html.escape(page.title)}</a>'
        element = self.index.by_id[target]
        return html.escape(element.name or element.id)

    @classmethod
    def build(
        cls,
        workspace: Workspace,
        *,
        layout_source: Path | None = None,
        perspective: str | None = None,
        views: list[View] | None = None,
        catalogue: bool = True,
        source_dir: Path | None = None,
    ) -> Site:
        """Work out the shared facts for ``workspace``.

        Args:
            workspace: The parsed workspace.
            layout_source: As ``Site.layout_source``.
            perspective: As ``Site.perspective``.
            views: The views the site publishes; ``None`` for every view a
                renderer can draw. Only these are zoomed into or listed.
            catalogue: Whether elements get pages.
            source_dir: As ``Site.source_dir``.
        """
        index = ModelIndex(workspace)
        published = view_pages(workspace)
        if views is not None:
            chosen = {id(view) for view in views}
            published = [(v, p) for v, p in published if id(v) in chosen]
        # Each view's boxes, asked of the graph builder once: the links in
        # its diagram and every element's "Drawn in" list both come from it.
        view_nodes: dict[str, list[str]] = {}
        drawn_in: dict[str, list[Page]] = {}
        for view, page in published:
            ids = [node["id"] for node in build_view_graph(workspace, view)["nodes"]]
            view_nodes[page.path] = ids
            for target in dict.fromkeys(target_id(index, i) for i in ids):
                drawn_in.setdefault(target, []).append(page)
        return cls(
            workspace=workspace,
            layout_source=layout_source,
            perspective=perspective,
            index=index,
            views=published,
            element_pages=element_page_map(index) if catalogue else {},
            zoom=zoom_views(published),
            view_nodes=view_nodes,
            drawn_in=drawn_in,
            catalogue=catalogue,
            source_dir=source_dir,
        )
