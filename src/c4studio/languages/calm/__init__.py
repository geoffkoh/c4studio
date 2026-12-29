"""FINOS CALM architectures as a c4studio source format.

``document`` holds the typed document, ``locator`` maps JSON pointers to
lines, ``reader`` reads and structurally checks a document, ``mapping``
and ``project`` turn it into a workspace, ``views`` gives that workspace
its views, and ``records`` its documentation and decisions. Nothing here depends on the web app.
"""

from __future__ import annotations

import json
from contextlib import suppress
from pathlib import Path
from typing import Any

from c4studio.diagnostics import Diagnostic, Severity
from c4studio.languages.calm.document import CalmDocument
from c4studio.languages.calm.locator import Locator, dotted
from c4studio.languages.calm.mapping import (
    MAPPING_KEY,
    C4Mapping,
    MappingError,
    default_mapping,
    load_mapping,
)
from c4studio.languages.calm.project import OWN_VIEWS_KEY, Projection, project
from c4studio.languages.calm.reader import CalmReadResult, read_calm, read_calm_file
from c4studio.languages.calm.records import DOCS_KEY, Records, read_records
from c4studio.languages.calm.views import (
    VIEW_FAMILIES,
    VIEWS_KEY,
    add_own_views,
    add_views,
)
from c4studio.models import Styles, Workspace
from c4studio.themes import ThemeLoadError, load_theme_file

#: The metadata key naming Structurizr theme files (PP-303): a path, or a
#: list of paths, relative to the architecture.
THEME_KEY = "c4studio.calm.theme"

#: The metadata key that keeps an architecture read-only in the Studio
#: (PP-322), for a file another tool generates: ``true`` locks it.
READ_ONLY_KEY = "c4studio.calm.readOnly"

#: What the Studio says when it will not write such a file.
LOCKED_REASON = (
    "This CALM architecture is read-only in the Studio: its metadata says "
    f"{READ_ONLY_KEY!r}: true, for a file another tool generates. Edit the "
    "JSON elsewhere, or remove the key to edit it here"
)

__all__ = [
    "LOCKED_REASON",
    "READ_ONLY_KEY",
    "THEME_KEY",
    "CalmDocument",
    "CalmLoadError",
    "CalmReadResult",
    "calm_locked",
    "calm_watched_files",
    "load_calm",
    "project_calm",
    "read_calm",
    "read_calm_file",
    "theme_references",
]


def _below(place: tuple[str | int, ...]) -> str:
    """A place inside a metadata value, to follow the value's own key."""
    return dotted(("x", *place)).removeprefix("x")


class CalmLoadError(ValueError):
    """A CALM document has errors, so it cannot be drawn as written.

    Attributes:
        diagnostics: Every problem found, errors and warnings.
    """

    def __init__(self, diagnostics: list[Diagnostic]) -> None:
        self.diagnostics = diagnostics
        errors = [d for d in diagnostics if d.severity is Severity.ERROR]
        shown = "; ".join(str(d) for d in errors[:5])
        more = f" (and {len(errors) - 5} more)" if len(errors) > 5 else ""
        super().__init__(f"{len(errors)} error(s) in the CALM document: {shown}{more}")


def project_calm(text: str, *, path: Path | None = None, name: str = "") -> Projection:
    """Read, check and project a CALM document, with its views.

    Raises:
        CalmLoadError: The document has errors.
    """
    result = read_calm(text, path=path)
    if result.document is None or not result.ok:
        raise CalmLoadError(result.diagnostics)
    settings = _Settings(result.document, result.locator, path)
    settings.read_only()
    mapping = settings.mapping()
    if mapping is None:
        raise CalmLoadError(result.diagnostics + settings.diagnostics)
    projection = project(
        result.document,
        name=name or (path.stem.split(".")[0] if path else "Architecture"),
        path=path,
        locator=result.locator,
        mapping=mapping,
    )
    add_views(
        projection,
        result.document,
        path=path,
        locator=result.locator,
        families=settings.view_families(),
    )
    settings.add_own_views(projection)
    themed = projection.workspace.views.configuration.theme_file_styles
    styles, _ = settings.themes()
    themed.element_styles.extend(styles.element_styles)
    themed.relationship_styles.extend(styles.relationship_styles)
    records = settings.records(result.document.adrs)
    documentation = projection.workspace.documentation
    documentation.sections.extend(records.sections)
    documentation.decisions.extend(records.decisions)
    projection.workspace.diagnostics.extend(settings.diagnostics)
    workspace = projection.workspace
    if any(d.severity is Severity.ERROR for d in workspace.diagnostics):
        raise CalmLoadError(result.diagnostics + workspace.diagnostics)
    # The reader's warnings first: they are about the document as written.
    workspace.diagnostics[:0] = result.diagnostics
    workspace.parse_warnings[:0] = [str(d) for d in result.diagnostics]
    return projection


def load_calm(path: Path, text: str | None = None) -> Workspace:
    """The workspace a CALM file describes.

    Raises:
        CalmLoadError: The document has errors.
        OSError: The file cannot be read.
    """
    if text is None:
        text = path.read_text(encoding="utf-8")
    return project_calm(text, path=path).workspace


def calm_watched_files(path: Path) -> list[Path]:
    """The files a CALM architecture is read from: itself, its mapping, its
    themes, and its documentation and decision records.

    A mapping that cannot be read is left out here; loading reports it.
    """
    files = [path]
    try:
        result = read_calm(path.read_text(encoding="utf-8"), path=path)
    except OSError:
        return files
    if result.document is None:
        return files
    reference = _top_metadata(result.document.metadata).get(MAPPING_KEY)
    if isinstance(reference, str) and reference:
        with suppress(MappingError):
            files.extend(load_mapping(reference, path.parent)[1])
    settings = _Settings(result.document, None, path)
    files.extend(settings.themes()[1])
    files.extend(settings.records(result.document.adrs).files)
    return files


def calm_locked(text: str) -> bool:
    """Whether a CALM document locks itself with ``c4studio.calm.readOnly``.

    Only the JSON ``true`` locks. Text that is not JSON, or has no such
    key, is not locked: there is nothing to say it was generated.

    Args:
        text: The document's text.

    Returns:
        ``True`` when the Studio must not write it.
    """
    try:
        data = json.loads(text)
    except ValueError:
        return False
    if not isinstance(data, dict):
        return False
    return _top_metadata(data.get("metadata")).get(READ_ONLY_KEY) is True


def theme_references(text: str) -> list[str]:
    """The theme files ``c4studio.calm.theme`` names, as written (PP-324).

    A path or a list of paths, relative to the architecture. Anything else,
    or text that is not JSON, names none; loading reports a bad value.
    """
    try:
        data = json.loads(text)
    except ValueError:
        return []
    if not isinstance(data, dict):
        return []
    value = _top_metadata(data.get("metadata")).get(THEME_KEY)
    if isinstance(value, str):
        return [value]
    if isinstance(value, list) and all(isinstance(v, str) for v in value):
        return list(value)
    return []


def _top_metadata(metadata: Any) -> dict[str, Any]:
    """Top-level metadata, an object or an array of objects, as one object."""
    if isinstance(metadata, dict):
        return metadata
    merged: dict[str, Any] = {}
    if isinstance(metadata, list):
        for item in metadata:
            if isinstance(item, dict):
                merged.update(item)
    return merged


class _Settings:
    """c4studio's keys in an architecture's metadata (PP-292)."""

    def __init__(
        self, document: CalmDocument, locator: Locator | None, path: Path | None
    ) -> None:
        self.metadata = _top_metadata(document.metadata)
        self.raw = document.metadata
        self.locator = locator
        self.path = path
        self.diagnostics: list[Diagnostic] = []

    def _place(self, key: str) -> list[str | int]:
        if isinstance(self.raw, list):
            for index, item in reversed(list(enumerate(self.raw))):
                if isinstance(item, dict) and key in item:
                    return ["metadata", index, key]
        return ["metadata", key]

    def _report(self, key: str, message: str, code: str, severity: Severity) -> None:
        self._report_at(self._place(key), f"metadata.{key}", message, code, severity)

    def _report_at(
        self,
        place: list[str | int],
        where: str,
        message: str,
        code: str,
        severity: Severity,
    ) -> None:
        found = self.locator.nearest(place) if self.locator else None
        line, column = found if found is not None else (None, None)
        self.diagnostics.append(
            Diagnostic(
                message=f"{where}: {message}",
                severity=severity,
                path=self.path,
                line=line,
                column=column,
                code=f"calm:{code}",
            )
        )

    def records(self, adrs: list[str]) -> Records:
        """The documentation and decisions the architecture names.

        ``c4studio.calm.docs``, ``c4studio.calm.adrs`` and CALM's own
        ``adrs`` list. A problem is a warning, as for a theme.
        """

        def report(place: list[str | int], message: str) -> None:
            if place[0] == "adrs":
                where = f"adrs[{place[1]}]"
                self._report_at(place, where, message, "adrs", Severity.WARNING)
            else:
                key = str(place[0])
                code = "docs" if key == DOCS_KEY else "adrs"
                self._report(key, message, code, Severity.WARNING)

        base = self.path.parent if self.path is not None else Path.cwd()
        return read_records(self.metadata, adrs, base, report)

    def read_only(self) -> bool:
        """Whether the architecture locks itself (``c4studio.calm.readOnly``).

        Anything but a JSON boolean is a warning and does not lock, so a
        quoted ``"true"`` is pointed out rather than silently ignored.
        """
        value = self.metadata.get(READ_ONLY_KEY)
        if value is None or isinstance(value, bool):
            return value is True
        self._report(
            READ_ONLY_KEY,
            "must be true or false, not a string or a number",
            "read-only",
            Severity.WARNING,
        )
        return False

    def mapping(self) -> C4Mapping | None:
        """The mapping the architecture names, or FINOS's default.

        ``None`` when the named mapping cannot be used, which is reported.
        """
        reference = self.metadata.get(MAPPING_KEY)
        if reference is None:
            return default_mapping()
        if not isinstance(reference, str) or not reference:
            self._report(
                MAPPING_KEY,
                "must be a path to a C4 mapping file",
                "mapping",
                Severity.ERROR,
            )
            return None
        base = self.path.parent if self.path is not None else Path.cwd()
        try:
            return load_mapping(reference, base)[0]
        except MappingError as exc:
            self._report(MAPPING_KEY, str(exc), "mapping", Severity.ERROR)
            return None

    def view_families(self) -> frozenset[str]:
        """The view families to create; all of them unless the key says."""
        value = self.metadata.get(VIEWS_KEY)
        if value is None:
            return frozenset(VIEW_FAMILIES)
        if isinstance(value, str):
            names = [v.strip() for v in value.split(",") if v.strip()]
        elif isinstance(value, list) and all(isinstance(v, str) for v in value):
            names = list(value)
        else:
            self._report(
                VIEWS_KEY,
                "must be a list of view families, such as "
                '["landscape", "containers", "flows"]',
                "views",
                Severity.WARNING,
            )
            return frozenset(VIEW_FAMILIES)
        unknown = [n for n in names if n not in VIEW_FAMILIES]
        if unknown:
            self._report(
                VIEWS_KEY,
                f"no view family {', '.join(repr(n) for n in unknown)}; "
                f"the families are {', '.join(VIEW_FAMILIES)}",
                "views",
                Severity.WARNING,
            )
        return frozenset(n for n in names if n in VIEW_FAMILIES)

    def add_own_views(self, projection: Projection) -> None:
        """Add the views the architecture defines itself (PP-410)."""
        written = self.metadata.get(OWN_VIEWS_KEY)
        if written is None:
            return

        def report(place: tuple[str | int, ...], message: str) -> None:
            self._report_at(
                [*self._place(OWN_VIEWS_KEY), *place],
                f"metadata.{OWN_VIEWS_KEY}{_below(place)}",
                message,
                "views",
                Severity.WARNING,
            )

        add_own_views(projection, written, report)

    def themes(self) -> tuple[Styles, list[Path]]:
        """The styles of the theme files the architecture names.

        A theme fails soft, as the DSL's ``theme <file>`` does: a file that
        is missing or not a theme is a warning, and the diagram draws
        without it. A URL is never fetched, like everything else a CALM
        file names by URL; a theme is a file beside the architecture.

        Returns:
            The merged styles, in the order named, and the files read.
        """
        value = self.metadata.get(THEME_KEY)
        if value is None:
            return Styles(), []
        if isinstance(value, str):
            references = [value]
        elif isinstance(value, list) and all(isinstance(v, str) for v in value):
            references = list(value)
        else:
            self._report(
                THEME_KEY,
                "must be the path of a theme file, or a list of them",
                "theme",
                Severity.WARNING,
            )
            return Styles(), []
        base = self.path.parent if self.path is not None else Path.cwd()
        merged = Styles()
        files: list[Path] = []
        for reference in references:
            if reference.startswith(("http://", "https://")):
                self._report(
                    THEME_KEY,
                    f"{reference!r} is not fetched: c4studio downloads nothing "
                    "a CALM file names by URL. Save the theme beside the "
                    "architecture and name the file",
                    "theme",
                    Severity.WARNING,
                )
                continue
            path = (base / reference).resolve()
            try:
                styles = load_theme_file(path)
            except OSError:
                self._report(
                    THEME_KEY,
                    f"theme file not found: {reference!r} ({path})",
                    "theme",
                    Severity.WARNING,
                )
                continue
            except ThemeLoadError as exc:
                self._report(
                    THEME_KEY,
                    f"{reference!r} is not a valid theme: {exc}",
                    "theme",
                    Severity.WARNING,
                )
                continue
            merged.element_styles.extend(styles.element_styles)
            merged.relationship_styles.extend(styles.relationship_styles)
            files.append(path)
        return merged, files
