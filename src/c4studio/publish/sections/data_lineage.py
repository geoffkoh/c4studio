"""The ``data-lineage`` section: where each data concept comes from (PP-310).

The tab opens on a glossary of every concept: named by a ``data`` or
``data.owns`` property, or listed in the optional glossary file. Each
concept has a page: its system of record (``data.owns``), a diagram of
the relationships that carry it (built in memory, see
``publish/dataflow.py``), each step traced from the system of record, and
who reads it. It flags a concept with no system of record, with more than
one, and elements that read it from a copy rather than from the system
of record. Every element involved lists the concept on its page.
"""

from __future__ import annotations

import html
from collections import deque
from typing import Any

from c4studio.publish.dataflow import (
    OWNS_PROPERTY,
    Concept,
    DataModel,
    Edge,
    Flow,
    derived_view,
    lift_to_outermost,
    load_glossary,
    read_data,
)
from c4studio.publish.sections import Emit, Section
from c4studio.publish.sections.data_flow import STYLESHEET as DIAGRAM_STYLESHEET
from c4studio.publish.sections.data_flow import diagram
from c4studio.publish.site import Page, Site, href, slugify
from c4studio.publish.template import SectionSpec
from c4studio.publish.yamlfile import TemplateError

#: A step that brings the data into its system of record.
INTO = -1

#: A step between two parts of the system of record.
INSIDE = 0

#: The CSS a lineage page needs, added to the built-in stylesheet when a
#: template has this kind (``layouts.builtin_stylesheet``).
STYLESHEET = (
    DIAGRAM_STYLESHEET
    + """\
.flag { color: #8a5a00; }
.flag::before { content: "⚠ "; }
td.flag::before { content: ""; }
"""
)


class DataLineageSection(Section):
    """A glossary of data concepts, and a lineage page each.

    Args:
        spec: The template's entry, with its optional ``glossary``.
    """

    def __init__(self, spec: SectionSpec) -> None:
        self.spec = spec
        self.group = spec.title
        self.folder = f"data-lineage/{slugify(spec.title)}"
        self.model: DataModel | None = None
        self.pages: dict[str, Page] = {}

    # --- reading ----------------------------------------------------------------

    def prepare(self, site: Site) -> None:
        glossary: list[Concept] = []
        path = self.spec.glossary_path(site.source_dir)
        if path is not None:
            if path.exists():
                glossary = load_glossary(path)
            elif not self.spec.optional:
                raise TemplateError(
                    f"{self.spec.where}.glossary: nothing at {path} "
                    "(add optional: true to publish without it when it is missing)"
                )
        self.model = read_data(site.index, glossary)
        if self.spec.optional and not self.model.concepts:
            # The model names no data: an optional section is left out.
            self.model = None
            return
        used = {"index"}
        for key, concept in self.model.concepts.items():
            base = slugify(concept.name)
            slug, n = base, 2
            while slug in used:
                slug, n = f"{base}-{n}", n + 1
            used.add(slug)
            notes = self._flags(site, key)
            self.pages[key] = Page(
                path=f"{self.folder}/{slug}.html",
                title=concept.name,
                group=self.group,
                subtitle=concept.classification or (notes[0] if notes else ""),
            )
            involved = list(concept.owners) + [
                e
                for flow in self.model.carrying(key)
                for e in (flow.source_id, flow.destination_id)
            ]
            for element_id in dict.fromkeys(involved):
                site.trace(element_id, self.spec.title, self.pages[key])

    def _flags(self, site: Site, key: str) -> list[str]:
        """Short notes on what is off about a concept, worst first."""
        assert self.model is not None
        concept = self.model.concepts[key]
        notes: list[str] = []
        if not concept.owners:
            notes.append("no system of record")
        elif len(concept.owners) > 1:
            notes.append(f"{len(concept.owners)} systems of record")
        if concept.owners and any(
            hops is not None and hops > 1 for _, hops in self.trace(site, key)
        ):
            notes.append("read from a copy")
        if not self.model.carrying(key):
            notes.append("carried by nothing")
        return notes

    def trace(self, site: Site, key: str) -> list[tuple[Flow, int | None]]:
        """Each flow carrying ``key``, with where it stands against the
        system of record: ``INTO`` it, ``INSIDE`` it (both ends within it),
        the number of steps from it (1: read from it), or ``None`` when no
        path leads back to it. Anything inside a system of record counts as
        it: a container reading its own system's data reads from it.
        Into and inside first, then nearest first, then in model order."""
        assert self.model is not None
        flows = self.model.carrying(key)
        owners = set(self.model.concepts[key].owners)

        def inside(element_id: str) -> bool:
            return element_id in owners or any(
                a.id in owners for a in site.index.ancestors(element_id)
            )

        ends = {e for flow in flows for e in (flow.source_id, flow.destination_id)}
        distance: dict[str, int] = {e: 0 for e in ends if inside(e)}
        queue = deque(distance)
        while queue:
            here = queue.popleft()
            for flow in flows:
                if flow.source_id == here and flow.destination_id not in distance:
                    distance[flow.destination_id] = distance[here] + 1
                    queue.append(flow.destination_id)

        def stand(flow: Flow) -> int | None:
            if inside(flow.destination_id):
                return INSIDE if inside(flow.source_id) else INTO
            if flow.source_id in distance:
                return distance[flow.source_id] + 1
            return None

        traced = [(flow, stand(flow)) for flow in flows]
        order = {id(flow): i for i, flow in enumerate(flows)}
        return sorted(
            traced,
            key=lambda item: (item[1] is None, item[1] or 0, order[id(item[0])]),
        )

    # --- pages ------------------------------------------------------------------

    def _index(self) -> Page:
        return Page(
            path=f"{self.folder}/index.html", title=self.spec.title, group=self.group
        )

    def plan(self, site: Site) -> list[Page]:
        if self.model is None:
            return []
        return [self._index()] + [self.pages[key] for key in self.model.concepts]

    def data(self, site: Site) -> dict[str, list[Any]]:
        """Every data concept: what it is, its systems of record and its
        page."""
        if self.model is None:
            return {}
        return {
            "dataConcepts": [
                {
                    key: value
                    for key, value in {
                        "section": self.spec.title,
                        "name": concept.name,
                        "description": concept.description,
                        "classification": concept.classification,
                        "owners": concept.owners,
                        "page": self.pages[ref].path,
                    }.items()
                    if value not in ("", [])
                }
                for ref, concept in self.model.concepts.items()
            ]
        }

    def write(self, site: Site, emit: Emit) -> None:
        if self.model is None:
            return
        page = self._index()
        current = page.path
        rows = []
        for key, concept in self.model.concepts.items():
            owners = ", ".join(site.element_ref(o, current) for o in concept.owners)
            notes = self._flags(site, key)
            rows.append(
                f'<tr><td><a href="{href(current, self.pages[key].path)}">'
                f"{html.escape(concept.name)}</a></td>"
                f"<td>{html.escape(concept.classification)}</td>"
                f"<td>{owners}</td><td>{len(self.model.carrying(key))}</td>"
                f'<td class="flag">{html.escape("; ".join(notes))}</td></tr>'
            )
        count = len(self.model.concepts)
        body = [
            f"<h1>{html.escape(self.spec.title)}</h1>",
            (
                f'<p class="subtitle">{count} data concept{"" if count == 1 else "s"}: '
                "where each is kept, and what carries it.</p>"
            ),
        ]
        if rows:
            body.append(
                '<table class="related"><thead><tr><th>Concept</th>'
                "<th>Classification</th><th>System of record</th><th>Flows</th>"
                f"<th>Notes</th></tr></thead><tbody>{''.join(rows)}</tbody></table>"
            )
        else:
            body.append(
                "<p>No data concepts yet. Name what a relationship carries with a "
                "<code>data</code> property, and the element that keeps it with "
                f"<code>{OWNS_PROPERTY}</code>.</p>"
            )
        emit(page, "".join(body))
        for key in self.model.concepts:
            emit(
                self.pages[key],
                self._concept_body(site, key),
                title=f"{self.model.concepts[key].name} · {self.spec.title}",
            )

    def _concept_body(self, site: Site, key: str) -> str:
        assert self.model is not None
        concept = self.model.concepts[key]
        page = self.pages[key]
        current = page.path
        body = [f"<h1>{html.escape(concept.name)}</h1>"]
        if concept.classification:
            body.append(
                f'<p class="subtitle"><span class="status">'
                f"{html.escape(concept.classification)}</span></p>"
            )
        if concept.description:
            body.append(f"<p>{html.escape(concept.description)}</p>")
        owners = (
            ", ".join(site.element_ref(o, current) for o in concept.owners) or "none"
        )
        body.append(
            '<table class="facts"><tbody><tr><th scope="row">System of record</th>'
            f"<td>{owners}</td></tr></tbody></table>"
        )
        traced = self.trace(site, key)
        if not concept.owners:
            body.append(
                '<p class="flag">No system of record: give the element that keeps '
                f"it the property <code>{OWNS_PROPERTY}</code>.</p>"
            )
        elif len(concept.owners) > 1:
            body.append(
                f'<p class="flag">{len(concept.owners)} systems of record: '
                "which one is the truth?</p>"
            )
        copies = list(
            dict.fromkeys(
                flow.destination_id
                for flow, hops in traced
                if concept.owners and hops is not None and hops > 1
            )
        )
        if copies:
            body.append(
                '<p class="flag">Read from a copy, not from the system of record, by '
                + ", ".join(site.element_ref(e, current) for e in copies)
                + ".</p>"
            )
        if traced:
            lift = lift_to_outermost(
                site.index,
                [e for f, _ in traced for e in (f.source_id, f.destination_id)]
                + concept.owners,
            )
            lines: dict[tuple[str, str], list[str]] = {}
            for flow, _ in traced:
                ends = (lift[flow.source_id], lift[flow.destination_id])
                if ends[0] == ends[1]:
                    continue
                labels = lines.setdefault(ends, [])
                text = flow.description or concept.name
                if text not in labels:
                    labels.append(text)
            workspace, view = derived_view(
                site.workspace,
                site.index,
                f"data-lineage:{slugify(self.spec.title)}:{page.path}",
                concept.name,
                [Edge(s, d, "; ".join(labels)) for (s, d), labels in lines.items()],
                extra_ids=[lift[o] for o in concept.owners],
            )
            body.append(diagram(site, workspace, view, current, layout=False))
            rows = "".join(
                f"<tr><td>{site.element_ref(flow.source_id, current)}</td>"
                f"<td>{site.element_ref(flow.destination_id, current)}</td>"
                f"<td>{html.escape(flow.description)}</td>"
                f"<td>{html.escape(flow.technology)}</td>"
                f"<td>{_step(hops, bool(concept.owners))}</td></tr>"
                for flow, hops in traced
            )
            body.append(
                '<h2>Steps</h2><table class="related"><thead><tr><th>From</th>'
                "<th>To</th><th>Description</th><th>Technology</th>"
                f"<th>From the system of record</th></tr></thead><tbody>{rows}"
                "</tbody></table>"
            )
            readers = list(dict.fromkeys(flow.destination_id for flow, _ in traced))
            body.append(
                '<h2>Read by</h2><ul class="elements">'
                + "".join(f"<li>{site.element_ref(e, current)}</li>" for e in readers)
                + "</ul>"
            )
        else:
            body.append(
                "<p>No relationship carries it yet. Name it in a relationship's "
                "<code>data</code> property.</p>"
            )
        return "".join(body)


def _step(hops: int | None, owned: bool) -> str:
    if not owned:
        return ""
    if hops == INTO:
        return "into it"
    if hops == INSIDE:
        return "inside it"
    if hops is None:
        return '<span class="flag">not traced to it</span>'
    if hops == 1:
        return "read from it"
    return f'<span class="flag">from a copy, {hops} steps away</span>'
