"""The ``docs`` section: the workspace's ``!docs``, a page per section."""

from __future__ import annotations

import html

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
        pages = self._pages(site)
        for section, page in pages:
            site.files.add_page(section.folder, section.filename, page.path)
        return [page for _, page in pages]

    def write(self, site: Site, emit: Emit) -> None:
        for section, page in self._pages(site):
            # A section that opens with its own `# Heading` supplies the
            # title; adding ours as well printed it twice.
            own_heading = section.content.lstrip().startswith("# ")
            heading = "" if own_heading else f"<h1>{html.escape(page.title)}</h1>"
            emit(page, heading + site.prose(section.content, section.folder, page.path))
