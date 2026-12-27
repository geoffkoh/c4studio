"""The FINOS CALM CLI's ``calm validate``, as c4studio diagnostics (PP-294).

c4studio checks a CALM document's structure itself (:mod:`.reader`), but
validating an architecture against a *pattern* is JSON Schema plus FINOS's
Spectral rules, which only the CALM CLI implements. So this runs the CLI,
when it is installed, and reads its JSON report:

- **Finding it.** ``calm`` on ``PATH``, or the file ``C4STUDIO_CALM``
  names; then ``calm --version`` must print a version, so another program
  called ``calm`` is not mistaken for it.
- **Running it.** ``calm validate -p <pattern> -a <architecture> -f json``
  from the architecture's folder, with ``-u url-to-local-file-mapping.json``
  when that file is beside it (as in FINOS's samples), under a timeout.
  The CLI may download the CALM meta-schemas a pattern names.
- **Reading it.** A finding exits 1 with a report on stdout, so the exit
  code says nothing: a report that parses is a result. Each finding is a
  :class:`~c4studio.diagnostics.Diagnostic` coded ``calm:<code>``, at the
  CLI's own line, or found by :mod:`.locator` from its path when it gives
  none.

It is run by ``c4 lint --calm-pattern`` only, never by the Studio's
polling: a subprocess and perhaps a download on every poll would be wrong.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from c4studio.diagnostics import Diagnostic, Severity
from c4studio.languages.calm.locator import Locator, parse_pointer

#: Overrides the ``calm`` found on ``PATH``.
CALM_ENV = "C4STUDIO_CALM"
#: The URL-to-file mapping ``calm validate -u`` reads, when it is beside
#: the architecture.
URL_MAPPING = "url-to-local-file-mapping.json"
TIMEOUT_SECONDS = 60
_VERSION = re.compile(r"^\d+\.\d+\.\d+")


class CalmCliError(RuntimeError):
    """The CALM CLI is missing, timed out, or said something unreadable."""


def find_calm() -> str:
    """The CALM CLI to run, checked to be it.

    Raises:
        CalmCliError: There is none, or the ``calm`` found is not it.
    """
    named = os.environ.get(CALM_ENV)
    executable = named or shutil.which("calm")
    if not executable:
        raise CalmCliError(
            "the FINOS CALM CLI is not installed: install it with "
            f"`npm install -g @finos/calm-cli`, or set {CALM_ENV} to its path"
        )
    try:
        version = subprocess.run(
            [executable, "--version"],
            capture_output=True,
            text=True,
            # UTF-8, not the locale's codepage: on Windows that is
            # cp1252, which garbles every non-ASCII name (PP-334).
            encoding="utf-8",
            errors="replace",
            timeout=TIMEOUT_SECONDS,
            check=False,
        ).stdout.strip()
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise CalmCliError(f"cannot run {executable}: {exc}") from exc
    if not _VERSION.match(version):
        raise CalmCliError(
            f"{executable} is not the FINOS CALM CLI: `--version` printed "
            f"{version[:80]!r}"
        )
    return executable


def run_validate(
    architecture: Path, pattern: str, *, executable: str | None = None
) -> Any:
    """Run ``calm validate`` and return its parsed JSON report.

    Args:
        architecture: The architecture file.
        pattern: The pattern, a path or a URL, passed to the CLI as given.
        executable: The CLI; found by :func:`find_calm` when omitted.

    Raises:
        CalmCliError: The CLI is missing, timed out, or printed no report.
    """
    executable = executable or find_calm()
    folder = architecture.resolve().parent
    command = [executable, "validate", "-a", str(architecture.resolve()), "-f", "json"]
    pattern_path = Path(pattern)
    is_url = re.match(r"^[a-z][a-z0-9+.-]*://", pattern, re.IGNORECASE) is not None
    command[2:2] = ["-p", pattern if is_url else str(pattern_path.resolve())]
    if (folder / URL_MAPPING).is_file():
        command += ["-u", URL_MAPPING]
    try:
        completed = subprocess.run(
            command,
            capture_output=True,
            text=True,
            # UTF-8, not the locale's codepage: on Windows that is
            # cp1252, which garbles every non-ASCII name (PP-334).
            encoding="utf-8",
            errors="replace",
            cwd=folder,
            timeout=TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise CalmCliError(
            f"`calm validate` did not finish in {TIMEOUT_SECONDS} seconds"
        ) from exc
    except OSError as exc:
        raise CalmCliError(f"cannot run {executable}: {exc}") from exc
    try:
        report = json.loads(completed.stdout)
    except json.JSONDecodeError as exc:
        detail = (completed.stderr or completed.stdout).strip().splitlines()
        last = detail[-1] if detail else f"exit code {completed.returncode}"
        raise CalmCliError(f"`calm validate` printed no report: {last}") from exc
    if not isinstance(report, dict):
        raise CalmCliError("`calm validate` printed something other than a report")
    return report


def report_diagnostics(report: Any, architecture: Path, text: str) -> list[Diagnostic]:
    """The findings in a ``calm validate`` report, as diagnostics.

    Args:
        report: The parsed report.
        architecture: The file it is about, named in each diagnostic.
        text: That file's text, to place findings the CLI gives no line.
    """
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        data = None
    locator = Locator(text, data) if data is not None else None
    return [
        _diagnostic(item, architecture, locator)
        for key in ("jsonSchemaValidationOutputs", "spectralSchemaValidationOutputs")
        for item in report.get(key) or []
        if isinstance(item, dict)
    ]


def _diagnostic(
    item: dict[str, Any], path: Path, locator: Locator | None
) -> Diagnostic:
    pointer = str(item.get("path") or "")
    line: int | None = None
    column: int | None = None
    if isinstance(item.get("line_start"), int):
        # The CLI's lines are 1-based and its characters 0-based.
        line = item["line_start"]
        if isinstance(item.get("character_start"), int):
            column = item["character_start"] + 1
    elif locator is not None and pointer:
        found = locator.nearest(parse_pointer(pointer))
        if found is not None:
            line, column = found
    severity = Severity.ERROR if item.get("severity") == "error" else Severity.WARNING
    message = str(item.get("message") or "invalid")
    return Diagnostic(
        message=f"{pointer}: {message}" if pointer else message,
        severity=severity,
        path=path,
        line=line,
        column=column,
        code=f"calm:{item.get('code') or 'validate'}",
    )


def validate_against_pattern(architecture: Path, pattern: str) -> list[Diagnostic]:
    """``calm validate`` an architecture against a pattern.

    Raises:
        CalmCliError: As :func:`run_validate`.
        OSError: The architecture cannot be read.
    """
    report = run_validate(architecture, pattern)
    return report_diagnostics(
        report, architecture, architecture.read_text(encoding="utf-8")
    )
