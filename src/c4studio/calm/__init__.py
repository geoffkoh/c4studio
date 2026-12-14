"""FINOS CALM architectures as a c4studio source format.

``document`` holds the typed document, ``locator`` maps JSON pointers to
lines, ``reader`` reads and structurally checks a document, ``mapping``
and ``project`` turn it into a workspace, and ``views`` gives that
workspace its views. Nothing here depends on the web app.
"""

from __future__ import annotations

from pathlib import Path

from c4studio.calm.document import CalmDocument
from c4studio.calm.project import Projection, project
from c4studio.calm.reader import CalmReadResult, read_calm, read_calm_file
from c4studio.calm.views import add_views
from c4studio.diagnostics import Diagnostic, Severity
from c4studio.models import Workspace

__all__ = [
    "CalmDocument",
    "CalmLoadError",
    "CalmReadResult",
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
    projection = project(
        result.document,
        name=name or (path.stem.split(".")[0] if path else "Architecture"),
        path=path,
        locator=result.locator,
    )
    add_views(projection, result.document, path=path, locator=result.locator)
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
