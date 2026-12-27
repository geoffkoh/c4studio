"""What a source file is, and how to load it (PP-286).

c4studio reads Structurizr DSL, Structurizr workspace JSON and, as that
support lands, FINOS CALM architecture documents. The CLI, the Studio and
every command that loads a workspace ask this module what a file is, so the
answer is the same everywhere.

A ``.json`` file is identified by its **contents**, never by its suffix:

* a top-level object with ``model`` or ``views`` (directly, or inside a
  ``workspace`` object) is a Structurizr workspace;
* one with a ``nodes`` or ``relationships`` array is a CALM architecture;
* anything else is *data*: a lint configuration, a model schema, a CALM
  pattern or C4 mapping, a layout file. It can be edited, but it is not a
  workspace, and loading it says what it is instead of failing obscurely.

``$schema`` is never trusted on its own: a CALM *pattern* names the CALM
meta-schema too, and an architecture generated from a pattern often names
the pattern.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from typing import Any

from c4studio.languages.calm import calm_watched_files, load_calm
from c4studio.languages.calm.locations import calm_locations
from c4studio.languages.structurizr.dsl import (
    ParseError,
    collect_source_files,
    parse_dsl_file,
)
from c4studio.languages.structurizr.json_reader import parse_json
from c4studio.languages.structurizr.locations import element_locations as dsl_locations
from c4studio.models import Workspace


class SourceFormat(StrEnum):
    """The formats c4studio can load a workspace from."""

    DSL = "dsl"
    STRUCTURIZR_JSON = "structurizr-json"
    CALM = "calm"


class WorkspaceLoadError(Exception):
    """A file that cannot be loaded as a workspace, and why."""


#: Suffixes read as Structurizr DSL. A suffix-less file is DSL too.
DSL_SUFFIXES = frozenset({".dsl", ".structurizr", ""})

#: Suffixes that may hold a source the Studio lists or edits.
SOURCE_SUFFIXES = frozenset({".dsl", ".json", ".structurizr"})

#: A JSON file larger than this is not read to identify it. Workspaces that
#: large are Structurizr exports in practice, which is what is assumed.
SNIFF_LIMIT = 32 * 1024 * 1024

_WORKSPACE_RE = re.compile(r"^\s*workspace\b", re.MULTILINE)
_UNREADABLE = object()


def is_layout_file(path: Path) -> bool:
    """A per-user layout file (``<stem>.layout.json``), never a source."""
    return path.name.endswith(".layout.json")


def json_format(data: Any) -> SourceFormat | None:
    """The workspace format of parsed JSON, or ``None`` when it is none."""
    if not isinstance(data, dict):
        return None
    # The JSON parser also takes a workspace wrapped as {"workspace": {...}}.
    inner = data.get("workspace")
    for candidate in (data, inner if isinstance(inner, dict) else {}):
        if isinstance(candidate.get("model"), dict) or isinstance(
            candidate.get("views"), dict
        ):
            return SourceFormat.STRUCTURIZR_JSON
    if isinstance(data.get("nodes"), list) or isinstance(
        data.get("relationships"), list
    ):
        return SourceFormat.CALM
    return None


def describe_json(data: Any) -> str:
    """Say what a JSON document that is not a workspace appears to be."""
    if not isinstance(data, dict):
        return "it is JSON, but not an object"
    schema = str(data.get("$schema", ""))
    if "calm.finos.org" in schema:
        if "transitions" in data:
            return "it is a CALM flow document, which belongs to an architecture"
        if any(key in data for key in ("properties", "prefixItems", "allOf")):
            return (
                "it is a CALM pattern, a schema for architectures, not an "
                "architecture itself"
            )
        if "node-types" in data:
            return "it is a CALM C4 mapping"
        return "it names a CALM schema, but has no nodes or relationships"
    if "rules" in data or "namespaces" in data:
        return "it looks like a c4studio model schema"
    if {"ignore", "select", "naming"} & set(data):
        return "it looks like a c4studio lint configuration"
    return "it has neither a Structurizr `model` nor CALM `nodes`"


def _read_json(path: Path, text: str | None) -> Any:
    """Parse ``text``, or the file, or return ``_UNREADABLE``."""
    if text is None:
        try:
            if path.stat().st_size > SNIFF_LIMIT:
                return {"model": {}}
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return _UNREADABLE
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return _UNREADABLE


def detect_format(path: Path, text: str | None = None) -> SourceFormat | None:
    """The workspace format of ``path``, or ``None`` when it holds none.

    Args:
        path: The file. Its suffix decides DSL; a ``.json`` file is read.
        text: The file's contents when already in hand, such as an
            editor's unsaved buffer; read from disk otherwise.
    """
    if is_layout_file(path):
        return None
    suffix = path.suffix.lower()
    if suffix in DSL_SUFFIXES:
        return SourceFormat.DSL
    if suffix != ".json":
        return None
    data = _read_json(path, text)
    return None if data is _UNREADABLE else json_format(data)


def classify(path: Path) -> str | None:
    """What the Studio lists a file as, or ``None`` to leave it out.

    * ``workspace``: loadable, in any format;
    * ``fragment``: DSL that an ``!include`` pulls in, editable but not
      loadable on its own;
    * ``data``: JSON that is not a workspace, editable but not loadable.

    Layout files are per-user state and are never listed.
    """
    if is_layout_file(path):
        return None
    suffix = path.suffix.lower()
    if suffix == ".json":
        return "workspace" if detect_format(path) is not None else "data"
    if suffix not in DSL_SUFFIXES:
        return None
    try:
        with path.open(encoding="utf-8", errors="ignore") as handle:
            head = handle.read(8192)
    except OSError:
        return None
    return "workspace" if _WORKSPACE_RE.search(head) else "fragment"


def _not_a_workspace(path: Path) -> WorkspaceLoadError:
    data = _read_json(path, None)
    if data is _UNREADABLE:
        try:
            json.loads(path.read_text(encoding="utf-8"))
        except (OSError, UnicodeDecodeError) as exc:
            return WorkspaceLoadError(f"Cannot read {path}: {exc}")
        except json.JSONDecodeError as exc:
            return WorkspaceLoadError(
                f"{path} is not valid JSON: line {exc.lineno}, column {exc.colno}: "
                f"{exc.msg}"
            )
    return WorkspaceLoadError(f"{path} is not a workspace: {describe_json(data)}")


def load_workspace(path: Path) -> Workspace:
    """Load the workspace in ``path``, whatever its format.

    Raises:
        WorkspaceLoadError: The file is not a workspace, cannot be read, or
            its contents are rejected by the parser.
    """
    fmt = detect_format(path)
    try:
        if fmt is SourceFormat.DSL:
            return parse_dsl_file(path)
        if fmt is SourceFormat.STRUCTURIZR_JSON:
            return parse_json(path.read_text(encoding="utf-8"))
        if fmt is SourceFormat.CALM:
            return load_calm(path)
    except (ParseError, OSError, ValueError) as exc:
        raise WorkspaceLoadError(
            f"Failed to load workspace from {path}: {exc}"
        ) from exc
    if path.suffix.lower() == ".json":
        raise _not_a_workspace(path)
    raise WorkspaceLoadError(
        f"Unsupported file type: {path.suffix or '(none)'}. "
        "Use .dsl, .structurizr or .json"
    )


def watched_files(path: Path) -> list[Path]:
    """The files a workspace is read from, for live reload.

    DSL is the file and every transitive ``!include``; a CALM architecture
    is the file, its C4 mapping chain (PP-292), its themes and the Markdown
    it names; a Structurizr JSON workspace is one file.
    """
    if path.suffix.lower() == ".json":
        if detect_format(path) is SourceFormat.CALM:
            return calm_watched_files(path)
        return [path]
    return collect_source_files(path)


@dataclass(frozen=True)
class LoadedSource:
    """A loaded workspace, with what it was loaded from.

    Attributes:
        workspace: The model.
        format: The format it was read in.
        watched_files: The files to watch for live reload.
    """

    workspace: Workspace
    format: SourceFormat
    watched_files: list[Path]


def load_source(path: Path) -> LoadedSource:
    """Load ``path`` and say what it was.

    Raises:
        WorkspaceLoadError: As :func:`load_workspace`.
    """
    workspace = load_workspace(path)
    fmt = detect_format(path)
    if fmt is None:  # the file changed between the two reads
        raise WorkspaceLoadError(f"{path} changed while it was being loaded")
    return LoadedSource(workspace, fmt, watched_files(path))


def element_locations(path: Path) -> dict[str, tuple[Path, int]]:
    """Where a workspace defines each element: ``{element_id: (file, line)}``.

    A CALM document gives each node's line, which its instances and
    deployment node share (PP-288). Structurizr JSON has none.
    """
    if path.suffix.lower() == ".json":
        return calm_locations(path)
    return dsl_locations(path)
