"""Choosing the auto-layout engine: dagre or ELK (PP-277).

``c4studio.layout.engine`` in a view's ``properties`` picks the engine for
that view, in the workspace's ``properties`` for every view; dagre is the
default. ``c4 render --layout-engine`` overrides both for one render.

elkjs is shipped once, beside the headless renderer, and loaded from there
on demand — by the renderer from disk, by the Studio from
``/api/vendor/elk.bundled.js``. The end-to-end tests run the real bundle.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner
from fastapi.testclient import TestClient

from c4studio.cli.main import cli
from c4studio.graph.view_graph import (
    LAYOUT_ENGINE_PROPERTY,
    declared_layout_engine,
    layout_engine,
)
from c4studio.lint import InvalidLayoutEngine
from c4studio.models import View, Workspace
from c4studio.parser.dsl import parse_dsl
from c4studio.render import RenderError, node_executable, renderer_script
from c4studio.webapp.graph import react_flow_graph
from c4studio.webapp.server import create_app

DSL = """
workspace "W" {{
    {workspace_properties}
    model {{
        u = person "User"
        s = softwareSystem "S" {{
            properties {{
                "c4studio.autolayout" "lr"
            }}
            web = container "Web"
            api = container "API"
            db = container "Database"
        }}
        u -> web "Uses"
        web -> api "Calls the API"
        api -> db "Reads and writes"
    }}
    views {{
        container s "cont" {{
            include *
            autoLayout tb
            {view_properties}
        }}
        systemContext s "ctx" {{
            include *
        }}
        filtered "ctx" include "Element" "ctxFiltered"
    }}
}}
"""


def _workspace(
    workspace_engine: str | None = None, view_engine: str | None = None
) -> Workspace:
    def block(value: str | None) -> str:
        if value is None:
            return ""
        return f'properties {{\n "{LAYOUT_ENGINE_PROPERTY}" "{value}"\n }}'

    return parse_dsl(
        DSL.format(
            workspace_properties=block(workspace_engine),
            view_properties=block(view_engine),
        )
    )


def _view(workspace: Workspace, key: str) -> View:
    return next(v for v in workspace.views if v.key == key)


class TestResolution:
    def test_dagre_when_nothing_declares_an_engine(self) -> None:
        ws = _workspace()
        assert declared_layout_engine(ws, _view(ws, "cont")) is None
        assert layout_engine(ws, _view(ws, "cont")) == "dagre"

    def test_a_view_property_chooses_for_that_view_only(self) -> None:
        ws = _workspace(view_engine="elk")
        assert layout_engine(ws, _view(ws, "cont")) == "elk"
        assert layout_engine(ws, _view(ws, "ctx")) == "dagre"

    def test_a_workspace_property_chooses_for_every_view(self) -> None:
        ws = _workspace(workspace_engine="elk")
        assert layout_engine(ws, _view(ws, "cont")) == "elk"
        assert layout_engine(ws, _view(ws, "ctx")) == "elk"

    def test_the_view_wins_over_the_workspace(self) -> None:
        ws = _workspace(workspace_engine="elk", view_engine="dagre")
        assert declared_layout_engine(ws, _view(ws, "cont")) == ("view", "dagre")
        assert layout_engine(ws, _view(ws, "cont")) == "dagre"
        assert layout_engine(ws, _view(ws, "ctx")) == "elk"

    def test_values_are_case_and_space_insensitive(self) -> None:
        ws = _workspace(view_engine=" ELK ")
        assert layout_engine(ws, _view(ws, "cont")) == "elk"

    def test_an_unknown_engine_falls_back_to_dagre(self) -> None:
        ws = _workspace(view_engine="elkk")
        assert layout_engine(ws, _view(ws, "cont")) == "dagre"

    def test_a_filtered_view_inherits_its_base_views_engine(self) -> None:
        ws = _workspace()
        _view(ws, "ctx").properties[LAYOUT_ENGINE_PROPERTY] = "elk"
        assert layout_engine(ws, _view(ws, "ctxFiltered")) == "elk"


class TestPayload:
    def test_the_engine_travels_in_the_graph_payload(self) -> None:
        ws = _workspace(view_engine="elk")
        payload: dict[str, Any] = dict(react_flow_graph(ws, _view(ws, "cont")))
        assert payload["layoutEngine"] == "elk"

    def test_the_default_is_sent_too(self) -> None:
        ws = _workspace()
        payload: dict[str, Any] = dict(react_flow_graph(ws, _view(ws, "cont")))
        assert payload["layoutEngine"] == "dagre"


class TestLint:
    def test_valid_values_are_quiet(self) -> None:
        ws = _workspace(workspace_engine="ELK", view_engine="dagre")
        assert list(InvalidLayoutEngine().check(ws)) == []

    def test_a_typo_is_reported_where_it_was_made(self) -> None:
        ws = _workspace(workspace_engine="dagger", view_engine="elkk")
        messages = [message for _, message in InvalidLayoutEngine().check(ws)]
        assert len(messages) == 2
        assert messages[0].startswith("workspace:")
        assert "'dagger'" in messages[0]
        assert messages[1].startswith("view 'cont':")
        assert "'elkk'" in messages[1]


class TestPackaging:
    def test_elkjs_ships_beside_the_renderer_with_its_licence(self) -> None:
        here = renderer_script().parent
        assert (here / "elk.bundled.js").is_file()
        assert "Eclipse Public License" in (here / "elkjs-LICENSE.md").read_text(
            encoding="utf-8"
        )

    def test_neither_bundle_carries_its_own_copy(self) -> None:
        """One copy in the wheel: the renderer and the SPA load it."""
        assert "org.eclipse.elk" not in renderer_script().read_text(encoding="utf-8")
        static = renderer_script().parent.parent / "webapp" / "static" / "assets"
        for bundle in static.glob("*.js"):
            assert "org.eclipse.elk" not in bundle.read_text(encoding="utf-8")


class TestServer:
    def test_the_studio_is_served_elkjs(self, tmp_path: Path) -> None:
        source = tmp_path / "ws.dsl"
        source.write_text(DSL.format(workspace_properties="", view_properties=""))
        client = TestClient(create_app(tmp_path, initial=source))
        response = client.get("/api/vendor/elk.bundled.js")
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/javascript")
        assert (
            response.content
            == (renderer_script().parent / "elk.bundled.js").read_bytes()
        )


def _node_available() -> bool:
    try:
        node_executable()
    except RenderError:
        return False
    return True


needs_node = pytest.mark.skipif(not _node_available(), reason="no node")


def _run_renderer(
    script: Path, payload: dict[str, Any]
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [node_executable(), str(script), "--no-title", "--no-legend"],
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=60,
        check=True,
    )


@needs_node
class TestRender:
    def _payload(self, engine: str) -> dict[str, Any]:
        ws = _workspace()
        payload: dict[str, Any] = dict(react_flow_graph(ws, _view(ws, "cont")))
        payload["layoutEngine"] = engine
        return payload

    def test_elk_lays_the_view_out_differently(self) -> None:
        dagre = _run_renderer(renderer_script(), self._payload("dagre"))
        elk = _run_renderer(renderer_script(), self._payload("elk"))
        assert "<svg" in elk.stdout
        assert elk.stdout != dagre.stdout
        # ELK ran: no fallback, even with a per-boundary direction hint
        # (the system's `c4studio.autolayout "lr"`) in play.
        assert "using dagre" not in elk.stderr
        for label in ("Web", "API", "Database", "Calls the API"):
            assert label in elk.stdout

    def test_without_elkjs_the_renderer_falls_back_to_dagre(
        self, tmp_path: Path
    ) -> None:
        """A renderer with no elk.bundled.js beside it still draws."""
        lonely = tmp_path / "diagram-render.mjs"
        shutil.copy(renderer_script(), lonely)
        elk = _run_renderer(lonely, self._payload("elk"))
        dagre = _run_renderer(renderer_script(), self._payload("dagre"))
        assert "using dagre" in elk.stderr
        assert elk.stdout == dagre.stdout

    def test_the_cli_option_overrides_the_property(self, tmp_path: Path) -> None:
        source = tmp_path / "ws.dsl"
        source.write_text(DSL.format(workspace_properties="", view_properties=""))
        runner = CliRunner()

        def render(*extra: str) -> str:
            result = runner.invoke(
                cli, ["render", str(source), "--view", "cont", "--no-layout", *extra]
            )
            assert result.exit_code == 0, result.output
            return result.output

        default = render()
        assert render("--layout-engine", "dagre") == default
        assert render("--layout-engine", "ELK") != default

    def test_the_cli_rejects_an_unknown_engine(self, tmp_path: Path) -> None:
        source = tmp_path / "ws.dsl"
        source.write_text(DSL.format(workspace_properties="", view_properties=""))
        result = CliRunner().invoke(
            cli, ["render", str(source), "--layout-engine", "graphviz"]
        )
        assert result.exit_code != 0
        assert "graphviz" in result.output
