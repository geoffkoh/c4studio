"""The ``decisions`` section: the workspace's ``!adrs``, a page each."""

from __future__ import annotations

import html

from c4studio.markdown import render as render_markdown
from c4studio.models.documentation import Decision
from c4studio.publish.sections import Emit, Section
from c4studio.publish.site import Page, Site, slugify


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
                    subtitle=decision.status,
                ),
            )
            for index, decision in enumerate(site.workspace.documentation.decisions)
        ]

    def plan(self, site: Site) -> list[Page]:
        return [page for _, page in self._pages(site)]

    def write(self, site: Site, emit: Emit) -> None:
        for decision, page in self._pages(site):
            intro: list[str] = [
                f"<h1>{html.escape(page.title)}</h1>",
                '<p class="subtitle">',
            ]
            if decision.status:
                intro.append(
                    f'<span class="status">{html.escape(decision.status)}</span>'
                )
            if decision.date:
                intro.append(f" {html.escape(decision.date)}")
            intro.append("</p>")
            emit(page, "".join(intro) + render_markdown(decision.content))
