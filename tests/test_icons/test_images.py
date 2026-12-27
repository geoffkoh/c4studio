"""Theme icons embedded as data: URIs for headless rendering (PP-94).

Everything here fetches from a local HTTP server (the `serve` fixture),
so the suite stays offline; the fetch path is the one real icons take.
"""

from __future__ import annotations

import base64
from collections.abc import Callable
from pathlib import Path
from typing import Any
from urllib.request import urlopen

import pytest

from c4studio.icons import images as icons
from c4studio.icons.images import MAX_ICON_BYTES, data_uri, inline_icons

# A one-pixel PNG, small enough to inline in the test.
PNG_BYTES = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
)


@pytest.fixture(autouse=True)
def _clear_cache() -> None:
    """The fetch cache is per process; tests must not share entries."""
    data_uri.cache_clear()


def _icon_file(
    serve: Callable[[Path], str], tmp_path: Path, name: str = "logo.png"
) -> str:
    path = tmp_path / name
    path.write_bytes(PNG_BYTES)
    return serve(path)


def _payload(*urls: str) -> dict[str, Any]:
    return {
        "nodes": [
            {"id": f"n{i}", "data": {"label": f"N{i}", "kind": "container", "icon": u}}
            for i, u in enumerate(urls)
        ],
        "edges": [],
    }


class TestDataUri:
    def test_embeds_an_image(
        self, tmp_path: Path, serve: Callable[[Path], str]
    ) -> None:
        uri = data_uri(_icon_file(serve, tmp_path))
        assert uri is not None
        assert uri.startswith("data:image/png;base64,")
        assert base64.b64decode(uri.split(",", 1)[1]) == PNG_BYTES

    def test_passes_through_an_existing_data_uri(self) -> None:
        original = "data:image/svg+xml;base64,PHN2Zy8+"
        assert data_uri(original) == original

    def test_unreachable_icon_is_skipped(
        self, tmp_path: Path, serve: Callable[[Path], str]
    ) -> None:
        assert data_uri(serve(tmp_path / "missing.png")) is None

    def test_non_image_is_skipped(
        self, tmp_path: Path, serve: Callable[[Path], str]
    ) -> None:
        """An error page served as HTML must not be base64'd into a node."""
        path = tmp_path / "oops.html"
        path.write_text("<html>404</html>", encoding="utf-8")
        assert data_uri(serve(path)) is None

    def test_oversized_icon_is_skipped(
        self, tmp_path: Path, serve: Callable[[Path], str]
    ) -> None:
        path = tmp_path / "huge.png"
        path.write_bytes(b"\x89PNG" + b"\0" * (MAX_ICON_BYTES + 10))
        assert data_uri(serve(path)) is None

    def test_fetched_once_per_url(
        self,
        tmp_path: Path,
        serve: Callable[[Path], str],
        monkeypatch: pytest.MonkeyPatch,
    ) -> None:
        """Twenty instances of one service must not mean twenty fetches."""
        url = _icon_file(serve, tmp_path)
        calls: list[str] = []
        real = urlopen

        def counting(request: Any, *args: Any, **kwargs: Any) -> Any:
            calls.append(str(request))
            return real(request, *args, **kwargs)

        monkeypatch.setattr(icons, "urlopen", counting)
        payload = _payload(*[url] * 20)
        assert inline_icons(payload) == 20
        assert len(calls) == 1


class TestInlineIcons:
    def test_replaces_urls_in_place(
        self, tmp_path: Path, serve: Callable[[Path], str]
    ) -> None:
        payload = _payload(_icon_file(serve, tmp_path))
        assert inline_icons(payload) == 1
        assert payload["nodes"][0]["data"]["icon"].startswith("data:image/png")

    def test_drops_icons_that_cannot_be_fetched(
        self, tmp_path: Path, serve: Callable[[Path], str]
    ) -> None:
        """The diagram still renders; it just has no logo on that node."""
        payload = _payload(serve(tmp_path / "gone.png"))
        assert inline_icons(payload) == 0
        assert "icon" not in payload["nodes"][0]["data"]

    def test_nodes_without_icons_are_untouched(self) -> None:
        payload: dict[str, Any] = {
            "nodes": [{"id": "a", "data": {"label": "A", "kind": "system"}}],
            "edges": [],
        }
        assert inline_icons(payload) == 0
        assert payload["nodes"][0]["data"] == {"label": "A", "kind": "system"}

    def test_a_failing_icon_does_not_stop_the_others(
        self, tmp_path: Path, serve: Callable[[Path], str]
    ) -> None:
        payload = _payload(
            serve(tmp_path / "gone.png"),
            _icon_file(serve, tmp_path, "good.png"),
        )
        assert inline_icons(payload) == 1
        assert "icon" not in payload["nodes"][0]["data"]
        assert payload["nodes"][1]["data"]["icon"].startswith("data:")


_SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"{root}>{body}</svg>'


@pytest.mark.parametrize(
    ("root", "body", "tinted"),
    [
        # Tabler, Lucide, Feather: the root says no fill, strokes follow.
        (' fill="none" stroke="currentColor"', '<path d="M4 4h16"/>', True),
        # Phosphor, Heroicons solid: the root fills in currentColor.
        (' fill="currentColor"', '<path d="M4 4h16v4z"/>', True),
        # Every shape says its own fill.
        ("", '<path fill="currentColor" d="M4 4h16v4z"/>', True),
        (
            "",
            '<rect style="fill:none;stroke:currentColor" width="4" height="4"/>',
            True,
        ),
        # A shape with no fill anywhere is painted black, whatever else
        # says currentColor (PP-251).
        ("", '<path stroke="currentColor" d="M4 4h16"/><circle r="2"/>', False),
        (' stroke="currentColor"', '<path d="M4 4h16v4z"/>', False),
        # Anything but currentColor is a colour of its own.
        (' fill="none" stroke="#000"', '<path d="M4 4h16"/>', False),
        # No paint at all is black, not currentColor.
        ("", '<path d="M4 4h16v4z"/>', False),
    ],
    ids=[
        "root-none-stroke",
        "root-fill",
        "own-fill",
        "own-style",
        "unfilled-circle",
        "stroke-only-root",
        "black-stroke",
        "no-paint",
    ],
)
def test_only_a_wholly_current_color_svg_is_tinted(
    tmp_path: Path, root: str, body: str, tinted: bool
) -> None:
    svg = _SVG.format(root=root, body=body)
    uri = "data:image/svg+xml;base64," + base64.b64encode(svg.encode()).decode()
    assert icons.paints_in_current_color(uri) is tinted
    file = tmp_path / "icon.svg"
    file.write_text(svg, encoding="utf-8")
    assert icons.file_paints_in_current_color(file) is tinted


class TestOnlyWebUrls:
    """Only ``http`` and ``https`` are followed (PP-336).

    urllib opens ``file://`` too, and a workspace is a file like any other:
    rendering or publishing someone else's must not embed this machine's
    files in the result.
    """

    def test_a_file_url_is_not_read(self, tmp_path: Path) -> None:
        path = tmp_path / "private.png"
        path.write_bytes(PNG_BYTES)
        assert data_uri(path.as_uri()) is None

    def test_other_schemes_are_not_followed(self) -> None:
        assert data_uri("ftp://example.com/logo.png") is None

    def test_a_file_url_never_reaches_urlopen(
        self, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        calls: list[str] = []
        monkeypatch.setattr(icons, "urlopen", lambda url, **_: calls.append(url))
        data_uri((tmp_path / "x.png").as_uri())
        assert calls == []
