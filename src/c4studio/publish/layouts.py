"""The frame every page is written in, and the stylesheet.

Two layouts (PP-307). ``sidebar``, the site ``c4 publish`` has always
written: the navigation in a column on the left, grouped by section, and
the page beside it. ``tabs``: the workspace's name and a bar of tabs
across the top, one per section title; when the current tab has several
pages, a list of them down the side.

A layout is a frame with ``$title``, ``$stylesheet``, ``$head``,
``$nav``, ``$subnav``, ``$content`` and ``$scripts`` placeholders, which
a template's ``page.html`` replaces, and a stylesheet, which its
``site.css`` replaces. Every value put into a frame is already HTML,
escaped here. ``$head`` and ``$scripts`` are empty unless the template
is interactive, and sit where an empty value leaves the page exactly as
it was before they existed.
"""

from __future__ import annotations

import html
from collections.abc import Iterable
from string import Template as StringTemplate

from c4studio.graph.view_graph import workspace_icon
from c4studio.icons import data_uri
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


def builtin_frame(layout: str) -> str:
    """The frame ``layout`` uses when a template has no ``page.html``."""
    return TABS_FRAME if layout == "tabs" else SIDEBAR_FRAME


def kind_stylesheets() -> dict[str, str]:
    """The CSS a section kind adds to the built-in stylesheet, by kind."""
    from c4studio.publish.sections.capability_map import (
        STYLESHEET as CAPABILITY_MAP,
    )
    from c4studio.publish.sections.data_flow import STYLESHEET as DATA_FLOW
    from c4studio.publish.sections.data_lineage import STYLESHEET as DATA_LINEAGE

    return {
        "capability-map": CAPABILITY_MAP,
        "data-flow": DATA_FLOW,
        "data-lineage": DATA_LINEAGE,
    }


def builtin_stylesheet(layout: str, kinds: Iterable[str] = ()) -> str:
    """The stylesheet ``layout`` uses when a template has no ``site.css``.

    Args:
        layout: ``sidebar`` or ``tabs``.
        kinds: The template's section kinds. A kind that needs its own
            rules, such as ``capability-map``, adds them, once, so a site
            without it carries none of them.
    """
    sheet = STYLESHEET + TABS_STYLESHEET if layout == "tabs" else STYLESHEET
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
        layout: ``sidebar`` or ``tabs``.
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
    if layout == "tabs":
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
        content=body,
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
