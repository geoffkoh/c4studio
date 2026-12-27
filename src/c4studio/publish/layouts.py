"""The frame every page is written in, and the stylesheet.

Three layouts. ``sidebar`` (PP-307), the site ``c4 publish`` has always
written: the navigation in a column on the left, grouped by section, and
the page beside it. ``tabs`` (PP-307): the workspace's name and a bar of
tabs across the top, one per section title; when the current tab has
several pages, a list of them down the side. ``portal`` (PP-316): the
tabs layout dressed as a product site, built on a theme's tokens: an app
bar with the logo, the name and a place for the viewer's search, the
tabs under it, the side list as a card, breadcrumbs, the page in a card,
and a footer.

A layout is a frame with ``$title``, ``$stylesheet``, ``$head``,
``$nav``, ``$subnav``, ``$breadcrumbs``, ``$content``, ``$footer`` and
``$scripts`` placeholders, which a template's ``page.html`` replaces,
and a stylesheet, which its ``site.css`` replaces. Every value put into
a frame is already HTML, escaped here. ``$head`` and ``$scripts`` are
empty unless the template is interactive or themed, and sit where an
empty value leaves the page exactly as it was before they existed; the
``sidebar`` and ``tabs`` frames do not place ``$breadcrumbs`` or
``$footer``, so their pages are unchanged by them.
"""

from __future__ import annotations

import html
from collections.abc import Iterable
from string import Template as StringTemplate

from c4studio.graph.view_graph import workspace_icon
from c4studio.icons.images import data_uri
from c4studio.models import Workspace
from c4studio.publish.site import Page
from c4studio.publish.theme import Theme, theme_head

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
.status.tone-good, .status.tone-warn, .status.tone-bad { color: var(--text); }
.status.tone-good { background: color-mix(in srgb, var(--c4-good, #16a34a) 20%, transparent); }
.status.tone-warn { background: color-mix(in srgb, var(--c4-warn, #d97706) 22%, transparent); }
.status.tone-bad { background: color-mix(in srgb, var(--c4-bad, #dc2626) 18%, transparent); }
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


def logo(workspace: Workspace) -> str:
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


def sidebar_nav(pages: list[Page], current: str, workspace: Workspace) -> str:
    """The navigation column, identical on every page."""
    groups: dict[str, list[Page]] = {}
    for page in pages:
        groups.setdefault(page.group, []).append(page)

    parts = [
        "<nav>",
        f"<h1>{logo(workspace)}{html.escape(workspace.name or 'Workspace')}</h1>",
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


#: The ``sidebar`` frame. Written out exactly as the site always was.
SIDEBAR_FRAME = (
    "<!DOCTYPE html>\n"
    '<html lang="en">\n<head>\n'
    '<meta charset="utf-8">\n'
    '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
    "<title>$title</title>\n"
    '<link rel="stylesheet" href="$stylesheet">\n'
    "$head</head>\n<body>\n"
    '<div class="layout">$nav$subnav<main>$content</main></div>\n'
    "$scripts</body>\n</html>\n"
)

#: The ``tabs`` frame: the header and tab bar, then the side list (when
#: the tab has one) and the page.
TABS_FRAME = (
    "<!DOCTYPE html>\n"
    '<html lang="en">\n<head>\n'
    '<meta charset="utf-8">\n'
    '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
    "<title>$title</title>\n"
    '<link rel="stylesheet" href="$stylesheet">\n'
    "$head</head>\n<body>\n"
    "$nav\n"
    '<div class="layout">$subnav<main>$content</main></div>\n'
    "$scripts</body>\n</html>\n"
)

#: What the ``tabs`` layout adds to the stylesheet. The base rules give
#: every ``nav`` a sidebar column, which is right for the side list; the
#: tab bar undoes them.
TABS_STYLESHEET = """\
.site-header { border-bottom: 1px solid var(--border); padding: 16px 40px 0; }
.site-title { font-size: 18px; font-weight: 600; display: flex; align-items: center; gap: 10px; }
.site-title .logo { max-height: 32px; }
.site-description { color: var(--muted); font-size: 13px; margin: 2px 0 0; }
nav.tabs {
  width: auto;
  flex: none;
  border-right: none;
  padding: 0;
  margin-top: 12px;
  overflow: visible;
}
nav.tabs ul { display: flex; flex-wrap: wrap; gap: 0 28px; }
nav.tabs li { margin: 0; }
nav.tabs a { padding: 8px 0 10px; border-bottom: 2px solid transparent; }
nav.tabs a.current { border-bottom-color: var(--accent); }
nav.subnav h2 { margin-top: 0; }
@media (max-width: 800px) {
  .site-header { padding: 12px 20px 0; }
  nav.tabs { border-bottom: none; }
  nav.tabs ul { gap: 0 18px; }
}
"""


#: What applies a theme's tokens to the ``sidebar`` and ``tabs`` layouts
#: (PP-315), whose own stylesheet predates themes. Written into the
#: site's ``theme.css`` before the theme's own rules, so the theme can
#: override any of them, and only when there is a theme, so a site
#: without one is the site it always was. Every token has a fallback: a
#: theme sets what it cares about.
THEME_BRIDGE = """\
:root {
  --bg: var(--c4-bg, #ffffff);
  --text: var(--c4-text, #1c2530);
  --muted: var(--c4-muted, #6b7684);
  --border: var(--c4-border, #e2e5ea);
  --accent: var(--c4-accent, #1976d2);
}
body {
  font-family: var(--c4-font, -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto,
        Helvetica, Arial, sans-serif);
  background: var(--bg);
  color: var(--text);
}
a { color: var(--accent); }
nav { background: var(--c4-nav-bg, transparent); }
th, pre, .tag { background: var(--c4-subtle, #f5f6f8); }
table { background: var(--c4-surface, transparent); }
.status { background: color-mix(in srgb, var(--accent) 12%, transparent); }
.diagram { background: var(--c4-canvas, #ffffff); border-radius: var(--c4-radius, 8px); }
.site-header {
  background: var(--c4-header-bg, transparent);
  color: var(--c4-header-text, var(--text));
  border-bottom-color: var(--c4-header-border, var(--border));
}
.site-header .site-description { color: var(--c4-header-muted, var(--muted)); }
nav.tabs { background: transparent; }
nav.tabs a { color: var(--c4-header-text, var(--text)); }
nav.tabs a:hover { color: var(--c4-header-accent, var(--accent)); }
nav.tabs a.current {
  color: var(--c4-header-accent, var(--accent));
  border-bottom-color: var(--c4-header-accent, var(--accent));
}
.cap { background: var(--c4-surface, #ffffff); }
"""


def theme_bridge(layout: str) -> str:
    """The rules that apply a theme's tokens to ``layout``."""
    return THEME_BRIDGE


#: The ``portal`` frame (PP-316): the app bar and tabs, then the side
#: card (when the tab has one) beside the breadcrumbs and the page card,
#: then the footer.
PORTAL_FRAME = (
    "<!DOCTYPE html>\n"
    '<html lang="en">\n<head>\n'
    '<meta charset="utf-8">\n'
    '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
    "<title>$title</title>\n"
    '<link rel="stylesheet" href="$stylesheet">\n'
    '$head</head>\n<body class="portal">\n'
    "$nav\n"
    '<div class="portal-body">$subnav'
    '<main>$breadcrumbs<div class="page">$content</div></main></div>\n'
    "$footer\n"
    "$scripts</body>\n</html>\n"
)

#: What the ``portal`` layout adds to the ``tabs`` stylesheet. Every
#: colour is a theme token with a fallback, so the layout reads well with
#: no theme and takes any theme's colours; the defaults sit under
#: ``:where(:root)`` so a theme's ``:root`` wins.
PORTAL_STYLESHEET = """\
:where(:root) {
  --c4-bg: #f4f6fa;
  --c4-surface: #ffffff;
  --c4-subtle: #eef1f6;
  --c4-border: #dbe1ea;
  --c4-text: #172033;
  --c4-muted: #5b6679;
  --c4-accent: #1d4ed8;
  --c4-header-bg: #172033;
  --c4-header-text: #dfe5ef;
  --c4-header-muted: #9aa6ba;
  --c4-header-accent: #ffffff;
  --c4-header-border: #172033;
  --c4-radius: 10px;
  --c4-shadow: 0 1px 2px rgba(16, 24, 40, 0.06), 0 8px 24px rgba(16, 24, 40, 0.08);
  --portal-width: 1360px;
}
body.portal {
  background: var(--c4-bg);
  color: var(--c4-text);
  display: flex;
  flex-direction: column;
  min-height: 100vh;
}
.portal .site-header {
  padding: 0;
  background: var(--c4-header-bg);
  color: var(--c4-header-text);
  border-bottom: 1px solid var(--c4-header-border);
}
.portal-bar,
.portal .site-header nav.tabs,
.portal-body,
.portal-footer {
  max-width: var(--portal-width);
  margin: 0 auto;
  padding-left: 32px;
  padding-right: 32px;
}
.portal-bar { display: flex; align-items: center; gap: 16px; min-height: 60px; }
.portal-brand {
  display: flex;
  align-items: center;
  gap: 10px;
  color: var(--c4-header-accent);
  font-size: 17px;
  font-weight: 650;
  letter-spacing: -0.01em;
  text-decoration: none;
  min-width: 0;
}
.portal-brand span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.portal-brand .logo { display: block; max-height: 30px; max-width: 140px; }
.portal-bar .c4v-app-search { margin-left: auto; }
.portal-bar .c4v-search-trigger {
  background: rgba(255, 255, 255, 0.08);
  border: 1px solid rgba(255, 255, 255, 0.16);
  color: var(--c4-header-text);
  min-width: 220px;
}
.portal-bar .c4v-search-trigger:hover { background: rgba(255, 255, 255, 0.14); }
.portal-bar .c4v-search-trigger kbd { border-color: rgba(255, 255, 255, 0.25); color: var(--c4-header-muted); background: transparent; }
.portal .site-header nav.tabs { margin-top: 0; }
.portal .site-header nav.tabs ul { flex-wrap: nowrap; gap: 0 4px; overflow-x: auto; scrollbar-width: none; }
.portal .site-header nav.tabs li { flex: none; }
.portal .site-header nav.tabs a {
  padding: 10px 12px 11px;
  font-size: 14px;
  font-weight: 500;
  color: var(--c4-header-muted);
  border-bottom: 2px solid transparent;
  white-space: nowrap;
}
.portal .site-header nav.tabs a:hover { color: var(--c4-header-accent); }
.portal .site-header nav.tabs a.current { color: var(--c4-header-accent); border-bottom-color: var(--c4-header-accent); }
.portal-body {
  display: flex;
  align-items: flex-start;
  gap: 24px;
  width: 100%;
  padding-top: 24px;
  padding-bottom: 40px;
  flex: 1;
}
.portal main { flex: 1; min-width: 0; max-width: none; padding: 0; }
.portal nav.subnav {
  flex: 0 0 248px;
  width: 248px;
  position: sticky;
  top: 16px;
  max-height: calc(100vh - 32px);
  overflow-y: auto;
  padding: 14px 10px;
  border: 1px solid var(--c4-border);
  border-right: 1px solid var(--c4-border);
  border-radius: var(--c4-radius);
  background: var(--c4-surface);
  box-shadow: var(--c4-shadow);
}
.portal nav.subnav h2 { margin: 2px 10px 10px; }
.portal nav.subnav a { padding: 6px 10px; border-radius: 6px; font-size: 14px; color: var(--c4-text); }
.portal nav.subnav a:hover { background: var(--c4-subtle); color: var(--c4-text); }
.portal nav.subnav a.current {
  background: color-mix(in srgb, var(--c4-accent) 11%, transparent);
  color: var(--c4-accent);
}
.portal nav.subnav .kind { font-size: 12px; }
.portal nav.crumbs {
  width: auto;
  flex: none;
  margin: 0 0 12px;
  padding: 0 2px;
  border: none;
  background: none;
  overflow: visible;
  font-size: 13px;
  color: var(--c4-muted);
}
.portal nav.crumbs ol { list-style: none; display: flex; flex-wrap: wrap; margin: 0; padding: 0; }
.portal nav.crumbs li { margin: 0; }
.portal nav.crumbs li + li::before { content: "\\203A"; margin: 0 8px; color: var(--c4-muted); }
.portal nav.crumbs a { display: inline; padding: 0; color: var(--c4-muted); text-decoration: none; }
.portal nav.crumbs a:hover { color: var(--c4-accent); text-decoration: underline; }
.portal nav.crumbs [aria-current] { color: var(--c4-text); }
.portal .page {
  background: var(--c4-surface);
  border: 1px solid var(--c4-border);
  border-radius: var(--c4-radius);
  box-shadow: var(--c4-shadow);
  padding: 28px 32px 32px;
}
.portal .page:has(> .dash) { background: none; border: none; box-shadow: none; padding: 0; }
.portal .page a {
  color: var(--c4-accent);
  text-decoration-color: color-mix(in srgb, currentColor 35%, transparent);
  text-underline-offset: 2px;
}
.portal .page a:hover { text-decoration-color: currentColor; }
.portal .page .diagram a { text-decoration: none; }
.portal .page > h1:first-child, .portal .page > .breadcrumb:first-child { margin-top: 0; }
.portal main h1 { font-size: 26px; font-weight: 650; letter-spacing: -0.015em; line-height: 1.25; }
.portal main h2 { font-size: 18px; font-weight: 620; margin-top: 28px; }
.portal main table { width: 100%; border-radius: 8px; overflow: hidden; }
.portal main th, .portal main td { border-left: none; border-right: none; }
.portal main thead th { font-size: 12.5px; text-transform: uppercase; letter-spacing: 0.04em; color: var(--c4-muted); }
.portal .facts th { text-transform: none; letter-spacing: 0; }
.portal .diagram { border-color: var(--c4-border); }
.site-footer { margin-top: 0; padding: 18px 0 26px; border-top: 1px solid var(--c4-border); }
.portal-footer { display: flex; flex-wrap: wrap; justify-content: space-between; gap: 6px 24px; }
@media (max-width: 900px) {
  .portal-bar, .portal .site-header nav.tabs, .portal-body, .portal-footer {
    padding-left: 16px;
    padding-right: 16px;
  }
  .portal-body { display: block; padding-top: 16px; }
  /* The side list becomes a row to scroll, so the page is not a screen
     down. */
  .portal nav.subnav { position: static; width: auto; max-height: none; margin-bottom: 12px; padding: 6px; }
  .portal nav.subnav h2, .portal nav.subnav .kind { display: none; }
  .portal nav.subnav ul { display: flex; gap: 4px; overflow-x: auto; scrollbar-width: none; }
  .portal nav.subnav li { flex: none; margin: 0; }
  .portal nav.subnav a { white-space: nowrap; }
  .portal .page { padding: 20px 18px; }
  .portal-bar .c4v-search-trigger { min-width: 0; }
  .portal-bar .c4v-search-label { display: none; }
}
"""


def builtin_frame(layout: str) -> str:
    """The frame ``layout`` uses when a template has no ``page.html``."""
    if layout == "portal":
        return PORTAL_FRAME
    return TABS_FRAME if layout == "tabs" else SIDEBAR_FRAME


def kind_stylesheets() -> dict[str, str]:
    """The CSS a section kind adds to the built-in stylesheet, by kind."""
    from c4studio.publish.sections.capability_map import (
        STYLESHEET as CAPABILITY_MAP,
    )
    from c4studio.publish.sections.dashboard import STYLESHEET as DASHBOARD
    from c4studio.publish.sections.data_flow import STYLESHEET as DATA_FLOW
    from c4studio.publish.sections.data_lineage import STYLESHEET as DATA_LINEAGE

    return {
        "dashboard": DASHBOARD,
        "capability-map": CAPABILITY_MAP,
        "data-flow": DATA_FLOW,
        "data-lineage": DATA_LINEAGE,
    }


def builtin_stylesheet(layout: str, kinds: Iterable[str] = ()) -> str:
    """The stylesheet ``layout`` uses when a template has no ``site.css``.

    Args:
        layout: ``sidebar``, ``tabs`` or ``portal``.
        kinds: The template's section kinds. A kind that needs its own
            rules, such as ``capability-map``, adds them, once, so a site
            without it carries none of them.
    """
    sheet = STYLESHEET
    if layout in ("tabs", "portal"):
        sheet += TABS_STYLESHEET
    if layout == "portal":
        sheet += PORTAL_STYLESHEET
    extra = kind_stylesheets()
    for kind in dict.fromkeys(kinds):
        sheet += extra.get(kind, "")
    return sheet


def tabs_nav(
    pages: list[Page], current_tab: str, current: str, workspace: Workspace
) -> str:
    """The header and tab bar: one tab per section title, in order, each
    opening the first page under it."""
    first: dict[str, Page] = {}
    for page in pages:
        first.setdefault(page.group, page)
    depth = current.count("/")
    parts = [
        '<header class="site-header">',
        (
            '<div class="site-title">'
            f"{logo(workspace)}{html.escape(workspace.name or 'Workspace')}</div>"
        ),
    ]
    if workspace.description:
        parts.append(
            f'<p class="site-description">{html.escape(workspace.description)}</p>'
        )
    parts.append('<nav class="tabs" aria-label="Sections"><ul>')
    for tab, page in first.items():
        href = ("../" * depth) + page.path
        here = ' class="current" aria-current="page"' if tab == current_tab else ""
        parts.append(f'<li><a href="{href}"{here}>{html.escape(tab)}</a></li>')
    parts.append("</ul></nav></header>")
    return "".join(parts)


def portal_nav(
    pages: list[Page], current_tab: str, current: str, workspace: Workspace
) -> str:
    """The app bar (logo and name, home; a slot the viewer puts its search
    in) and the tab bar under it (PP-316)."""
    first: dict[str, Page] = {}
    for page in pages:
        first.setdefault(page.group, page)
    root = "../" * current.count("/")
    parts = [
        '<header class="site-header portal-header">',
        '<div class="portal-bar">',
        (
            f'<a class="portal-brand" href="{root}index.html">{logo(workspace)}'
            f"<span>{html.escape(workspace.name or 'Workspace')}</span></a>"
        ),
        '<span class="c4v-app-search"></span>',
        "</div>",
        '<nav class="tabs" aria-label="Sections"><ul>',
    ]
    for tab, page in first.items():
        here = ' class="current" aria-current="page"' if tab == current_tab else ""
        parts.append(
            f'<li><a href="{root}{page.path}"{here}>{html.escape(tab)}</a></li>'
        )
    parts.append("</ul></nav></header>")
    return "".join(parts)


def breadcrumbs(pages: list[Page], current_tab: str, current: str, title: str) -> str:
    """Where a page sits: home, its tab, and the page when it is not the
    tab's first. Empty on the front page (PP-316)."""
    if current == "index.html":
        return ""
    root = "../" * current.count("/")
    first = next((page for page in pages if page.group == current_tab), None)
    items = [f'<li><a href="{root}index.html">Home</a></li>']
    if first is None or first.path == current:
        items.append(f'<li aria-current="page">{html.escape(current_tab)}</li>')
    else:
        items.append(
            f'<li><a href="{root}{first.path}">{html.escape(current_tab)}</a></li>'
        )
        items.append(f'<li aria-current="page">{html.escape(title)}</li>')
    return (
        f'<nav class="crumbs" aria-label="Breadcrumb"><ol>{"".join(items)}</ol></nav>'
    )


def footer(workspace: Workspace) -> str:
    """The site's footer: its name, and what it is (PP-316)."""
    return (
        '<footer class="site-footer"><div class="portal-footer">'
        f"<span>{html.escape(workspace.name or 'Workspace')}</span>"
        "<span>Published with c4studio. Every file is in this folder, "
        "so it works offline.</span></div></footer>"
    )


def tabs_subnav(pages: list[Page], current_tab: str, current: str) -> str:
    """The current tab's pages down the side, when it has more than one."""
    mine = [page for page in pages if page.group == current_tab]
    if len(mine) < 2:
        return ""
    depth = current.count("/")
    parts = [
        f'<nav class="subnav" aria-label="{html.escape(current_tab)}">',
        f"<h2>{html.escape(current_tab)}</h2><ul>",
    ]
    for page in mine:
        href = ("../" * depth) + page.path
        css = ' class="current"' if page.path == current else ""
        subtitle = (
            f'<div class="kind">{html.escape(page.subtitle)}</div>'
            if page.subtitle
            else ""
        )
        parts.append(
            f'<li><a href="{href}"{css}>{html.escape(page.title)}{subtitle}</a></li>'
        )
    parts.append("</ul></nav>")
    return "".join(parts)


def render_page(
    *,
    layout: str,
    frame: str | None,
    title: str,
    body: str,
    pages: list[Page],
    current: str,
    current_tab: str,
    workspace: Workspace,
    interactive: bool = False,
    theme: Theme | None = None,
) -> str:
    """Wrap ``body`` in the site's frame.

    Args:
        layout: ``sidebar``, ``tabs`` or ``portal``.
        frame: The template's ``page.html``, or ``None`` for the layout's.
        title: The document's ``<title>``, as text.
        body: The page's content, as HTML.
        pages: The whole navigation.
        current: This page's path.
        current_tab: The title of the section that wrote this page.
        workspace: The workspace, for its name and logo.
        interactive: Load c4studio's viewer: its stylesheet in the head,
            the model it reads and its script at the end of the page
            (PP-313, PP-314).
        theme: The site's theme, whose fonts and stylesheet follow every
            other stylesheet (PP-315).
    """
    if layout == "portal":
        nav = portal_nav(pages, current_tab, current, workspace)
        subnav = tabs_subnav(pages, current_tab, current)
    elif layout == "tabs":
        nav = tabs_nav(pages, current_tab, current, workspace)
        subnav = tabs_subnav(pages, current_tab, current)
    else:
        nav = sidebar_nav(pages, current, workspace)
        subnav = ""
    root = "../" * current.count("/")
    return StringTemplate(frame or builtin_frame(layout)).substitute(
        title=html.escape(title),
        stylesheet=root + "site.css",
        head=(viewer_head(root) if interactive else "")
        + (theme_head(theme, root) if theme else ""),
        nav=nav,
        subnav=subnav,
        breadcrumbs=breadcrumbs(pages, current_tab, current, title),
        content=body,
        footer=footer(workspace),
        scripts=viewer_scripts(root) if interactive else "",
    )


#: Where the viewer and its data sit in a published site (PP-313).
MODEL_SCRIPT = "model.js"
VIEWER_SCRIPT = "assets/viewer.js"
VIEWER_STYLESHEET = "assets/viewer.css"


def viewer_head(root: str) -> str:
    """The viewer's stylesheet, after the site's own (PP-314). Its rules
    only touch what the viewer adds, so a page reads the same until the
    script runs."""
    return f'<link rel="stylesheet" href="{root}{VIEWER_STYLESHEET}">\n'


def viewer_scripts(root: str) -> str:
    """The tags that load the model and the viewer, from a page ``root``
    away from the site's top.

    Classic scripts, not modules: a browser refuses a module from a
    ``file://`` page, and a published site must work opened from disk.
    The model first, so the viewer finds it when it runs.
    """
    return (
        f'<script src="{root}{MODEL_SCRIPT}"></script>\n'
        f'<script src="{root}{VIEWER_SCRIPT}"></script>\n'
    )
