"""Fixtures shared across test modules."""

from __future__ import annotations

import importlib
import json
import pkgutil
import sys
from collections.abc import Mapping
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
