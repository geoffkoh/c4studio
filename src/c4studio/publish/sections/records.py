"""The ``records`` section: requirements and other records, a page each.

Reads its ``source`` (``publish/records.py``): an index table of every
record, then one page per record with its properties, the elements it
names and its text. Each named element's page lists the record back,
under the section's title, so traceability runs both ways.
"""

from __future__ import annotations

import html

from c4studio.markdown import render as render_markdown
from c4studio.publish.records import Record, load_records
from c4studio.publish.sections import Emit, Section
from c4studio.publish.site import Page, Site, href, slugify, target_id
from c4studio.publish.template import SectionSpec
from c4studio.publish.yamlfile import TemplateError


class RecordsSection(Section):
    """An index of the records at a section's ``source``, and a page each.

    Args:
        spec: The template's entry, with its ``source``.
    """

    def __init__(self, spec: SectionSpec) -> None:
        self.spec = spec
        self.group = spec.title
        self.folder = f"records/{slugify(spec.title)}"
        self.records: list[tuple[Record, Page]] = []
        self.index_page: Page | None = None

    def prepare(self, site: Site) -> None:
        source = self.spec.source_path(site.source_dir)
        assert source is not None  # a records section always has one
        if not source.exists():
            if self.spec.optional:
                return
            raise TemplateError(
                f"{self.spec.where}.source: nothing at {source} "
                "(add optional: true to leave the section out when it is missing)"
            )
        records = load_records(source)
        self.index_page = Page(
            path=f"{self.folder}/index.html", title=self.spec.title, group=self.group
        )
        used = {"index"}
        for record in records:
            base = slugify(record.id)
            slug, n = base, 2
            while slug in used:
                slug, n = f"{base}-{n}", n + 1
            used.add(slug)
            page = Page(
                path=f"{self.folder}/{slug}.html",
                title=record.title,
                group=self.group,
                subtitle=" · ".join(p for p in (record.id, record.status) if p),
            )
            self.records.append((record, page))
            for element_id in record.elements:
                if element_id not in site.index.by_id:
                    site.warnings.append(
                        f'{record.origin}: elements: no element with id "{element_id}"'
                    )
                    continue
                pages = site.records.setdefault(target_id(site.index, element_id), [])
                if (self.spec.title, page) not in pages:
                    pages.append((self.spec.title, page))

    def plan(self, site: Site) -> list[Page]:
        if self.index_page is None:
            return []
        return [self.index_page] + [page for _, page in self.records]

    def _element(self, site: Site, element_id: str, current: str) -> str:
        """An element a record names: a link to its page, else its name."""
        if element_id not in site.index.by_id:
            return html.escape(element_id)
        target = target_id(site.index, element_id)
        page = site.element_pages.get(target)
        if page is not None:
            return f'<a href="{href(current, page.path)}">{html.escape(page.title)}</a>'
        element = site.index.by_id[target]
        return html.escape(element.name or element.id)

    def write(self, site: Site, emit: Emit) -> None:
        if self.index_page is None:
            return
        current = self.index_page.path
        rows = "".join(
            f'<tr><td><a href="{href(current, page.path)}">{html.escape(record.id)}'
            f"</a></td><td>{html.escape(record.title)}</td>"
            f"<td>{html.escape(record.status)}</td><td>"
            + ", ".join(self._element(site, e, current) for e in record.elements)
            + "</td></tr>"
            for record, page in self.records
        )
        emit(
            self.index_page,
            f"<h1>{html.escape(self.spec.title)}</h1>"
            f'<p class="subtitle">{len(self.records)} '
            f"record{'' if len(self.records) == 1 else 's'}</p>"
            '<table class="records"><thead><tr><th>ID</th><th>Title</th>'
            f"<th>Status</th><th>Elements</th></tr></thead><tbody>{rows}"
            "</tbody></table>",
        )
        for record, page in self.records:
            emit(page, self._body(site, record, page), title=_title(record))

    def _body(self, site: Site, record: Record, page: Page) -> str:
        current = page.path
        body = [f"<h1>{html.escape(record.title)}</h1>", '<p class="subtitle">']
        body.append(html.escape(record.id))
        if record.status:
            body.append(f' <span class="status">{html.escape(record.status)}</span>')
        body.append("</p>")
        facts = [
            (html.escape(key), html.escape(value)) for key, value in record.properties
        ]
        if record.elements:
            facts.append(
                (
                    "Elements",
                    ", ".join(self._element(site, e, current) for e in record.elements),
                )
            )
        if facts:
            rows = "".join(
                f'<tr><th scope="row">{k}</th><td>{v}</td></tr>' for k, v in facts
            )
            body.append(f'<table class="facts"><tbody>{rows}</tbody></table>')
        if record.body:
            body.append(render_markdown(record.body))
        return "".join(body)


def _title(record: Record) -> str:
    """A record's document title: its id and its title, once each."""
    return record.title if record.title == record.id else f"{record.id} {record.title}"
