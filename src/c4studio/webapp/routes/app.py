"""Routes about the app itself: what it can do, and ELK."""

from __future__ import annotations

import importlib.metadata
import importlib.resources
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse

from c4studio.render import renderer_script
from c4studio.webapp.state import AppState, get_state

router = APIRouter()


def _version() -> str:
    """The installed distribution version, or ``"unknown"`` from a checkout."""
    try:
        return importlib.metadata.version("c4studio")
    except importlib.metadata.PackageNotFoundError:  # pragma: no cover - source tree
        return "unknown"


@router.get("/api/capabilities")
def capabilities(state: AppState = Depends(get_state)) -> dict[str, Any]:
    """Report what this server allows, so the SPA can gate its UI.

    Answers with no workspace loaded — it describes the server, not a
    workspace. ``features`` is an open map for the same reason the
    layout sidecar's sections are additive: a later release can add a
    key without a shape change, and an older client ignores what it
    does not recognise.
    """
    read_only = state.config.read_only
    return {
        "readOnly": read_only,
        "mode": "viewer" if read_only else "studio",
        "version": _version(),
        "features": {
            "editSource": not read_only,
            # Arranging a diagram is part of reading it, so Viewer
            # keeps its layout writes (the sidecar is gitignored
            # per-user UI state regardless).
            "saveLayout": True,
            "checkSource": True,
            # Off unless asked for, and reported here so the UI cannot
            # offer what the server will not do.
            "assistant": (not read_only) and state.config.assistant,
            # Reading a live value is not a write, so Viewer may do it
            # — but only when the server was started with the flag.
            "dynamicPerspectives": state.config.dynamic_perspectives,
        },
    }


@router.get("/api/vendor/elk.bundled.js")
def elk_bundle() -> FileResponse:
    """Serve elkjs for views laid out with the ELK engine (PP-277).

    The one copy in the package, beside the headless renderer that
    also loads it: the SPA bundle leaves it out, and fetches it only
    when a view asks for ELK. Under ``/api`` so the Vite dev server's
    proxy reaches it too.
    """
    path = renderer_script().parent / "elk.bundled.js"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="elkjs is not built")
    return FileResponse(
        path,
        media_type="text/javascript",
        headers={"Cache-Control": "public, max-age=86400"},
    )
