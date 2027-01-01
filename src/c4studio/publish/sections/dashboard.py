"""The ``dashboard`` section: a front page that reads like one (PP-316).

The site's ``index.html``, as an ``overview`` is, but laid out as a
dashboard: the workspace's name and description, a row of counts (the
elements by kind, the views, the relationships, and what each other
section holds), a card per section that reports a state (how much of the
capability map is realised, the requirements and the decisions by
status), and the key views as cards to open.

It knows no other kind: each section says what it holds through
``Section.summary``, which ``publish`` collects into ``Site.summaries``
once every section has planned. Drawn in HTML and CSS only, so it reads
the same without script.
"""

from __future__ import annotations

import html
import re

from c4studio.models.enums import ViewType
from c4studio.publish.sections import Emit, Section, Summary
from c4studio.publish.sections.catalogue import CATALOGUE_PATH
from c4studio.publish.site import INSTANCE_KINDS, Page, Site, href

#: Where a view type comes among the key views: the wide picture first.
VIEW_RANK = {
    ViewType.SYSTEM_LANDSCAPE: 0,
    ViewType.SYSTEM_CONTEXT: 1,
    ViewType.CONTAINER: 2,
    ViewType.DYNAMIC: 3,
    ViewType.DEPLOYMENT: 4,
    ViewType.COMPONENT: 5,
    ViewType.CUSTOM: 6,
}

#: How many views the dashboard offers as cards.
KEY_VIEWS = 6

#: The element kinds the dashboard counts, in the order it lists them,
#: with their names, singular and plural.
COUNTED_KINDS: tuple[tuple[str, str, str], ...] = (
    ("person", "person", "people"),
    ("softwareSystem", "system", "systems"),
    ("container", "container", "containers"),
    ("component", "component", "components"),
    ("deploymentNode", "deployment node", "deployment nodes"),
)

#: The CSS a dashboard needs, added to the built-in stylesheet when a
#: template has this kind (``layouts.builtin_stylesheet``). Colours come
#: from a theme's tokens, with fallbacks for a site without one.
STYLESHEET = """\
.dash .dash-hero h1 { margin: 0 0 6px; }
.dash h2 { margin-top: 0; }
.dash a.stat, .dash a.view-card { text-decoration: none; color: var(--c4-text, #1c2530); }
.dash .meters a { text-decoration: none; }
.dash-hero .subtitle { max-width: 70ch; }
.dash-stats {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(170px, 1fr));
  gap: 12px;
  margin: 20px 0 28px;
}
.stat {
  display: flex;
  flex-direction: column;
  gap: 2px;
  padding: 14px 16px;
  border: 1px solid var(--c4-border, #e2e5ea);
  border-radius: var(--c4-radius, 8px);
  background: var(--c4-surface, #ffffff);
  color: var(--c4-text, #1c2530);
  text-decoration: none;
}
a.stat:hover { border-color: var(--c4-accent, #1976d2); }
.stat-value { font-size: 28px; font-weight: 650; line-height: 1.15; font-variant-numeric: tabular-nums; }
.stat-label { font-weight: 600; font-size: 14px; }
.stat-note { color: var(--c4-muted, #6b7684); font-size: 12.5px; }
.dash-grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
  gap: 16px;
  margin-bottom: 28px;
}
.dash-card {
  padding: 16px 18px;
  border: 1px solid var(--c4-border, #e2e5ea);
  border-radius: var(--c4-radius, 8px);
  background: var(--c4-surface, #ffffff);
}
.dash .dash-card h2 { font-size: 16px; margin: 0 0 2px; }
.dash .dash-card h2 a { color: inherit; text-decoration: none; }
.dash .dash-card h2 a:hover { color: var(--c4-accent, #1976d2); }
.dash-headline { color: var(--c4-muted, #6b7684); font-size: 13px; margin: 0 0 12px; }
.bar {
  display: flex;
  height: 10px;
  border-radius: 5px;
  overflow: hidden;
  background: var(--c4-subtle, #f0f1f4);
}
.bar > span { display: block; min-width: 3px; }
.bar > span + span { border-left: 2px solid var(--c4-surface, #ffffff); }
.tone-good { background: var(--c4-good, #16a34a); }
.tone-warn { background: var(--c4-warn, #d97706); }
.tone-bad { background: var(--c4-bad, #dc2626); }
.tone-none { background: var(--c4-neutral, #94a3b8); }
.dash-legend {
  list-style: none;
  display: flex;
  flex-wrap: wrap;
  gap: 4px 14px;
  margin: 10px 0 0;
  padding: 0;
  font-size: 13px;
}
.dash-legend .swatch {
  display: inline-block;
  width: 10px;
  height: 10px;
  border-radius: 3px;
  margin-right: 6px;
  vertical-align: 0;
}
.dash-legend b { font-variant-numeric: tabular-nums; margin-left: 4px; }
.meters { list-style: none; margin: 14px 0 0; padding: 0; display: grid; gap: 8px; }
.meters li {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 90px;
  grid-template-areas: "name note" "meter meter";
  gap: 3px 10px;
  font-size: 13px;
}
.meters a { grid-area: name; color: var(--c4-text, #1c2530); text-decoration: none; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.meters a:hover { color: var(--c4-accent, #1976d2); }
.meter-note { grid-area: note; color: var(--c4-muted, #6b7684); text-align: right; font-variant-numeric: tabular-nums; }
.meter { grid-area: meter; height: 6px; border-radius: 3px; background: var(--c4-subtle, #f0f1f4); overflow: hidden; }
.meter > span { display: block; height: 100%; background: var(--c4-accent, #1976d2); border-radius: 3px; }
.view-cards {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 12px;
}
.view-card {
  display: flex;
  flex-direction: column;
  gap: 4px;
  padding: 14px 16px;
  border: 1px solid var(--c4-border, #e2e5ea);
  border-radius: var(--c4-radius, 8px);
  background: var(--c4-surface, #ffffff);
  color: var(--c4-text, #1c2530);
  text-decoration: none;
}
.view-card:hover { border-color: var(--c4-accent, #1976d2); }
.view-type {
  align-self: flex-start;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--c4-accent, #1976d2);
}
.view-title { font-weight: 600; }
.view-desc { color: var(--c4-muted, #6b7684); font-size: 13px; }
.view-meta { color: var(--c4-muted, #6b7684); font-size: 12px; margin-top: auto; padding-top: 6px; }
"""


def view_type_label(view_type: ViewType) -> str:
    """``systemLandscape`` → ``System landscape``."""
    words = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", view_type.value).lower()
    return words[:1].upper() + words[1:]


def _plural(n: int, one: str, many: str) -> str:
    return f"{n} {one if n == 1 else many}"


class DashboardSection(Section):
    """The site's front page as a dashboard."""

    def __init__(self, group: str = "Overview") -> None:
        self.group = group

    def plan(self, site: Site) -> list[Page]:
        return [Page(path="index.html", title=self.group, group=self.group)]

    def write(self, site: Site, emit: Emit) -> None:
        workspace = site.workspace
        page = self.plan(site)[0]
        body = ['<div class="dash">', '<div class="dash-hero">']
        body.append(f"<h1>{html.escape(workspace.name or 'Workspace')}</h1>")
        if workspace.description:
            body.append(f'<p class="subtitle">{html.escape(workspace.description)}</p>')
        body.append("</div>")
        body.append(self._stats(site, page.path))
        cards = [self._card(summary, page.path) for summary in site.summaries]
        if cards:
            body.append(f'<div class="dash-grid">{"".join(cards)}</div>')
        body.append(self._views(site, page.path))
        body.append("</div>")
        emit(page, "".join(body), title=workspace.name or "Workspace")

    # --- the parts ----------------------------------------------------------------

    def _stats(self, site: Site, current: str) -> str:
        counts: dict[str, int] = {}
        for element in site.index.elements:
            if site.index.by_id.get(element.id) is element:
                counts[element.kind] = counts.get(element.kind, 0) + 1
        elements = sum(n for kind, n in counts.items() if kind not in INSTANCE_KINDS)
        breakdown = " · ".join(
            _plural(counts[kind], one, many)
            for kind, one, many in COUNTED_KINDS
            if counts.get(kind)
        )
        relationships = sum(
            1
            for r in site.index.relationships
            if not r.derived
            and not any(
                (end := site.index.by_id.get(i)) is not None
                and end.kind in INSTANCE_KINDS
                for i in (r.source_id, r.destination_id)
            )
        )
        tiles = [
            _tile(
                str(elements),
                "Elements",
                breakdown,
                href(current, CATALOGUE_PATH) if site.catalogue else "",
            ),
            _tile(
                str(len(site.views)),
                "Views",
                f"drawing {_plural(len(site.drawn_in), 'element', 'elements')}",
                href(current, site.views[0][1].path) if site.views else "",
            ),
            _tile(str(relationships), "Relationships", "between elements", ""),
        ]
        tiles.extend(
            _tile(
                str(summary.total),
                summary.title,
                summary.headline or summary.counted(),
                href(current, summary.page),
            )
            for summary in site.summaries
        )
        return f'<div class="dash-stats">{"".join(tiles)}</div>'

    def _card(self, summary: Summary, current: str) -> str:
        parts = [
            '<section class="dash-card">',
            (
                f'<h2><a href="{href(current, summary.page)}">'
                f"{html.escape(summary.title)}</a></h2>"
            ),
            (
                '<p class="dash-headline">'
                f"{html.escape(summary.headline or summary.counted())}</p>"
            ),
        ]
        shown = [t for t in summary.tallies if t.count]
        total = sum(t.count for t in shown)
        if total:
            described = ", ".join(f"{t.label}: {t.count}" for t in shown)
            segments = "".join(
                f'<span class="tone-{t.tone or "none"}" style="width: {100 * t.count / total:.2f}%"'
                f' title="{html.escape(t.label)}: {t.count}"></span>'
                for t in shown
            )
            parts.append(
                f'<div class="bar" role="img" aria-label="{html.escape(described)}">'
                f"{segments}</div>"
            )
            legend = "".join(
                f'<li><span class="swatch tone-{t.tone or "none"}"></span>'
                f"{html.escape(t.label)}<b>{t.count}</b></li>"
                for t in shown
            )
            parts.append(f'<ul class="dash-legend">{legend}</ul>')
        if summary.meters:
            rows = []
            for meter in summary.meters:
                share = 100 * meter.value / meter.total if meter.total else 0
                note = f"{meter.value} of {meter.total}"
                rows.append(
                    f'<li><a href="{href(current, meter.page)}">'
                    f"{html.escape(meter.label)}</a>"
                    f'<span class="meter-note" title="{html.escape(meter.note)}">'
                    f"{note}</span>"
                    f'<span class="meter" role="img" aria-label="{note}">'
                    f'<span style="width: {share:.2f}%"></span></span></li>'
                )
            parts.append(f'<ul class="meters">{"".join(rows)}</ul>')
        parts.append("</section>")
        return "".join(parts)

    def _views(self, site: Site, current: str) -> str:
        ranked = sorted(
            enumerate(site.views),
            key=lambda item: (VIEW_RANK.get(item[1][0].type, len(VIEW_RANK)), item[0]),
        )
        cards = []
        for _, (view, page) in ranked[:KEY_VIEWS]:
            boxes = len(site.view_nodes.get(page.path, []))
            description = (
                f'<span class="view-desc">{html.escape(view.description)}</span>'
                if view.description
                else ""
            )
            cards.append(
                f'<a class="view-card" href="{href(current, page.path)}">'
                f'<span class="view-type">{view_type_label(view.type)}</span>'
                f'<span class="view-title">{html.escape(page.title)}</span>'
                f"{description}"
                f'<span class="view-meta">{_plural(boxes, "element", "elements")}'
                "</span></a>"
            )
        if not cards:
            return ""
        return (
            '<section class="dash-views"><h2>Key views</h2>'
            f'<div class="view-cards">{"".join(cards)}</div></section>'
        )


def _tile(value: str, label: str, note: str, link: str) -> str:
    """One count: a link when it has somewhere to go."""
    inner = (
        f'<span class="stat-value">{html.escape(value)}</span>'
        f'<span class="stat-label">{html.escape(label)}</span>'
        + (f'<span class="stat-note">{html.escape(note)}</span>' if note else "")
    )
    if link:
        return f'<a class="stat" href="{link}">{inner}</a>'
    return f'<div class="stat">{inner}</div>'
