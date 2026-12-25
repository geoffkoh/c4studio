"""FastAPI application factory and JSON API for the React web app.

The API is intentionally thin: it browses Structurizr sources under a root
directory, loads a selected workspace into :class:`AppState`, and serves
view metadata plus React Flow graph data. The routes are in
:mod:`c4studio.webapp.routes`. All mutable state lives on ``app.state``
(via dependency injection) so there are no module-level globals.
"""

from __future__ import annotations

import importlib.metadata
import importlib.resources
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from c4studio.sources import (
    load_workspace,
)
from c4studio.webapp.hosts import HostGuard, allowed_hosts
from c4studio.webapp.reload import apply_saved_layout, begin_watching
from c4studio.webapp.routes import app, assistant, files, layouts, source, style, views
from c4studio.webapp.state import AppConfig, AppState

#: In the order they are tried.
ROUTES = (app, assistant, files, source, style, views, layouts)


def create_app(
    root: Path,
    initial: Path | None = None,
    static_dir: Path | None = None,
    *,
    read_only: bool = False,
    assistant: bool = False,
    dynamic_perspectives: bool = False,
    hosts: frozenset[str] | None = None,
) -> FastAPI:
    """Build the FastAPI app serving the web backend.

    Args:
        root: Directory that sources are browsed and resolved within.
        initial: Optional source to load eagerly on startup.
        static_dir: Directory holding the built SPA. When ``None`` the
            packaged ``c4studio/webapp/static`` directory is used.
        read_only: Serve in Viewer mode — routes that write DSL refuse
            with 403. Keyword-only, so existing positional callers are
            unaffected.
        assistant: Enable ``POST /api/assistant``. Off by default: it is
            the one route that sends the workspace to an external API.
        dynamic_perspectives: Enable
            ``GET /api/perspectives/{name}/values``, which reads the URLs
            a workspace's perspectives declare. Off by default.
        hosts: The host names to answer to; any other is refused with 403.
            ``None`` answers to every name (see :func:`allowed_hosts`).

    Returns:
        A configured :class:`fastapi.FastAPI` instance.
    """
    root = root.resolve()
    app = FastAPI(title="c4studio webapp")
    if hosts is not None:
        app.add_middleware(HostGuard, allowed=hosts)
    state = AppState(
        root=root,
        config=AppConfig(
            read_only=read_only,
            assistant=assistant,
            dynamic_perspectives=dynamic_perspectives,
        ),
    )

    if initial is not None:
        initial = initial.resolve()
        state.workspace = load_workspace(initial)
        state.current_path = initial
        begin_watching(state, initial)
        apply_saved_layout(state)

    app.state.app_state = state
    for module in ROUTES:
        app.include_router(module.router)

    _mount_static(app, static_dir)
    return app


def _mount_static(app: FastAPI, static_dir: Path | None) -> None:
    """Mount the built SPA, or expose a hint if it is not built yet.

    Args:
        app: The application to mount static assets on.
        static_dir: Directory holding the built SPA. When ``None`` the
            packaged ``c4studio/webapp/static`` directory is used.
    """
    if static_dir is None:
        static_dir = Path(str(importlib.resources.files("c4studio.webapp") / "static"))
    if static_dir.is_dir():
        app.mount(
            "/",
            StaticFiles(directory=str(static_dir), html=True),
            name="spa",
        )
    else:

        @app.get("/")
        def spa_not_built() -> dict[str, str]:
            """Explain that the frontend bundle is missing."""
            return {"detail": "frontend not built - run npm run build in frontend/"}


def run_server(
    root: Path,
    initial: Path | None,
    host: str,
    port: int,
    *,
    read_only: bool = False,
    assistant: bool = False,
    dynamic_perspectives: bool = False,
) -> None:
    """Run the web backend with uvicorn.

    Args:
        root: Directory sources are browsed and resolved within.
        initial: Optional source to load eagerly on startup.
        host: Interface to bind to.
        port: TCP port to listen on.
        read_only: Serve in Viewer mode (see :func:`create_app`).
        dynamic_perspectives: Let the server read perspective URLs (see
            :func:`create_app`). Off by default.
        assistant: Enable the assistant route (see :func:`create_app`).
    """
    import uvicorn

    uvicorn.run(
        create_app(
            root,
            initial,
            read_only=read_only,
            assistant=assistant,
            dynamic_perspectives=dynamic_perspectives,
            hosts=allowed_hosts(host),
        ),
        host=host,
        port=port,
        log_level="info",
    )
