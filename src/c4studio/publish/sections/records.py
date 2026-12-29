"""The ``records`` section: requirements and other records, a page each.

Reads its ``source`` (``publish/records.py``): an index table of every
record, then one page per record with its properties, the elements it
names and its text. Each named element's page lists the record back,
under the section's title, so traceability runs both ways. An element or a
relationship with a record's id among its ``c4studio.badges`` is named by
it too, without being listed (PP-418).
"""

from __future__ import annotations

import html
from typing import Any

from c4studio.lint.model import ModelRelationship
from c4studio.publish.records import Record, load_records
from c4studio.publish.sections import (
    Emit,
    Section,
    Summary,
    nouns,
    status_headline,
    status_pill,
    tallies,
)
from c4studio.publish.site import (
    Page,
    Site,
    element_link,
    href,
    property_value,
    slugify,
)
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
            site.files.add_page(record.folder, record.filename, page.path)
            site.records.setdefault(record.id.casefold(), (record, page))
            for element_id in self._elements(site, record):
                if element_id not in site.index.by_id:
                    site.warnings.append(
                        f'{record.origin}: elements: no element with id "{element_id}"'
                    )
                    continue
                site.trace(element_id, self.spec.title, page)

    @staticmethod
    def _elements(site: Site, record: Record) -> list[str]:
        """The elements a record names, then those that have its badge."""
        use = site.badges.get(record.id.casefold())
        return list(dict.fromkeys([*record.elements, *(use.elements if use else [])]))

    @staticmethod
    def _lines(site: Site, record: Record) -> list[ModelRelationship]:
        """The relationships that have a record's badge."""
        use = site.badges.get(record.id.casefold())
        return use.relationships if use else []

    def plan(self, site: Site) -> list[Page]:
        if self.index_page is None:
            return []
        return [self.index_page] + [page for _, page in self.records]

    def data(self, site: Site) -> dict[str, list[Any]]:
        """The records for the viewer: what a click on a badge shows, and
        what each record's page says."""
        if self.index_page is None:
            return {}
        items = [
            {
                key: value
                for key, value in {
                    "id": record.id,
                    "title": record.title,
                    "type": record.kind,
                    "status": record.status,
                    "description": record.description,
                    "properties": dict(record.properties),
                    "elements": [
                        e for e in self._elements(site, record) if e in site.index.by_id
                    ],
                    "lines": [
                        {"source": r.source_id, "target": r.destination_id}
                        for r in self._lines(site, record)
                    ],
                    "page": page.path,
                }.items()
                if value not in ("", [], {})
            }
            for record, page in self.records
        ]
        return {
            "records": [
                {"title": self.spec.title, "page": self.index_page.path, "items": items}
            ]
        }

    def summary(self, site: Site) -> Summary | None:
        """The records by status."""
        if self.index_page is None or not self.records:
            return None
        counted = tallies([record.status for record, _ in self.records])
        return Summary(
            title=self.spec.title,
            kind="records",
            page=self.index_page.path,
            total=len(self.records),
            noun=nouns(self.spec.title, ("record", "records")),
            headline=status_headline(counted),
            tallies=counted,
        )

    def write(self, site: Site, emit: Emit) -> None:
        if self.index_page is None:
            return
        current = self.index_page.path
        rows = "".join(
            f'<tr><td style="white-space:nowrap"><a href="{href(current, page.path)}">{html.escape(record.id)}'
            f"</a></td><td>{html.escape(record.title)}</td>"
            f"<td>{html.escape(record.status)}</td><td>"
            + ", ".join(
                [
                    *(
                        site.element_ref(e, current)
                        for e in self._elements(site, record)
                    ),
                    *(_line(site, r, current) for r in self._lines(site, record)),
                ]
            )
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
            body.append(f" {status_pill(record.status)}")
        body.append("</p>")
        facts = [("Type", html.escape(record.kind))] if record.kind else []
        facts += [
            (html.escape(key), property_value(value))
            for key, value in record.properties
        ]
        if elements := self._elements(site, record):
            facts.append(
                ("Elements", ", ".join(site.element_ref(e, current) for e in elements))
            )
        if lines := self._lines(site, record):
            facts.append(
                ("Relationships", "<br>".join(_line(site, r, current) for r in lines))
            )
        if facts:
            rows = "".join(
                f'<tr><th scope="row">{k}</th><td>{v}</td></tr>' for k, v in facts
            )
            body.append(f'<table class="facts"><tbody>{rows}</tbody></table>')
        if record.body:
            body.append(site.prose(record.body, record.folder, current))
        return "".join(body)


def _line(site: Site, relationship: ModelRelationship, current: str) -> str:
    """A relationship as its two ends, each linked."""
    return " → ".join(
        element_link(end, current, site.index, site.element_pages)
        for end in (relationship.source_id, relationship.destination_id)
    )


def _title(record: Record) -> str:
    """A record's document title: its id and its title, once each."""
    return record.title if record.title == record.id else f"{record.id} {record.title}"
