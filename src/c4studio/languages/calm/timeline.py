"""CALM timelines: one architecture at different moments (PP-386).

A timeline lists ``moments``, each naming an architecture file under
``details.detailed-architecture``, and says which is the ``current-moment``.
c4studio draws one view of each side by side. Like everything else a CALM
file names, an architecture is read from disk and never fetched.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from c4studio.languages.base import Moment, SourceError, Timeline

#: In the timeline's metadata: the view to draw of every moment.
VIEW_KEY = "c4studio.timeline.view"


def is_timeline(data: Any) -> bool:
    return isinstance(data, dict) and isinstance(data.get("moments"), list)


def read_timeline(data: dict[str, Any], path: Path) -> Timeline:
    """Read a parsed timeline.

    Raises:
        SourceError: A moment names no architecture on disk, two share an
            id, or there is none.
    """
    moments = [
        _moment(value, f"moments[{index}]", path)
        for index, value in enumerate(data["moments"])
    ]
    if not moments:
        raise SourceError("the timeline has no moments")
    keys = [moment.key for moment in moments]
    for key in keys:
        if keys.count(key) > 1:
            raise SourceError(f"two moments have the unique-id {key!r}")
    current = data.get("current-moment", keys[-1])
    if current not in keys:
        raise SourceError(f"current-moment: there is no moment {current!r}")
    metadata = _metadata(data.get("metadata"))
    return Timeline(
        title=_text(metadata.get("title")) or path.name.removesuffix(".json"),
        moments=tuple(moments),
        current=current,
        view=_text(metadata.get(VIEW_KEY)),
    )


def _moment(value: Any, place: str, timeline: Path) -> Moment:
    if not isinstance(value, dict) or not _text(value.get("unique-id")):
        raise SourceError(f"{place}: a moment needs a unique-id")
    details = value.get("details")
    named = _text(
        details.get("detailed-architecture") if isinstance(details, dict) else None
    )
    where = f"{place}.details.detailed-architecture"
    if not named:
        raise SourceError(f"{where}: names no architecture to draw")
    if named.startswith(("http://", "https://")):
        raise SourceError(
            f"{where}: {named!r} is not fetched: c4studio downloads nothing a "
            "CALM file names by URL. Save it beside the timeline and name the file"
        )
    path = timeline.parent / named
    if not path.is_file():
        raise SourceError(f"{where}: file not found: {named!r}")
    key = _text(value["unique-id"])
    return Moment(
        key=key,
        name=_text(value.get("name")) or key,
        path=path,
        since=_text(value.get("valid-from")),
    )


def _metadata(value: Any) -> dict[str, Any]:
    """CALM metadata, an object or a list of them, as one object."""
    parts = value if isinstance(value, list) else [value]
    return {k: v for part in parts if isinstance(part, dict) for k, v in part.items()}


def _text(value: Any) -> str:
    return value.strip() if isinstance(value, str) else ""
