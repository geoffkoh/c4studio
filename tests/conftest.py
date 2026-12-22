"""Fixtures shared across test modules."""

from __future__ import annotations

import functools
import importlib
import json
import pkgutil
import sys
import threading
from collections.abc import Callable, Iterator, Mapping
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

import pytest

from c4studio.models import View, Workspace


def stub_render_view(
    workspace: Workspace,
    view: View,
    *,
    perspective: str | None = None,
    show_title: bool = True,
    links: Mapping[str, str] | None = None,
    **_: Any,
) -> str:
    """What a publish run asked the renderer for, as a stand-in for the
    drawing: the view, the perspective, whether to draw a title, and the
    links on its boxes."""
    asked = {
        "view": view.key,
        "perspective": perspective,
        "show_title": show_title,
        "links": dict(sorted((links or {}).items())),
    }
    return f"<svg data-stub='{json.dumps(asked, sort_keys=True)}'></svg>"


@pytest.fixture()
def stubbed_render(monkeypatch: pytest.MonkeyPatch) -> None:
    """Replace ``render_view`` wherever the publish code imported it, so a
    site can be published without Node.

    Every module of the package is imported first: some are imported
    lazily, and one not yet loaded would keep the real renderer.
    """
    import c4studio.publish

    for info in pkgutil.walk_packages(
        c4studio.publish.__path__, prefix="c4studio.publish."
    ):
        importlib.import_module(info.name)
    for name, module in list(sys.modules.items()):
        if name.split(".")[:2] == ["c4studio", "publish"] and hasattr(
            module, "render_view"
        ):
            monkeypatch.setattr(module, "render_view", stub_render_view)


class _QuietHandler(SimpleHTTPRequestHandler):
    """Serves a folder without logging every request to stderr."""

    def log_message(self, format: str, *args: object) -> None:  # noqa: A002
        return


@pytest.fixture()
def serve(tmp_path: Path) -> Iterator[Callable[[Path], str]]:
    """Serve ``tmp_path`` over HTTP on 127.0.0.1, for code that fetches.

    Theme and icon URLs are followed only over ``http`` and ``https``
    (PP-336), so a test that used to hand them a ``file://`` URL needs a
    real server. Local and offline: an ephemeral port on the loopback.

    Yields:
        A function giving the URL a file under ``tmp_path`` is served at.
    """
    handler = functools.partial(_QuietHandler, directory=str(tmp_path))
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    port = server.server_address[1]

    def url_for(path: Path) -> str:
        return f"http://127.0.0.1:{port}/{path.relative_to(tmp_path).as_posix()}"

    try:
        yield url_for
    finally:
        server.shutdown()
        server.server_close()
