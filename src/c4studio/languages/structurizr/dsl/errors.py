"""What parsing raises and warns with."""

from __future__ import annotations

from pathlib import Path

from c4studio.diagnostics import Diagnostic, Severity
from c4studio.languages.base import SourceError


class ParseError(SourceError):
    """A problem that stopped parsing.

    Carries its position as data rather than only inside the message, so
    editors and CI can place it. ``path`` and ``line`` refer to the file
    the problem is actually in — resolved through the include source map,
    so a problem inside an ``!include``-ed fragment names that fragment.
    """

    def __init__(
        self,
        message: str,
        *,
        line: int | None = None,
        column: int | None = None,
        end_column: int | None = None,
        path: Path | None = None,
        code: str = "parse-error",
        diagnostics: list[Diagnostic] | None = None,
    ) -> None:
        super().__init__(message)
        self._diagnostics = diagnostics
        self.message = message
        self.line = line
        self.column = column
        self.end_column = end_column
        self.path = path
        self.code = code

    @property
    def diagnostics(self) -> list[Diagnostic]:
        """Every problem found, in source order.

        Parsing recovers from a bad statement and keeps going, so a file
        with several mistakes reports all of them at once instead of one
        per run. Errors raised before recovery is possible — a circular
        ``!include``, a missing include target — carry just themselves.
        """
        return self._diagnostics or [self.as_diagnostic()]

    def as_diagnostic(self) -> Diagnostic:
        """Return this error as a :class:`Diagnostic`."""
        return Diagnostic(
            message=self.message,
            severity=Severity.ERROR,
            path=self.path,
            line=self.line,
            column=self.column,
            end_column=self.end_column,
            code=self.code,
        )


class UnsupportedFeatureWarning(UserWarning):
    """Warning issued when the DSL uses a feature the parser ignores."""
