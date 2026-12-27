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
from c4studio.languages.registry import SOURCE_SUFFIXES
from c4studio.sources import detect_language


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


def lock_reason(path: Path | None, text: str | None = None) -> str | None:
    """Why the Studio must not write ``path``, or ``None`` when it may (PP-322).

    A source can lock itself, as a CALM architecture does with
    ``c4studio.calm.readOnly: true`` for a file another tool generates.
    ``text`` is the content to judge; without it the file on disk is read.
    """
    if path is None:
        return None
    language = detect_language(path, text)
    if language is None or not language.can_lock:
        return None
    if text is None:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return None
    return language.lock_reason(text)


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
    locked = lock_reason(path, text) is not None
    language = detect_language(path, text)
    return {
        "modelEditable": not locked,
        "styleEditable": language is not None
        and language.styles_editable
        and not locked,
        "elementStyleEditable": language is not None
        and language.element_styles_editable
        and not locked,
    }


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
