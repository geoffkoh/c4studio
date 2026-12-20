"""The frame every page is written in, and the stylesheet.

Today one layout, ``sidebar``: the navigation in a column on the left,
grouped by section, and the page beside it.
"""

from __future__ import annotations

import html

from c4studio.graph.view_graph import workspace_icon
from c4studio.icons import data_uri
from c4studio.models import Workspace
from c4studio.publish.site import Page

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


def sidebar_page(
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
        + sidebar_nav(pages, current, workspace)
        + f"<main>{body}</main>"
        + "</div>\n</body>\n</html>\n"
    )
