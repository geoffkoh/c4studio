"""The ``decisions`` section: the workspace's ``!adrs``, a page each."""

from __future__ import annotations

import html
import re
from urllib.parse import quote

from c4studio.markdown import render as render_markdown
from c4studio.models.documentation import Decision
from c4studio.publish.sections import (
    Emit,
    Section,
    Summary,
    status_headline,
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
        return [page for _, page in self._pages(site)]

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
                intro.append(
                    '<span class="status">'
                    f"{html.escape(status_text(decision.status))}</span>"
                )
            if decision.date:
                intro.append(f" {html.escape(decision.date)}")
            intro.append("</p>")
            emit(
                page,
                "".join(intro)
                + _link_decisions(render_markdown(decision.content), page, targets),
            )


def _link_decisions(body: str, page: Page, targets: dict[str, str]) -> str:
    """``body`` with each link to a decision's fragment (``#3``) pointing at
    that decision's page instead, as seen from ``page``."""

    def point(link: re.Match[str]) -> str:
        target = targets.get(link.group(1))
        return link.group(0) if target is None else f'href="{href(page.path, target)}"'

    return _FRAGMENT.sub(point, body)
