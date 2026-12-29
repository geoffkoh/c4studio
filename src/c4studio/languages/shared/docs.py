"""Load workspace documentation and ADRs referenced by ``!docs``/``!adrs``.

Structurizr attaches long-form documentation to a workspace via directory
directives in the DSL::

    workspace {
        !docs docs
        !adrs adrs
        ...
    }

``!docs`` reads every markdown file in the directory (sorted by filename)
as a documentation section; ``!adrs`` reads them as architecture decision
records in the common adr-tools format (``# N. Title``, a ``Date:`` line,
and a ``## Status`` section). As Structurizr's adr-tools importer does, a
decision's mention of another decision's file ("Superseded by [3. Use
events](0003-use-events.md)") becomes a link to that decision, ``#3``.

``!decisions`` is the same directive under its newer name (PP-330), and
either takes the importer Structurizr's ``structurizr-import`` offers:
``adrtools`` (the default), ``madr`` (``NNNN-title.md`` with YAML front
matter) or ``log4brains`` (``YYYYMMDD-title.md`` with ``- Status:`` and
``- Date:`` lines). Each reads files as its Java counterpart does, with
one difference: a MADR record without a ``date:`` has no date, where
upstream uses the file's modification time, which is not reproducible.
An ``exclude`` block names files to leave out, by name or by a regular
expression matching the whole name.
"""

from __future__ import annotations

import re
from pathlib import Path
from urllib.parse import quote

from c4studio.models import Decision, Section
from c4studio.models.documentation import DecisionLink

_MARKDOWN_SUFFIXES = frozenset({".md", ".markdown"})

_HEADING_RE = re.compile(r"^#\s+(?P<title>.+?)\s*$", re.MULTILINE)
_ADR_HEADING_RE = re.compile(r"^#\s+(?:(?P<num>\d+)[.:]\s*)?(?P<title>.+?)\s*$")
_DATE_RE = re.compile(r"^date:\s*(?P<date>.+?)\s*$", re.IGNORECASE | re.MULTILINE)
_STATUS_RE = re.compile(
    r"^##\s+status\s*\n+(?P<status>\S[^\n]*)", re.IGNORECASE | re.MULTILINE
)


#: The decision importers ``!adrs`` / ``!decisions`` accept, by the short
#: name and by the Java class Structurizr maps it to.
DECISION_IMPORTERS = {
    "adrtools": "adrtools",
    "madr": "madr",
    "log4brains": "log4brains",
    "com.structurizr.importer.documentation.AdrToolsDecisionImporter": "adrtools",
    "com.structurizr.importer.documentation.MadrDecisionImporter": "madr",
    "com.structurizr.importer.documentation.Log4brainsDecisionImporter": "log4brains",
}

#: The documentation importer ``!docs`` reads with, by its Java class.
DOCUMENTATION_IMPORTERS = frozenset(
    {"com.structurizr.importer.documentation.DefaultDocumentationImporter"}
)

_MADR_NAME_RE = re.compile(r"^\d{4}-.+?\.md$")
_LOG4BRAINS_NAME_RE = re.compile(r"^\d{8}-.+?\.md$")
_FRONT_MATTER_RE = re.compile(r"\A---\n(?:.*\n)*?---\n")
_LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]*)\)")
_LOG4BRAINS_STATUS_LINK_RE = re.compile(r"- Status: (.*) \[.*\]\((.*)\)")
_LOG4BRAINS_LINK_RE = re.compile(r"- (.*) \[.*\]\((.*)\)")


def excluded(name: str, excludes: tuple[str, ...]) -> bool:
    """Whether file ``name`` is left out: equal to, or wholly matching, one.

    As upstream's importers do (``name.equals(x) || name.matches(x)``); a
    pattern that is not a valid regular expression still matches by name.
    """
    for pattern in excludes:
        if name == pattern:
            return True
        try:
            if re.fullmatch(pattern, name):
                return True
        except re.error:
            continue
    return False


def markdown_files(directory: Path, excludes: tuple[str, ...] = ()) -> list[Path]:
    """Markdown files directly inside ``directory``, sorted by filename."""
    if not directory.is_dir():
        return []
    return sorted(
        entry
        for entry in directory.iterdir()
        if entry.is_file()
        and entry.suffix.lower() in _MARKDOWN_SUFFIXES
        and not excluded(entry.name, excludes)
    )


def _first_heading(content: str, fallback: str) -> str:
    match = _HEADING_RE.search(content)
    return match.group("title") if match else fallback


def load_sections(directory: Path, excludes: tuple[str, ...] = ()) -> list[Section]:
    """Read a ``!docs`` directory into ordered documentation sections.

    Section titles come from each file's first ``#`` heading, falling back
    to the filename; order follows the sorted filenames (Structurizr's
    convention of numbering files like ``01-context.md`` therefore works).
    """
    sections: list[Section] = []
    for order, path in enumerate(markdown_files(directory, excludes), start=1):
        try:
            content = path.read_text(encoding="utf-8")
        except OSError:
            continue
        sections.append(
            Section(
                content=content,
                title=_first_heading(content, path.stem),
                filename=path.name,
                order=order,
                folder=str(path.parent),
            )
        )
    return sections


def load_decisions(
    directory: Path, importer: str = "adrtools", excludes: tuple[str, ...] = ()
) -> list[Decision]:
    """Read an ``!adrs`` / ``!decisions`` directory with ``importer``.

    ``importer`` is a short name from :data:`DECISION_IMPORTERS`; anything
    else reads nothing (the parser reports it before calling).
    """
    return read_decisions(markdown_files(directory, excludes), importer)


def read_decisions(paths: list[Path], importer: str = "adrtools") -> list[Decision]:
    """Read these decision records, in this order, with ``importer``.

    What :func:`load_decisions` does for a directory, for a caller that
    names its files. A file whose name is not one the importer reads (see
    :func:`is_decision_file`) is left out.
    """
    named = [path for path in paths if is_decision_file(path.name, importer)]
    if importer == "madr":
        return _load_madr(named)
    if importer == "log4brains":
        return _load_log4brains(named)
    if importer != "adrtools":
        return []
    return _load_adrtools(named)


def is_decision_file(name: str, importer: str = "adrtools") -> bool:
    """Whether ``importer`` reads a file with this name as a decision."""
    if importer == "madr":
        return _MADR_NAME_RE.match(name) is not None
    if importer == "log4brains":
        return _LOG4BRAINS_NAME_RE.match(name) is not None
    return Path(name).suffix.lower() in _MARKDOWN_SUFFIXES


def _read(path: Path) -> str | None:
    try:
        return path.read_text(encoding="utf-8").replace("\r", "")
    except OSError:
        return None


def _link_files(
    decisions: list[tuple[Decision, str]],
    links: dict[str, list[tuple[str, str]]],
) -> list[Decision]:
    """Turn each decision's file references into ``#<id>`` and its links.

    ``decisions`` pairs each decision with its file name; ``links`` maps a
    decision's id to ``(target file, description)`` pairs found in it.
    """
    by_file = {name: decision for decision, name in decisions}
    urls = {name: "#" + quote(d.id, safe="") for name, d in by_file.items()}
    for decision, _name in decisions:
        for target, description in links.get(decision.id, []):
            other = by_file.get(target)
            if other is not None:
                decision.links.append(
                    DecisionLink(id=other.id, description=description)
                )
        for name, url in urls.items():
            decision.content = decision.content.replace(name, url)
    return [decision for decision, _ in decisions]


def _front_matter_value(front: str, key: str) -> str:
    for line in front.splitlines()[1:]:
        if line.startswith(f"{key}: "):
            return line[len(key) + 2 :].strip()
    return ""


def _load_madr(paths: list[Path]) -> list[Decision]:
    """MADR, as upstream's ``MadrDecisionImporter`` reads it."""
    found: list[tuple[Decision, str]] = []
    links: dict[str, list[tuple[str, str]]] = {}
    for path in paths:
        content = _read(path)
        if content is None:
            continue
        match = _FRONT_MATTER_RE.match(content)
        front = match.group(0) if match else ""
        body = content[len(front) :]
        title = next(
            (line[2:] for line in body.split("\n") if line.startswith("# ")), "Title"
        )
        decision = Decision(
            id=str(int(path.name[:4])),
            title=title,
            date=_front_matter_value(front, "date"),
            status=_front_matter_value(front, "status") or "accepted",
            content=body,
            filename=path.name,
            folder=str(path.parent),
        )
        links[decision.id] = [
            (target, "Links to")
            for line in body.split("\n")
            for target in _LINK_RE.findall(line)
        ]
        found.append((decision, path.name))
    return _link_files(found, links)


def _load_log4brains(paths: list[Path]) -> list[Decision]:
    """log4brains, as upstream's ``Log4brainsDecisionImporter`` reads it."""
    found: list[tuple[Decision, str]] = []
    links: dict[str, list[tuple[str, str]]] = {}
    for number, path in enumerate(paths, start=1):
        content = _read(path)
        if content is None:
            continue
        lines = content.split("\n")
        stamp = path.name[:8]
        date = ""
        status = ""
        own: list[tuple[str, str]] = []
        in_links = False
        for line in lines:
            if line.startswith("- Date: ") and not date:
                date = line[len("- Date: ") :].strip()
            if line.startswith("- Status: "):
                if not status:
                    status = line[len("- Status: ") :].strip()
                    if status.startswith("superseded"):
                        status = "superseded"
                match = _LOG4BRAINS_STATUS_LINK_RE.search(line)
                if match:
                    own.append((match.group(2), match.group(1)))
            if line.startswith("## Links"):
                in_links = True
            if in_links:
                match = _LOG4BRAINS_LINK_RE.search(line)
                if match:
                    own.append((match.group(2), match.group(1)))
        first = lines[0] if lines else ""
        decision = Decision(
            id=str(number),
            title=first[2:] if first.startswith("# ") else path.stem,
            # The file name's date when the record states none.
            date=date or f"{stamp[:4]}-{stamp[4:6]}-{stamp[6:]}",
            status=status,
            content=content,
            filename=path.name,
            folder=str(path.parent),
        )
        links[decision.id] = own
        found.append((decision, path.name))
    return _link_files(found, links)


def _load_adrtools(paths: list[Path]) -> list[Decision]:
    """adr-tools, c4studio's reading of it since PP-185.

    Follows the adr-tools conventions: the first heading provides the id
    (leading number, else the file position) and title; a ``Date:`` line
    and the first line under ``## Status`` fill the metadata when present.
    The status is kept as written; in the content, every decision's file
    name is replaced by ``#`` and its id, as Structurizr does, so a link
    between two decisions does not point at a Markdown file that a reader
    of the workspace does not have.
    """
    decisions: list[Decision] = []
    names: dict[str, str] = {}
    for position, path in enumerate(paths, start=1):
        try:
            content = path.read_text(encoding="utf-8")
        except OSError:
            continue
        title = path.stem
        decision_id = str(position)
        for line in content.splitlines():
            match = _ADR_HEADING_RE.match(line)
            if match:
                title = match.group("title")
                if match.group("num"):
                    decision_id = match.group("num")
                break
        date_match = _DATE_RE.search(content)
        status_match = _STATUS_RE.search(content)
        names[path.name] = "#" + quote(decision_id, safe="")
        decisions.append(
            Decision(
                id=decision_id,
                title=title,
                date=date_match.group("date") if date_match else "",
                status=status_match.group("status").strip() if status_match else "",
                content=content,
                filename=path.name,
                folder=str(path.parent),
            )
        )
    for decision in decisions:
        for name, url in names.items():
            decision.content = decision.content.replace(name, url)
    return decisions
