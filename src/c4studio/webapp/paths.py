"""Paths a client names, and the files at them.

Every path in a request is relative to the served folder and is resolved
here, which is what keeps a request inside it.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

from fastapi import HTTPException

from c4studio.diagnostics import Diagnostic
from c4studio.languages.calm import (
    READ_ONLY_KEY,
    calm_locked,
)
from c4studio.sources import (
    SOURCE_SUFFIXES,
    SourceFormat,
    detect_format,
)


def relative_or_name(path: Path, root: Path) -> str:
    """``path`` relative to ``root`` for the client, or its name if outside."""
    try:
        return path.relative_to(root).as_posix() or "."
    except ValueError:
        return path.name


def safe_resolve(root: Path, rel: str) -> Path:
    """Resolve ``rel`` under ``root``, rejecting traversal and bad suffixes.

    Args:
        root: The directory that resolved paths must stay within.
        rel: A relative path supplied by the client.

    Returns:
        The resolved absolute path.

    Raises:
        HTTPException: 400 if the path escapes ``root`` or has an unsupported
            suffix.
    """
    candidate = (root / rel).resolve()
    if not candidate.is_relative_to(root):
        raise HTTPException(status_code=400, detail="Path escapes the root directory")
    if candidate.suffix.lower() not in SOURCE_SUFFIXES:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {candidate.suffix or '(none)'}",
        )
    return candidate


def safe_resolve_dir(root: Path, rel: str) -> Path:
    """Resolve a *directory* path under ``root``, rejecting traversal.

    :func:`safe_resolve` insists on a source suffix, which a folder does
    not have. The traversal guard is the part that matters and is kept; the
    suffix allowlist is what is dropped, deliberately and only here.
    """
    candidate = (root / rel).resolve()
    if not candidate.is_relative_to(root):
        raise HTTPException(status_code=400, detail="Path escapes the root directory")
    if candidate == root:
        raise HTTPException(status_code=400, detail="Refusing to operate on the root")
    return candidate


def display_path(root: Path, path: Path | None) -> str | None:
    if path is None:
        return None
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        return str(path)


def fingerprint_of(path: Path) -> str | None:
    """Content hash of a file, or ``None`` when it does not exist.

    A hash rather than an mtime, because this answers "is this still the
    text the editor last saw?". Mtimes move when a file is copied, checked
    out or restored without its content changing, and two writes inside one
    filesystem clock tick share one mtime.

    Mtime keeps its own job in :func:`watch_token_of`, where the question is
    the cheaper "did anything change?" and hashing every watched file on
    every poll would be far too expensive. Two questions, two mechanisms.
    """
    try:
        return "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
    except OSError:
        return None


def read_source(path: Path) -> tuple[str, bool]:
    """Return a file's text and whether it is safe to edit.

    A file that is not valid UTF-8 is still *shown* — with the offending
    bytes replaced, which is what a viewer wants — but is flagged
    uneditable, and :func:`save_source` refuses it. Round-tripping replaced
    bytes through an editor would write U+FFFD over whatever was really
    there, destroying data to no purpose.
    """
    raw = path.read_bytes()
    try:
        return raw.decode("utf-8"), True
    except UnicodeDecodeError:
        return raw.decode("utf-8", errors="replace"), False


def is_calm(path: Path | None, text: str | None = None) -> bool:
    """Whether ``path`` (or ``text`` destined for it) is a CALM architecture.

    The Studio edits CALM source as text (PP-322) unless it locks itself
    (:func:`locks_itself`); the card's recolouring still refuses it.
    """
    return path is not None and detect_format(path, text) is SourceFormat.CALM


def locks_itself(path: Path | None, text: str | None = None) -> bool:
    """Whether ``path`` is a CALM architecture that locks itself (PP-322).

    CALM is editable in the Studio like DSL, unless its metadata says
    ``c4studio.calm.readOnly: true``, for a file another tool generates.
    ``text`` is the content to judge; without it the file on disk is read.
    """
    if path is None or not is_calm(path, text):
        return False
    if text is None:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return False
    return calm_locked(text)


def editability(path: Path) -> dict[str, bool]:
    """``modelEditable`` and ``styleEditable`` for the loaded source (PP-322).

    Reads the file at most once, since ``/api/status`` asks on every poll.
    """
    text: str | None = None
    if path.suffix.lower() == ".json":
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            text = None
    fmt = detect_format(path, text)
    locked = fmt is SourceFormat.CALM and text is not None and calm_locked(text)
    return {
        "modelEditable": not locked,
        # The card recolours DSL, and CALM through its theme file (PP-324).
        "styleEditable": fmt is SourceFormat.DSL
        or (fmt is SourceFormat.CALM and not locked),
        # "Only this element" gives the element a tag, which CALM has not.
        "elementStyleEditable": fmt is SourceFormat.DSL,
    }


CALM_LOCKED = (
    "This CALM architecture is read-only in the Studio: its metadata says "
    f"{READ_ONLY_KEY!r}: true, for a file another tool generates. Edit the "
    "JSON elsewhere, or remove the key to edit it here"
)


def client_diagnostic(root: Path, diagnostic: Diagnostic) -> dict[str, Any]:
    """``Diagnostic.to_dict()`` with ``path`` made relative to the root.

    The client matches diagnostics against editor tabs, which are keyed by
    root-relative path. ``to_dict`` stays the single source of key names so
    this and ``c4 check --json`` never drift apart.
    """
    data = diagnostic.to_dict()
    if diagnostic.path is not None:
        try:
            data["path"] = diagnostic.path.relative_to(root).as_posix()
        except ValueError:
            data["path"] = diagnostic.path.name
    return data
