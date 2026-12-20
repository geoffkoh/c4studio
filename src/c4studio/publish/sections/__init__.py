"""Section kinds: what a site is built from.

A section adds pages to the navigation and writes their bodies; the
layout puts each body in the site's frame. The bundled ``default`` site
is the sections in ``default_sections``, in that order.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from c4studio.publish.site import Page, Site


class Emit(Protocol):
    """Write ``body`` as ``page``, in the site's frame.

    ``title`` is the document's ``<title>`` when it should differ from the
    page's navigation label.
    """

    def __call__(self, page: Page, body: str, *, title: str | None = None) -> None:
        """Write one page."""


class Section(ABC):
    """One part of a site."""

    @abstractmethod
    def plan(self, site: Site) -> list[Page]:
        """The pages this section adds to the navigation, in order.

        A section may write pages that are not in the navigation, such as
        the catalogue's element pages.
        """

    @abstractmethod
    def write(self, site: Site, emit: Emit) -> None:
        """Write every page this section owns."""


def default_sections() -> list[Section]:
    """The site ``c4 publish`` has always written."""
    from c4studio.publish.sections.catalogue import CatalogueSection
    from c4studio.publish.sections.decisions import DecisionsSection
    from c4studio.publish.sections.docs import DocsSection
    from c4studio.publish.sections.overview import OverviewSection
    from c4studio.publish.sections.views import ViewsSection

    return [
        OverviewSection(),
        CatalogueSection(),
        ViewsSection(),
        DocsSection(),
        DecisionsSection(),
    ]
