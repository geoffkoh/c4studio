"""Finding the source files under the served folder."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from c4studio.languages.registry import SOURCE_SUFFIXES
from c4studio.sources import (
    classify,
    detect_language,
)

_SKIP_DIRS = frozenset({"node_modules", ".venv", "__pycache__"})


_MAX_DEPTH = 5


def kind_of(path: Path) -> str | None:
    """What a source file is listed as; see :func:`c4studio.sources.classify`.

    ``workspace`` can be loaded, a DSL ``fragment`` and JSON ``data`` can
    only be edited, and ``None`` (a layout file) is not listed at all.
    """
    return classify(path)


def _signature(path: Path, *, with_size: bool) -> str:
    """Stat-based change token for one directory or file.

    A directory's mtime moves when an entry is added, removed or renamed in
    it, which is exactly what would change the walk's result. A file's mtime
    and size stand in for "might this still be a workspace root?".
    """
    try:
        info = path.stat()
    except OSError:
        return "missing"
    return f"{info.st_mtime_ns}:{info.st_size}" if with_size else str(info.st_mtime_ns)


@dataclass
class Discovery:
    """A completed walk, plus everything its result depended on.

    Attributes:
        entries: The walk's answer — ``{"path", "kind", "format"}`` per
            listable source, ordered as the walk found them. ``format`` is
            the workspace format, empty for a fragment or data.
        directories: Every directory the walk descended into, with the
            signature it had at the time.
        candidates: Every file that was classified, with its signature and
            the answer (kind, format), so an unchanged file is never opened
            and read again.
    """

    entries: list[dict[str, str]]
    directories: dict[Path, str]
    candidates: dict[Path, tuple[str, str | None, str]]

    def is_current(self) -> bool:
        """Whether re-walking would reach the same answer.

        Any addition, removal or rename moves the mtime of the directory
        holding it, and any edit that could change a file's classification
        moves that file's mtime or size — so re-stat-ing what the walk
        depended on is enough. Stat is ~40x cheaper than the 8 KB reads it
        avoids.
        """
        return all(
            _signature(directory, with_size=False) == token
            for directory, token in self.directories.items()
        ) and all(
            _signature(file, with_size=True) == token
            for file, (token, _, _) in self.candidates.items()
        )


def walk_source_files(root: Path, previous: Discovery | None) -> Discovery:
    """Walk ``root`` for loadable sources, reusing ``previous`` where valid.

    Recurses up to ``_MAX_DEPTH`` levels, skipping hidden directories and
    well-known noise directories (``node_modules``, ``.venv`` ...).

    A file whose signature is unchanged keeps the answer the previous walk
    computed for it, so the 8 KB read happens once per edit rather than once
    per request.
    """
    known = previous.candidates if previous else {}
    entries_found: list[dict[str, str]] = []
    directories: dict[Path, str] = {}
    candidates: dict[Path, tuple[str, str | None, str]] = {}

    def walk(directory: Path, depth: int) -> None:
        if depth > _MAX_DEPTH:
            return
        directories[directory] = _signature(directory, with_size=False)
        try:
            entries = sorted(directory.iterdir())
        except OSError:
            return
        for entry in entries:
            if entry.is_dir():
                if entry.name.startswith(".") or entry.name in _SKIP_DIRS:
                    continue
                walk(entry, depth + 1)
            elif entry.suffix.lower() in SOURCE_SUFFIXES:
                token = _signature(entry, with_size=True)
                cached = known.get(entry)
                if cached and cached[0] == token:
                    _, kind, fmt = cached
                else:
                    kind = kind_of(entry)
                    found = detect_language(entry) if kind == "workspace" else None
                    fmt = found.name if found is not None else ""
                candidates[entry] = (token, kind, fmt)
                if kind is not None:
                    entries_found.append(
                        {
                            "path": entry.relative_to(root).as_posix(),
                            "kind": kind,
                            "format": fmt,
                        }
                    )

    walk(root, 0)
    return Discovery(
        entries=entries_found, directories=directories, candidates=candidates
    )
