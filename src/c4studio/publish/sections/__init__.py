"""Section kinds: what a site is built from.

A section adds pages to the navigation and writes their bodies; the
layout puts each body in the site's frame. A template lists its sections
(``template.SectionSpec``), and ``sections_for`` makes them.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from c4studio.publish.site import Page, Site
    from c4studio.publish.template import SectionSpec, Template


class Emit(Protocol):
    """Write ``body`` as ``page``, in the site's frame.

    ``title`` is the document's ``<title>`` when it should differ from the
    page's navigation label.
    """

    def __call__(self, page: Page, body: str, *, title: str | None = None) -> None:
        """Write one page."""


class Section(ABC):
    """One part of a site."""

    def prepare(self, site: Site) -> None:  # noqa: B027 - most need nothing
        """Read what the section needs from the project folder, before
        anything is written, and add what it knows to ``site`` (such as
        which records name an element).

        Raises:
            TemplateError: What it reads cannot be used as written.
        """

    @abstractmethod
    def plan(self, site: Site) -> list[Page]:
        """The pages this section adds to the navigation, in order.

        A section may write pages that are not in the navigation, such as
        the catalogue's element pages.
        """

    @abstractmethod
    def write(self, site: Site, emit: Emit) -> None:
        """Write every page this section owns."""

    def data(self, site: Site) -> dict[str, list[Any]]:
        """What this section adds to an interactive site's ``model.js``
        (PP-313), by key; lists under one key from several sections are
        joined. JSON-ready, paths relative to the site's top folder."""
        return {}


def section_for(spec: SectionSpec) -> Section:
    """The section a template's entry describes."""
    from c4studio.publish.sections.catalogue import CatalogueSection
    from c4studio.publish.sections.decisions import DecisionsSection
    from c4studio.publish.sections.docs import DocsSection
    from c4studio.publish.sections.overview import OverviewSection
    from c4studio.publish.sections.records import RecordsSection
    from c4studio.publish.sections.views import ViewsSection

    if spec.kind == "views":
        return ViewsSection(spec.title, spec)
    if spec.kind == "records":
        return RecordsSection(spec)
    if spec.kind == "capability-map":
        from c4studio.publish.sections.capability_map import CapabilityMapSection

        return CapabilityMapSection(spec)
    if spec.kind == "data-flow":
        from c4studio.publish.sections.data_flow import DataFlowSection

        return DataFlowSection(spec)
    if spec.kind == "data-lineage":
        from c4studio.publish.sections.data_lineage import DataLineageSection

        return DataLineageSection(spec)
    kinds: dict[str, Callable[[str], Section]] = {
        "overview": OverviewSection,
        "catalogue": CatalogueSection,
        "docs": DocsSection,
        "decisions": DecisionsSection,
    }
    return kinds[spec.kind](spec.title)


def sections_for(template: Template) -> list[tuple[str, Section]]:
    """Each of ``template``'s sections, with its title."""
    return [(spec.title, section_for(spec)) for spec in template.sections]
