"""Documentation and decision records for a CALM architecture.

Structurizr DSL attaches prose with ``!docs`` and ``!adrs``. CALM has no
directive for either, so an architecture names its folders in metadata,
under :data:`DOCS_KEY` and :data:`ADRS_KEY`, and they are read by the same
readers. CALM's own ``adrs`` list is read as well: a Markdown file beside
the architecture is a decision like any other, and a web address becomes a
short record that links to it. Nothing is downloaded.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import quote, unquote, urlsplit

from c4studio.languages.shared.docs import (
    is_decision_file,
    load_sections,
    markdown_files,
    read_decisions,
)
from c4studio.models import Decision, Section

#: The metadata key naming documentation folders: a path, or a list of
#: paths, relative to the architecture.
DOCS_KEY = "c4studio.calm.docs"

#: The metadata key naming folders of decision records, in the same form.
ADRS_KEY = "c4studio.calm.adrs"

#: The metadata key saying how the records are written.
ADRS_FORMAT_KEY = "c4studio.calm.adrsFormat"

#: What :data:`ADRS_FORMAT_KEY` may say; the first is the default.
ADRS_FORMATS = ("adrtools", "madr", "log4brains")

_WEB = ("http://", "https://")
_MARKDOWN = (".md", ".markdown")
_NUMBERED = re.compile(r"^(?P<number>\d+)(?:[-_. ]+(?P<rest>.*))?$")

#: Reports a problem: where it is in the document, and what it is.
Report = Callable[[list[str | int], str], None]


@dataclass
class Records:
    """What an architecture's documentation settings lead to.

    Attributes:
        sections: Documentation, in order.
        decisions: Decision records, each with an id of its own.
        files: The files read, and any named one that is missing, so that
            creating it is noticed.
    """

    sections: list[Section] = field(default_factory=list)
    decisions: list[Decision] = field(default_factory=list)
    files: list[Path] = field(default_factory=list)


def read_records(
    metadata: dict[str, Any], adrs: list[str], base: Path, report: Report
) -> Records:
    """Read the documentation and decisions an architecture names.

    Every problem is reported and skipped: prose that cannot be read is no
    reason not to draw the architecture.

    Args:
        metadata: The architecture's top-level metadata, as one object.
        adrs: CALM's ``adrs`` list.
        base: The folder that relative paths start from.
        report: Called with each problem.
    """
    records = Records()
    for folder in _folders(metadata, DOCS_KEY, base, report):
        records.files.extend(markdown_files(folder))
        records.sections.extend(load_sections(folder))
    # Each folder counts from 1; together they are one sequence.
    for order, section in enumerate(records.sections, start=1):
        section.order = order

    style = metadata.get(ADRS_FORMAT_KEY, ADRS_FORMATS[0])
    if style not in ADRS_FORMATS:
        report(
            [ADRS_FORMAT_KEY],
            f"must be one of {', '.join(ADRS_FORMATS)}; read as {ADRS_FORMATS[0]}",
        )
        style = ADRS_FORMATS[0]

    paths: list[Path] = []
    for folder in _folders(metadata, ADRS_KEY, base, report):
        paths.extend(p for p in markdown_files(folder) if p not in paths)
    links: list[tuple[int, str]] = []
    for index, reference in enumerate(adrs):
        path = _local_markdown(reference, base)
        if path is None:
            links.append((index, reference))
        elif not path.is_file():
            records.files.append(path)
            report(["adrs", index], f"decision record not found: {reference!r}")
        elif not is_decision_file(path.name, style):
            report(
                ["adrs", index],
                f"{reference!r} is not named as {style} names its records, so it "
                f"was not read; see {ADRS_FORMAT_KEY}",
            )
        elif path not in paths:
            paths.append(path)
    records.files.extend(paths)
    # One call for all of them, so records in different places can link to
    # each other by file name.
    records.decisions.extend(read_decisions(paths, style))

    # Naming the published copy of a record that was read from disk is
    # common; it is one decision, not two.
    local = {path.name for path in paths}
    for index, reference in links:
        if _is_web(reference) and _file_name(reference) in local:
            continue
        records.decisions.append(_linked(reference, index + 1))
    _make_ids_unique(records.decisions)
    return records


def _is_web(reference: str) -> bool:
    return reference.lower().startswith(_WEB)


def _folders(
    metadata: dict[str, Any], key: str, base: Path, report: Report
) -> list[Path]:
    """The folders ``key`` names that hold Markdown."""
    value = metadata.get(key)
    if value is None:
        return []
    names = [value] if isinstance(value, str) else value
    if not isinstance(names, list) or not all(isinstance(n, str) and n for n in names):
        report([key], "must be the path of a folder, or a list of them")
        return []
    folders: list[Path] = []
    for name in names:
        if _is_web(name):
            report(
                [key],
                f"{name!r} is not fetched: c4studio downloads nothing a CALM file "
                "names by URL. Name a folder beside the architecture",
            )
            continue
        folder = (base / name).resolve()
        if not folder.is_dir():
            report([key], f"folder not found: {name!r} ({folder})")
        elif not markdown_files(folder):
            report([key], f"no Markdown files in {name!r} ({folder})")
        elif folder not in folders:
            folders.append(folder)
    return folders


def _local_markdown(reference: str, base: Path) -> Path | None:
    """The file an ``adrs`` entry names, if it names a Markdown file.

    Only Markdown is ever read; anything else is shown as a reference.
    """
    if "://" in reference or not reference.lower().endswith(_MARKDOWN):
        return None
    return (base / reference).resolve()


def _file_name(url: str) -> str:
    return unquote(urlsplit(url).path).rstrip("/").rpartition("/")[2]


def _linked(reference: str, position: int) -> Decision:
    """A decision that is kept elsewhere: its name and where to find it."""
    if not _is_web(reference):
        # A reference to something internal, in the author's own words.
        shown = " ".join(reference.split()).replace("`", "'")
        return Decision(
            id=str(position),
            title=shown or f"Decision {position}",
            content=f"This decision is kept outside the architecture: `{shown}`",
        )
    number, title = _name_from_url(reference)
    # Encoded so that no character can end the link early or be read as
    # Markdown or HTML: the Studio and the site both render this text.
    url = quote(reference, safe="%/:?#@!$&'+,;=~-._")
    url = re.sub(r"(?<!\w)_|_(?!\w)", "%5F", url)
    return Decision(
        id=number or str(position),
        title=title,
        content=(
            "This decision is kept outside the architecture.\n\n"
            f"[Open the decision record]({url})"
        ),
    )


def _name_from_url(url: str) -> tuple[str, str]:
    """A record's number, if its address has one, and a readable title."""
    parts = urlsplit(url)
    address = f"{parts.netloc}{unquote(parts.path)}".rstrip("/")
    name = _file_name(url)
    is_markdown = name.lower().endswith(_MARKDOWN)
    if parts.query and not is_markdown:
        # `viewpage.action?pageId=12`: the path says nothing by itself.
        return "", f"{address}?{unquote(parts.query)}"
    stem = name.rpartition(".")[0] if is_markdown else name
    match = _NUMBERED.match(stem)
    number = str(int(match.group("number"))) if match else ""
    rest = (match.group("rest") or "") if match else stem
    words = " ".join(re.split(r"[-_+\s]+", rest)).strip()
    if not words:
        return number, address
    return number, words[0].upper() + words[1:]


def _make_ids_unique(decisions: list[Decision]) -> None:
    """Give a repeated id a suffix: an id names a page and a link target."""
    taken = {decision.id for decision in decisions}
    seen: set[str] = set()
    for decision in decisions:
        if decision.id in seen:
            original, count = decision.id, 2
            while f"{original}-{count}" in taken:
                count += 1
            decision.id = f"{original}-{count}"
            taken.add(decision.id)
        seen.add(decision.id)
