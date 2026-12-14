"""FINOS CALM architectures as a c4studio source format.

``document`` holds the typed document, ``locator`` maps JSON pointers to
lines, ``reader`` reads and structurally checks a document, ``mapping``
and ``project`` turn it into a workspace, and ``views`` gives that
workspace its views. Nothing here depends on the web app.
"""

from __future__ import annotations

from contextlib import suppress
from pathlib import Path
from typing import Any

from c4studio.calm.document import CalmDocument
from c4studio.calm.locator import Locator
from c4studio.calm.mapping import (
    MAPPING_KEY,
    C4Mapping,
    MappingError,
    default_mapping,
    load_mapping,
)
from c4studio.calm.project import Projection, project
from c4studio.calm.reader import CalmReadResult, read_calm, read_calm_file
from c4studio.calm.views import VIEW_FAMILIES, VIEWS_KEY, add_views
from c4studio.diagnostics import Diagnostic, Severity
from c4studio.models import Workspace

__all__ = [
    "CalmDocument",
    "CalmLoadError",
    "CalmReadResult",
    "calm_watched_files",
    "load_calm",
    "project_calm",
    "read_calm",
    "read_calm_file",
]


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
    """The files a CALM architecture is drawn from: itself and its mapping.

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
    return files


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
        found = self.locator.nearest(self._place(key)) if self.locator else None
        line, column = found if found is not None else (None, None)
        self.diagnostics.append(
            Diagnostic(
                message=f"metadata.{key}: {message}",
                severity=severity,
                path=self.path,
                line=line,
                column=column,
                code=f"calm:{code}",
            )
        )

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
