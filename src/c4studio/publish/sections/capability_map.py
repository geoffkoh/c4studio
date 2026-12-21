"""The ``capability-map`` section: the capability footprint (PP-309).

Reads ``capabilities.yaml`` (``publish/capabilities.py``) and the
``capability`` property elements claim capabilities with. The tab opens
on the map's top two levels as nested boxes, each shaded by how many
elements claim it, directly or through a capability under it. Every
capability has a page, drawing the three levels below it (boxes, boxes
inside them, and labels inside those) and listing the elements that
claim it; level-1 capabilities are listed down the side. A capability
nothing claims is a **gap** (dashed); one several elements claim directly
is an **overlap** (marked on its left edge). Drawn in HTML and CSS, not
as a diagram, so the map reads as a page and every box is a link.
"""

from __future__ import annotations

import html
from typing import Any

from c4studio.graph.view_graph import build_view_graph
from c4studio.publish.capabilities import (
    CLAIM_PROPERTY,
    Capability,
    CapabilityMap,
    claims,
    load_capabilities,
    ref_key,
)
from c4studio.publish.highlight import highlight_view
from c4studio.publish.sections import Emit, Meter, Section, Summary, Tally
from c4studio.publish.sections.views import box_links
from c4studio.publish.site import INSTANCE_KINDS, Page, Site, href, slugify
from c4studio.publish.template import SectionSpec
from c4studio.publish.yamlfile import TemplateError
from c4studio.render import render_view

#: How many shades a box can take, past "claimed by nothing".
HEAT_LEVELS = 4

#: The CSS a capability map needs, added to the built-in stylesheet when a
#: template has this kind (``layouts.builtin_stylesheet``).
STYLESHEET = """\
.cap-map {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(260px, 1fr));
  gap: 16px;
  margin: 16px 0 24px;
}
.cap { border: 1px solid var(--border); border-radius: 8px; padding: 8px 10px; background: #fff; }
.cap-head { display: flex; justify-content: space-between; align-items: baseline; gap: 8px; }
.cap-head a { color: var(--text); text-decoration: none; font-weight: 600; }
.cap-head a:hover { color: var(--accent); text-decoration: underline; }
.cap .cap .cap-head a { font-weight: 500; font-size: 14px; }
/* A box inside one of the same shade still needs an edge. */
.cap .cap { border-color: rgba(28, 37, 48, 0.18); }
.cap-count { color: var(--muted); font-size: 12px; white-space: nowrap; }
.cap-children { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 8px; }
.cap-children > .cap { flex: 1 1 150px; }
.cap-labels { list-style: none; display: flex; flex-wrap: wrap; gap: 4px; margin: 6px 0 0; padding: 0; }
.cap-labels a {
  display: inline-block;
  font-size: 12px;
  padding: 1px 8px;
  border: 1px solid var(--border);
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.75);
  color: var(--text);
  text-decoration: none;
}
.cap-labels a.gap { border-style: dashed; color: var(--muted); }
.heat-1 { background: #eef5fc; }
.heat-2 { background: #d6e8f8; }
.heat-3 { background: #b5d4f1; }
.heat-4 { background: #8dbce9; }
.cap.gap { border-style: dashed; background: #fafbfc; }
.cap.gap > .cap-head a { color: var(--muted); }
.cap.overlap { box-shadow: inset 4px 0 0 #e08a00; }
.cap-legend { display: flex; flex-wrap: wrap; gap: 6px 16px; color: var(--muted); font-size: 13px; }
.cap-legend .swatch {
  display: inline-block;
  width: 14px;
  height: 14px;
  margin-right: 4px;
  vertical-align: -2px;
  border: 1px solid var(--border);
  border-radius: 3px;
}
.cap-legend .swatch.gap { border-style: dashed; }
.cap-legend .swatch.overlap { box-shadow: inset 4px 0 0 #e08a00; }
.cap-flag { color: #8a5a00; }
.cap-key { display: flex; flex-wrap: wrap; gap: 4px 16px; color: var(--muted); font-size: 13px; }
.cap-key .swatch {
  display: inline-block;
  width: 14px;
  height: 14px;
  margin-right: 6px;
  vertical-align: -2px;
  border-radius: 3px;
  background: var(--muted);
}
.cap-key .swatch.faded { opacity: 0.35; }
.diagram.natural svg { width: auto; max-width: 100%; margin: 0 auto; }
"""


class CapabilityMapSection(Section):
    """The capability map at a section's ``source``, and a page per
    capability.

    Args:
        spec: The template's entry, with its ``source``.
    """

    def __init__(self, spec: SectionSpec) -> None:
        self.spec = spec
        self.group = spec.title
        self.folder = f"capabilities/{slugify(spec.title)}"
        self.map: CapabilityMap | None = None
        self.index_page: Page | None = None
        self.pages: dict[int, Page] = {}
        self.direct: dict[int, list[str]] = {}

    # --- reading ----------------------------------------------------------------

    def prepare(self, site: Site) -> None:
        source = self.spec.source_path(site.source_dir)
        assert source is not None  # a capability-map section always has one
        if not source.exists():
            if self.spec.optional:
                return
            raise TemplateError(
                f"{self.spec.where}.source: nothing at {source} "
                "(add optional: true to leave the section out when it is missing)"
            )
        found = load_capabilities(source)
        self.map = found
        self.index_page = Page(
            path=f"{self.folder}/index.html", title=self.spec.title, group=self.group
        )
        used = {"index"}
        for node in found.all():
            base = slugify(node.id or node.name)
            slug, n = base, 2
            while slug in used:
                slug, n = f"{base}-{n}", n + 1
            used.add(slug)
            self.pages[id(node)] = Page(
                path=f"{self.folder}/{slug}.html", title=node.name, group=self.group
            )
            self.direct[id(node)] = []
        self._claims(site, found)
        for root in found.roots:
            count = len(self.footprint(root))
            page = self.pages[id(root)]
            self.pages[id(root)] = Page(
                path=page.path,
                title=page.title,
                group=page.group,
                subtitle="gap" if count == 0 else _elements(count),
            )

    def _claims(self, site: Site, found: CapabilityMap) -> None:
        """Read every element's ``capability`` property."""
        for element in site.index.elements:
            if element.kind in INSTANCE_KINDS:
                continue
            if site.index.by_id.get(element.id) is not element:
                continue  # a duplicate id: the first declaration claims
            value = element.properties.get(CLAIM_PROPERTY)
            if not value:
                continue
            for ref in claims(value):
                if ref_key(ref) in found.ambiguous:
                    site.warnings.append(
                        f'element "{element.id}": capability "{ref}" names more than '
                        f"one capability in {found.origin}; use its id"
                    )
                    continue
                node = found.find(ref)
                if node is None:
                    site.warnings.append(
                        f'element "{element.id}": capability "{ref}" is not in '
                        f"{found.origin}"
                    )
                    continue
                if element.id not in self.direct[id(node)]:
                    self.direct[id(node)].append(element.id)
                site.trace(element.id, self.spec.title, self.pages[id(node)])

    def footprint(self, node: Capability) -> list[str]:
        """The elements that claim ``node`` or a capability under it."""
        return list(
            dict.fromkeys(e for each in node.walk() for e in self.direct[id(each)])
        )

    def data(self, site: Site) -> dict[str, list[Any]]:
        """The map for the viewer: every capability by its page, which is
        unique in the site, with its parent, the elements that claim it
        and its footprint, so a diagram can be coloured by capability."""
        if self.map is None or self.index_page is None:
            return {}
        capabilities = [
            {
                "key": self.pages[id(node)].path,
                "name": node.name,
                "id": node.id or "",
                "description": node.description,
                "level": node.level,
                "parent": self.pages[id(node.parent)].path if node.parent else "",
                "page": self.pages[id(node)].path,
                "elements": self.direct[id(node)],
                "footprint": self.footprint(node),
            }
            for node in self.map.all()
        ]
        return {
            "capabilityMaps": [
                {
                    "title": self.spec.title,
                    "page": self.index_page.path,
                    "capabilities": [
                        {k: v for k, v in c.items() if v not in ("", [], None)}
                        for c in capabilities
                    ],
                }
            ]
        }

    def summary(self, site: Site) -> Summary | None:
        """How much of the map is realised, overall and under each level-1
        capability."""
        if self.map is None or self.index_page is None:
            return None
        every = self.map.all()
        realised = sum(1 for n in every if self.footprint(n))
        overlaps = sum(1 for n in every if len(self.direct[id(n)]) > 1)
        headline = f"{realised} of {len(every)} realised"
        if overlaps:
            headline += f" · {overlaps} overlap{'' if overlaps == 1 else 's'}"
        meters = tuple(
            Meter(
                label=root.name,
                page=self.pages[id(root)].path,
                value=sum(1 for n in root.walk() if self.footprint(n)),
                total=len(list(root.walk())),
                note=_elements(len(self.footprint(root))),
            )
            for root in self.map.roots
        )
        return Summary(
            title=self.spec.title,
            kind="capability-map",
            page=self.index_page.path,
            total=len(every),
            noun=("capability", "capabilities"),
            headline=headline,
            tallies=(
                Tally("Realised", realised, "good"),
                Tally("Gaps", len(every) - realised, "warn"),
            ),
            meters=meters,
        )

    # --- pages ------------------------------------------------------------------

    def plan(self, site: Site) -> list[Page]:
        if self.map is None or self.index_page is None:
            return []
        return [self.index_page] + [self.pages[id(root)] for root in self.map.roots]

    def write(self, site: Site, emit: Emit) -> None:
        if self.map is None or self.index_page is None:
            return
        peak = max((len(self.footprint(n)) for n in self.map.all()), default=0)
        emit(self.index_page, self._index_body(peak))
        for node in self.map.all():
            emit(self.pages[id(node)], self._capability_body(site, node, peak))

    def _index_body(self, peak: int) -> str:
        assert self.map is not None and self.index_page is not None
        current = self.index_page.path
        every = self.map.all()
        gaps = sum(1 for n in every if not self.footprint(n))
        overlaps = sum(1 for n in every if len(self.direct[id(n)]) > 1)
        levels = max(n.level for n in every)
        summary = (
            f"{len(every)} capabilit{'y' if len(every) == 1 else 'ies'} "
            f"in {levels} level{'' if levels == 1 else 's'}; "
            f"{gaps} gap{'' if gaps == 1 else 's'}, "
            f"{overlaps} overlap{'' if overlaps == 1 else 's'}"
        )
        boxes = "".join(
            self._box(root, current, peak, inner=1, labels=False)
            for root in self.map.roots
        )
        return (
            f"<h1>{html.escape(self.spec.title)}</h1>"
            f'<p class="subtitle">{summary}</p>'
            f"{_legend()}"
            f'<div class="cap-map">{boxes}</div>'
        )

    def _capability_body(self, site: Site, node: Capability, peak: int) -> str:
        assert self.index_page is not None
        page = self.pages[id(node)]
        current = page.path
        trail = [
            (
                f'<a href="{href(current, self.index_page.path)}">'
                f"{html.escape(self.spec.title)}</a>"
            )
        ] + [
            f'<a href="{href(current, self.pages[id(a)].path)}">{html.escape(a.name)}</a>'
            for a in reversed(node.ancestors())
        ]
        facts = f"Level {node.level}" + (
            f" · {html.escape(node.id)}" if node.id else ""
        )
        body = [
            f'<p class="breadcrumb">{" › ".join(trail)}</p>',
            f"<h1>{html.escape(node.name)}</h1>",
            f'<p class="subtitle">{facts}</p>',
        ]
        if node.description:
            body.append(f"<p>{html.escape(node.description)}</p>")
        direct = self.direct[id(node)]
        footprint = self.footprint(node)
        if not footprint:
            body.append(
                '<p class="cap-flag">A gap: no element claims this capability '
                "or any capability under it.</p>"
            )
        elif len(direct) > 1:
            body.append(
                f'<p class="cap-flag">An overlap: {len(direct)} elements claim '
                "this capability directly.</p>"
            )
        if node.children:
            boxes = "".join(
                self._box(child, current, peak, inner=1, labels=True)
                for child in node.children
            )
            body.append(
                f'<h2>Under it</h2>{_legend()}<div class="cap-map">{boxes}</div>'
            )
        body.append(self._diagram(site, node, page))
        if direct:
            items = "".join(f"<li>{site.element_ref(e, current)}</li>" for e in direct)
            body.append(f'<h2>Claimed by</h2><ul class="elements">{items}</ul>')
        rows = [
            f"<tr><td>{site.element_ref(e, current)}</td>"
            f'<td><a href="{href(current, self.pages[id(below)].path)}">'
            f"{html.escape(below.name)}</a></td></tr>"
            for below in list(node.walk())[1:]
            for e in self.direct[id(below)]
        ]
        if rows:
            body.append(
                "<h2>Through a capability under it</h2>"
                '<table class="related"><thead><tr><th>Element</th>'
                f"<th>Claims</th></tr></thead><tbody>{''.join(rows)}</tbody></table>"
            )
        return "".join(body)

    def _diagram(self, site: Site, node: Capability, page: Page) -> str:
        """Where ``node`` lives in the architecture: what realises it, in
        full, and what that works with, faded; empty when nothing does."""
        found = highlight_view(
            site.workspace,
            site.index,
            f"capability:{page.path}",
            node.name,
            self.footprint(node),
        )
        if found is None:
            return ""
        current = page.path
        node_ids = [
            box["id"] for box in build_view_graph(found.workspace, found.view)["nodes"]
        ]
        svg = render_view(
            found.workspace,
            found.view,
            layout_source=None,
            perspective=site.perspective,
            show_title=False,
            show_legend=False,
            links=box_links(
                node_ids, current, site.index, site.element_pages, site.zoom
            ),
        )
        key = (
            '<p class="cap-key">'
            f'<span><span class="swatch"></span>Realises {html.escape(node.name)}</span>'
            + (
                '<span><span class="swatch faded"></span>Works with it</span>'
                if found.context
                else ""
            )
            + "</p>"
        )
        return (
            f"<h2>In the architecture</h2>{key}"
            f'<div class="diagram natural" data-c4-capability="{html.escape(page.path)}">'
            f"{svg}</div>"
        )

    def _box(
        self, node: Capability, current: str, peak: int, *, inner: int, labels: bool
    ) -> str:
        """``node`` as a box: shaded by its footprint, holding ``inner``
        more levels of boxes, and then its children as labels when
        ``labels``."""
        direct = len(self.direct[id(node)])
        count = len(self.footprint(node))
        classes = ["cap", f"cap-l{node.level}", _heat(count, peak)]
        if direct > 1:
            classes.append("overlap")
        tip = (
            "claimed by nothing"
            if count == 0
            else f"{_elements(count)}: {direct} directly, "
            f"{count - direct} through a capability under it"
        )
        link = href(current, self.pages[id(node)].path)
        parts = [
            f'<div class="{" ".join(classes)}">',
            (
                f'<div class="cap-head"><a href="{link}">{html.escape(node.name)}</a>'
                f'<span class="cap-count" title="{tip}">{count}</span></div>'
            ),
        ]
        if inner > 0 and node.children:
            parts.append('<div class="cap-children">')
            parts.extend(
                self._box(child, current, peak, inner=inner - 1, labels=labels)
                for child in node.children
            )
            parts.append("</div>")
        elif labels and node.children:
            items = "".join(
                f'<li><a href="{href(current, self.pages[id(child)].path)}"'
                + ("" if self.footprint(child) else ' class="gap"')
                + f">{html.escape(child.name)}</a></li>"
                for child in node.children
            )
            parts.append(f'<ul class="cap-labels">{items}</ul>')
        parts.append("</div>")
        return "".join(parts)


def _heat(count: int, peak: int) -> str:
    """The shade class for a footprint of ``count`` when the largest is
    ``peak``."""
    if count == 0 or peak == 0:
        return "gap"
    return f"heat-{min(HEAT_LEVELS, -(-HEAT_LEVELS * count // peak))}"


def _elements(count: int) -> str:
    return f"{count} element{'' if count == 1 else 's'}"


def _legend() -> str:
    return (
        '<p class="cap-legend">'
        '<span><span class="swatch heat-1"></span><span class="swatch heat-4"></span>'
        "elements claiming it, directly or through a capability under it</span>"
        '<span><span class="swatch gap"></span>a gap: claimed by nothing</span>'
        '<span><span class="swatch overlap"></span>an overlap: several elements '
        "claim it directly</span></p>"
    )
