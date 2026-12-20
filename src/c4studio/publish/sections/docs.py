"""The ``docs`` section: the workspace's ``!docs``, a page per section."""

from __future__ import annotations

import html

from c4studio.markdown import render as render_markdown
from c4studio.models.documentation import Section as DocSection
from c4studio.publish.sections import Emit, Section
from c4studio.publish.site import Page, Site, slugify


class DocsSection(Section):
    """Each documentation section, in its declared order."""

    def __init__(self, group: str = "Documentation") -> None:
        self.group = group

    def _pages(self, site: Site) -> list[tuple[DocSection, Page]]:
        sections = sorted(site.workspace.documentation.sections, key=lambda s: s.order)
        return [
            (
                section,
                Page(
                    path=f"docs/{index + 1:02d}-{slugify(section.title)}.html",
                    title=section.title or f"Section {index + 1}",
                    group=self.group,
                ),
            )
            for index, section in enumerate(sections)
        ]

    def plan(self, site: Site) -> list[Page]:
        return [page for _, page in self._pages(site)]

    def write(self, site: Site, emit: Emit) -> None:
        for section, page in self._pages(site):
            # A section that opens with its own `# Heading` supplies the
            # title; adding ours as well printed it twice.
            own_heading = section.content.lstrip().startswith("# ")
            heading = "" if own_heading else f"<h1>{html.escape(page.title)}</h1>"
            emit(page, heading + render_markdown(section.content))
