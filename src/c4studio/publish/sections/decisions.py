"""The ``decisions`` section: the workspace's ``!adrs``, a page each."""

from __future__ import annotations

import html
import re
from urllib.parse import quote

from c4studio.models.documentation import Decision
from c4studio.publish.sections import (
    Emit,
    Section,
    Summary,
    status_headline,
    status_pill,
    status_text,
    tallies,
)
from c4studio.publish.site import Page, Site, href, slugify

#: A link to a fragment, which is how the ADR reader writes one decision's
#: link to another (``#3``).
_FRAGMENT = re.compile(r'href="(#[^"]*)"')


class DecisionsSection(Section):
    """Each architecture decision record, with its status and date."""

    def __init__(self, group: str = "Decisions") -> None:
        self.group = group

    def _pages(self, site: Site) -> list[tuple[Decision, Page]]:
        return [
            (
                decision,
                Page(
                    path=f"decisions/{slugify(decision.id or str(index + 1))}.html",
                    title=decision.title or f"Decision {decision.id}",
                    group=self.group,
                    subtitle=status_text(decision.status),
                ),
            )
            for index, decision in enumerate(site.workspace.documentation.decisions)
        ]

    def plan(self, site: Site) -> list[Page]:
        pages = self._pages(site)
        for decision, page in pages:
            site.files.add_page(decision.folder, decision.filename, page.path)
        return [page for _, page in pages]

    def summary(self, site: Site) -> Summary | None:
        """The decisions by status."""
        pages = self._pages(site)
        if not pages:
            return None
        counted = tallies([decision.status for decision, _ in pages])
        return Summary(
            title=self.group,
            kind="decisions",
            page=pages[0][1].path,
            total=len(pages),
            noun=("decision", "decisions"),
            headline=status_headline(counted),
            tallies=counted,
        )

    def write(self, site: Site, emit: Emit) -> None:
        pages = self._pages(site)
        # A decision linking to another links to its page.
        targets = {
            "#" + quote(decision.id, safe=""): page.path
            for decision, page in pages
            if decision.id
        }
        for decision, page in pages:
            intro: list[str] = [
                f"<h1>{html.escape(page.title)}</h1>",
                '<p class="subtitle">',
            ]
            if decision.status:
                intro.append(status_pill(decision.status))
            if decision.date:
                intro.append(f" {html.escape(decision.date)}")
            intro.append("</p>")
            emit(
                page,
                "".join(intro)
                + _link_decisions(
                    site.prose(
                        _without_heading(decision, page.title),
                        decision.folder,
                        page.path,
                    ),
                    page,
                    targets,
                ),
            )


#: The record's own title line, ``# 3. Use events`` or ``# Use events``.
_TITLE_LINE = re.compile(r"^#[ \t]+(?:\d+[.:][ \t]*)?(?P<title>.+?)[ \t]*$")
#: adr-tools' ``Date: 2026-01-02`` line under the title.
_DATE_LINE = re.compile(r"^date:[ \t]*\S.*$", re.IGNORECASE)


def _without_heading(decision: Decision, title: str) -> str:
    """The record's text without what the page heading already says.

    Every ADR format opens with its title as a ``#`` heading, and adr-tools
    follows it with a ``Date:`` line; the page shows both above the text,
    so the page said them twice (PP-332). Only a heading that *is* the
    page's title goes, and a date line only straight after it, so a record
    that opens differently is left as written.
    """
    lines = decision.content.split("\n")
    start = 0
    while start < len(lines) and not lines[start].strip():
        start += 1
    if start == len(lines):
        return decision.content
    heading = _TITLE_LINE.match(lines[start])
    if heading is None or heading.group("title") != title:
        return decision.content
    rest = start + 1
    while rest < len(lines) and not lines[rest].strip():
        rest += 1
    if decision.date and rest < len(lines) and _DATE_LINE.match(lines[rest].strip()):
        rest += 1
    return "\n".join(lines[rest:]).lstrip("\n")


def _link_decisions(body: str, page: Page, targets: dict[str, str]) -> str:
    """``body`` with each link to a decision's fragment (``#3``) pointing at
    that decision's page instead, as seen from ``page``."""

    def point(link: re.Match[str]) -> str:
        target = targets.get(link.group(1))
        return link.group(0) if target is None else f'href="{href(page.path, target)}"'

    return _FRAGMENT.sub(point, body)
