"""Section kinds: what a site is built from.

A section adds pages to the navigation and writes their bodies; the
layout puts each body in the site's frame. A template lists its sections
(``template.SectionSpec``), and ``sections_for`` makes them.
"""

from __future__ import annotations

import html
import re
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Protocol

if TYPE_CHECKING:
    from c4studio.publish.site import Page, Site
    from c4studio.publish.template import SectionSpec, Template


@dataclass(frozen=True)
class Tally:
    """One part of a section's total, such as the records with one status.

    Attributes:
        label: What it counts, as shown.
        count: How many.
        tone: ``good``, ``warn``, ``bad`` or ``""``, which colours its
            part of the bar.
    """

    label: str
    count: int
    tone: str = ""


@dataclass(frozen=True)
class Meter:
    """One row of a section's breakdown, such as a level-1 capability.

    Attributes:
        label: Its name.
        page: Its page, relative to the site's top folder.
        value: How many of ``total`` count.
        total: Out of how many.
        note: Small print beside it.
    """

    label: str
    page: str
    value: int
    total: int
    note: str = ""


@dataclass(frozen=True)
class Summary:
    """What a section holds, for a ``dashboard`` (PP-316).

    Attributes:
        title: The section's title.
        kind: Its kind.
        page: Its first page, relative to the site's top folder.
        total: How many things it holds.
        noun: What they are, singular and plural.
        headline: One line on their state, such as "6 of 8 realised".
        tallies: The total split by state, as a bar.
        meters: A breakdown, a row each.
    """

    title: str
    kind: str
    page: str
    total: int
    noun: tuple[str, str]
    headline: str = ""
    tallies: tuple[Tally, ...] = ()
    meters: tuple[Meter, ...] = ()

    def counted(self, n: int | None = None) -> str:
        """``n`` (else the total) with the right noun: ``1 decision``."""
        n = self.total if n is None else n
        return f"{n} {self.noun[0] if n == 1 else self.noun[1]}"


#: Status words and the tone a dashboard gives them. A status names its
#: tone when one of these words is in it, first match winning, so
#: "Partially met" reads as ``warn`` before ``met`` can make it ``good``.
STATUS_TONES: tuple[tuple[str, str], ...] = (
    ("partial", "warn"),
    ("reject", "bad"),
    ("deprecat", "bad"),
    ("supersed", "bad"),
    ("block", "bad"),
    ("fail", "bad"),
    ("not met", "bad"),
    ("unmet", "bad"),
    ("accept", "good"),
    ("approv", "good"),
    ("done", "good"),
    ("complete", "good"),
    ("implement", "good"),
    ("met", "good"),
    ("verified", "good"),
    ("propos", "warn"),
    ("draft", "warn"),
    ("open", "warn"),
    ("progress", "warn"),
    ("review", "warn"),
)


def status_tone(status: str) -> str:
    """The tone a dashboard gives ``status``, or ``""`` when no word in it
    is known."""
    folded = status.casefold()
    for word, tone in STATUS_TONES:
        if word in folded:
            return tone
    return ""


def status_pill(status: str) -> str:
    """``status`` as the pill a page shows, coloured as the dashboard
    colours it (PP-332): ``tone-good``, ``tone-warn``, ``tone-bad``, or no
    tone when no word in it is known."""
    text = status_text(status)
    tone = status_tone(status_word(status))
    classes = f"status tone-{tone}" if tone else "status"
    return f'<span class="{classes}">{html.escape(text)}</span>'


def nouns(title: str, fallback: tuple[str, str]) -> tuple[str, str]:
    """What a section titled ``title`` holds, singular and plural, when
    the title is one plural word ("Requirements", "Risks", "Policies"),
    else ``fallback``."""
    word = title.strip()
    if not word.isalpha() or len(word) < 4:
        return fallback
    plural = word.lower()
    if plural.endswith("ies"):
        return plural[:-3] + "y", plural
    if plural.endswith("s") and not plural.endswith("ss"):
        return plural[:-1], plural
    return fallback


def status_headline(counted: tuple[Tally, ...]) -> str:
    """How many of ``counted`` are in a good state, by name: "2 of 4
    accepted", "3 of 5 accepted or implemented"; empty when none is."""
    good = [t for t in counted if t.tone == "good"]
    if not good:
        return ""
    total = sum(t.count for t in counted)
    names = [t.label.lower() for t in good]
    said = names[0] if len(names) == 1 else f"{', '.join(names[:-1])} or {names[-1]}"
    return f"{sum(t.count for t in good)} of {total} {said}"


_LINK = re.compile(r"\[([^\]]*)\]\([^)]*\)")


def status_text(status: str) -> str:
    """``status`` as text: its first line, a Markdown link written as its
    words. ADR tools write "Superseded by [3. Use events](0003-….md)"."""
    first = status.strip().splitlines()[0] if status.strip() else ""
    return _LINK.sub(r"\1", first).strip()


def status_word(status: str) -> str:
    """What a status *is*, for counting: its text up to " by ", so every
    "Superseded by …" counts as one "Superseded"."""
    text = status_text(status)
    return re.split(r"\s+by\s+", text, maxsplit=1, flags=re.IGNORECASE)[0].strip()


def tallies(statuses: list[str], blank: str = "No status") -> tuple[Tally, ...]:
    """``statuses`` counted by ``status_word``, in the order each first
    appears, a missing one counted as ``blank``."""
    counts: dict[str, int] = {}
    for status in statuses:
        label = status_word(status) or blank
        counts[label] = counts.get(label, 0) + 1
    return tuple(
        Tally(label, count, "" if label == blank else status_tone(label))
        for label, count in counts.items()
    )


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

    def summary(self, site: Site) -> Summary | None:
        """What this section holds, for a ``dashboard`` (PP-316), or
        ``None`` when it has nothing to report. Called after every
        section has planned."""
        return None


def section_for(spec: SectionSpec) -> Section:
    """The section a template's entry describes."""
    from c4studio.publish.sections.catalogue import CatalogueSection
    from c4studio.publish.sections.dashboard import DashboardSection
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
        "dashboard": DashboardSection,
        "catalogue": CatalogueSection,
        "docs": DocsSection,
        "decisions": DecisionsSection,
    }
    return kinds[spec.kind](spec.title)


def sections_for(template: Template) -> list[tuple[str, Section]]:
    """Each of ``template``'s sections, with its title."""
    return [(spec.title, section_for(spec)) for spec in template.sections]
