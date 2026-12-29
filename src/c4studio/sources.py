"""What a source file is, and how to load it (PP-286).

The CLI, the Studio and every command that loads a workspace ask this
module what a file is, so the answer is the same everywhere. The answer is
a :class:`~c4studio.languages.base.Language`, which is then asked whatever
the caller wanted to know; nothing here knows any language by name.

A ``.json`` file is identified by its **contents**, never by its suffix.
JSON that no language recognises is *data*: a lint configuration, a model
schema, a CALM pattern or C4 mapping, a layout file. It can be edited, but
it is not a workspace, and loading it says what it is instead of failing
obscurely.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from c4studio.languages.base import Language, SourceError, Timeline
from c4studio.languages.registry import (
    LANGUAGES,
    describe_json,
    language_of_json,
    language_of_suffix,
)
from c4studio.models import Workspace


class WorkspaceLoadError(Exception):
    """A file that cannot be loaded as a workspace, and why."""


#: A JSON file larger than this is not read to identify it. Workspaces that
#: large are Structurizr exports in practice, which is what is assumed.
SNIFF_LIMIT = 32 * 1024 * 1024

_UNREADABLE = object()


def is_layout_file(path: Path) -> bool:
    """A per-user layout file (``<stem>.layout.json``), never a source."""
    return path.name.endswith(".layout.json")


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


def detect_language(path: Path, text: str | None = None) -> Language | None:
    """The language of the workspace in ``path``, or ``None`` when it holds none.

    Args:
        path: The file. Its suffix may decide; a ``.json`` file is read.
        text: The file's contents when already in hand, such as an
            editor's unsaved buffer; read from disk otherwise.
    """
    if is_layout_file(path):
        return None
    suffix = path.suffix.lower()
    if suffix != ".json":
        return language_of_suffix(suffix)
    data = _read_json(path, text)
    return None if data is _UNREADABLE else language_of_json(data)


def classify(path: Path) -> str | None:
    """What the Studio lists a file as, or ``None`` to leave it out.

    * ``workspace``: loadable, in any language;
    * ``fragment``: part of one, as DSL that an ``!include`` pulls in,
      editable but not loadable on its own;
    * ``data``: JSON that is not a workspace, editable but not loadable.

    Layout files are per-user state and are never listed.
    """
    if is_layout_file(path):
        return None
    suffix = path.suffix.lower()
    if suffix == ".json":
        return "workspace" if detect_language(path) is not None else "data"
    language = language_of_suffix(suffix)
    if language is None:
        return None
    try:
        with path.open(encoding="utf-8", errors="ignore") as handle:
            head = handle.read(8192)
    except OSError:
        return None
    return "fragment" if language.is_fragment(head) else "workspace"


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
    language = detect_language(path)
    if language is not None:
        try:
            return language.load(path)
        except (SourceError, OSError, ValueError) as exc:
            raise WorkspaceLoadError(
                f"Failed to load workspace from {path}: {exc}"
            ) from exc
    if path.suffix.lower() == ".json":
        raise _not_a_workspace(path)
    known = [s for language in LANGUAGES for s in language.suffixes if s]
    raise WorkspaceLoadError(
        f"Unsupported file type: {path.suffix or '(none)'}. "
        f"Use {', '.join(known)} or .json"
    )


def load_timeline(path: Path) -> Timeline | None:
    """The timeline in ``path``, or ``None`` when it holds something else.

    Raises:
        WorkspaceLoadError: It is a timeline, and cannot be used.
    """
    if path.suffix.lower() != ".json" or is_layout_file(path):
        return None
    data = _read_json(path, None)
    # An architecture is a workspace, whatever else is in the file.
    if data is _UNREADABLE or language_of_json(data) is not None:
        return None
    for language in LANGUAGES:
        try:
            timeline = language.timeline(data, path)
        except SourceError as exc:
            raise WorkspaceLoadError(f"{path}: {exc}") from exc
        if timeline is not None:
            return timeline
    return None


def watched_files(path: Path) -> list[Path]:
    """The files a workspace is read from, for live reload: the file, and
    what its language pulls in, such as includes, mappings and themes."""
    language = detect_language(path)
    return [path] if language is None else language.watched_files(path)


@dataclass(frozen=True)
class LoadedSource:
    """A loaded workspace, with what it was loaded from.

    Attributes:
        workspace: The model.
        language: The language it was read in.
        watched_files: The files to watch for live reload.
    """

    workspace: Workspace
    language: Language
    watched_files: list[Path]


def load_source(path: Path) -> LoadedSource:
    """Load ``path`` and say what it was.

    Raises:
        WorkspaceLoadError: As :func:`load_workspace`.
    """
    workspace = load_workspace(path)
    language = detect_language(path)
    if language is None:  # the file changed between the two reads
        raise WorkspaceLoadError(f"{path} changed while it was being loaded")
    return LoadedSource(workspace, language, language.watched_files(path))


def element_locations(path: Path) -> dict[str, tuple[Path, int]]:
    """Where a workspace defines each element: ``{element_id: (file, line)}``."""
    language = detect_language(path)
    return {} if language is None else language.element_locations(path)
