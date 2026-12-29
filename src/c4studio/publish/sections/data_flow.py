"""The ``data-flow`` section: what data moves between what (PP-310).

The tab opens on one diagram, built in memory: every element at the
section's ``level`` (``system`` or ``container``) with a relationship
that carries data, and every such relationship, lifted to that level and
labelled with the concepts it carries rather than its description (see
``publish/dataflow.py``). A table of the same flows follows. Dynamic
views marked ``c4studio.publish.dataFlow`` get a page each in the tab,
drawn as declared, layout file and all.
"""

from __future__ import annotations

import html
from typing import Any

from c4studio.graph.titles import shown_title
from c4studio.graph.view_graph import build_view_graph
from c4studio.models import View, Workspace
from c4studio.publish.dataflow import (
    DATA_PROPERTY,
    DataModel,
    Edge,
    at_level,
    derived_view,
    is_data_flow_view,
    read_data,
)
from c4studio.publish.sections import Emit, Section
from c4studio.publish.sections.views import box_links
from c4studio.publish.site import Page, Site, slugify
from c4studio.publish.template import SectionSpec
from c4studio.render import render_view

#: The CSS a data diagram needs, added to the built-in stylesheet when a
#: template has this kind (``layouts.builtin_stylesheet``). A diagram built
#: in memory is drawn at its own size, shrunk only to fit: a long chain of
#: flows is tall and narrow, and stretched to the page's width it would be
#: several screens high.
STYLESHEET = """\
.diagram.natural svg { width: auto; max-width: 100%; margin: 0 auto; }
"""


def diagram(
    site: Site, workspace: Workspace, view: View, current: str, *, layout: bool
) -> str:
    """``view`` of ``workspace`` drawn for the page at ``current``, every
    box a link, as the views section draws one.

    Args:
        layout: Honour the layout file. Only for a declared view: an
            in-memory one has none, and must never read another's.
    """
    node_ids = [node["id"] for node in build_view_graph(workspace, view)["nodes"]]
    svg = render_view(
        workspace,
        view,
        layout_source=site.layout_source if layout else None,
        perspective=site.perspective,
        show_title=False,
        links=box_links(node_ids, current, site.index, site.element_pages, site.zoom),
    )
    css = "diagram" if layout else "diagram natural"
    return f'<div class="{css}">{svg}</div>'


class DataFlowSection(Section):
    """The logical data flow at a level, and a page per marked dynamic view.

    Args:
        spec: The template's entry, with its ``level``.
    """

    def __init__(self, spec: SectionSpec) -> None:
        self.spec = spec
        self.group = spec.title
        self.folder = f"data-flow/{slugify(spec.title)}"
        self.model: DataModel | None = None
        self.edges: list[tuple[Edge, list[str]]] = []

    def prepare(self, site: Site) -> None:
        self.model = read_data(site.index)
        lines: dict[tuple[str, str], tuple[list[str], list[str]]] = {}
        for flow in self.model.flows:
            source = at_level(site.index, flow.source_id, self.spec.level)
            destination = at_level(site.index, flow.destination_id, self.spec.level)
            if source is None or destination is None or source == destination:
                continue
            concepts, technologies = lines.setdefault((source, destination), ([], []))
            concepts.extend(c for c in flow.concepts if c not in concepts)
            if flow.technology and flow.technology not in technologies:
                technologies.append(flow.technology)
        for (source, destination), (concepts, technologies) in lines.items():
            names = [self.model.concepts[c].name for c in concepts]
            edge = Edge(source, destination, ", ".join(names), ", ".join(technologies))
            self.edges.append((edge, concepts))
        if not self.edges:
            if self.spec.optional and not self._views(site):
                # Nothing to show: leave the tab out, as an optional
                # section with nothing to read is.
                self.model = None
                return
            site.warnings.append(
                f'{self.spec.where}: no relationship has a "{DATA_PROPERTY}" '
                "property, so the data flow is empty"
            )

    def _index(self) -> Page:
        return Page(
            path=f"{self.folder}/index.html", title=self.spec.title, group=self.group
        )

    def _views(self, site: Site) -> list[tuple[View, Page]]:
        return [
            (
                view,
                Page(
                    path=f"{self.folder}/{slugify(view.key)}.html",
                    title=shown_title(site.workspace, view) or view.key,
                    group=self.group,
                    subtitle="dynamic",
                ),
            )
            for view in site.workspace.views
            if is_data_flow_view(view)
        ]

    def plan(self, site: Site) -> list[Page]:
        if self.model is None:
            return []
        return [self._index()] + [page for _, page in self._views(site)]

    def data(self, site: Site) -> dict[str, list[Any]]:
        """Every flow the model declares, between the elements it names,
        with the data concepts it carries by name, so the drawer can say
        what an element sends and receives."""
        if self.model is None:
            return {}
        concepts = self.model.concepts
        return {
            "dataFlows": [
                {
                    key: value
                    for key, value in {
                        "section": self.spec.title,
                        "source": flow.source_id,
                        "target": flow.destination_id,
                        "data": [concepts[c].name for c in flow.concepts],
                        "description": flow.description,
                        "technology": flow.technology,
                    }.items()
                    if value not in ("", [])
                }
                for flow in self.model.flows
            ]
        }

    def write(self, site: Site, emit: Emit) -> None:
        if self.model is None:
            return
        page = self._index()
        level = "system" if self.spec.level == "system" else "container"
        body = [
            f"<h1>{html.escape(self.spec.title)}</h1>",
            (
                f'<p class="subtitle">Every relationship that carries data, at {level} '
                "level, labelled with the data it carries.</p>"
            ),
        ]
        if self.edges:
            workspace, view = derived_view(
                site.workspace,
                site.index,
                f"data-flow:{slugify(self.spec.title)}",
                self.spec.title,
                [edge for edge, _ in self.edges],
            )
            body.append(diagram(site, workspace, view, page.path, layout=False))
            rows = "".join(
                f"<tr><td>{site.element_ref(edge.source_id, page.path)}</td>"
                f"<td>{site.element_ref(edge.destination_id, page.path)}</td>"
                f"<td>{html.escape(edge.label)}</td>"
                f"<td>{html.escape(edge.technology)}</td></tr>"
                for edge, _ in self.edges
            )
            body.append(
                '<h2>Flows</h2><table class="related"><thead><tr><th>From</th>'
                "<th>To</th><th>Data</th><th>Technology</th></tr></thead>"
                f"<tbody>{rows}</tbody></table>"
            )
        else:
            body.append(
                f"<p>No relationship carries data yet. Give one a "
                f"<code>{DATA_PROPERTY}</code> property naming what it carries.</p>"
            )
        emit(page, "".join(body))
        for view, view_page in self._views(site):
            parts = [f"<h1>{html.escape(view_page.title)}</h1>"]
            if view.description:
                parts.append(f'<p class="subtitle">{html.escape(view.description)}</p>')
            parts.append(
                diagram(site, site.workspace, view, view_page.path, layout=True)
            )
            emit(view_page, "".join(parts))
