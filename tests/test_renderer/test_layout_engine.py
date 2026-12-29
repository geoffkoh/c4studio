"""Choosing the auto-layout engine: dagre or ELK (PP-277).

``c4studio.layout.engine`` in a view's ``properties`` picks the engine for
that view, in the workspace's ``properties`` for every view; dagre is the
default. ``c4 render --layout-engine`` overrides both for one render.

elkjs is shipped once, beside the headless renderer, and loaded from there
on demand — by the renderer from disk, by the Studio from
``/api/vendor/elk.bundled.js``. The end-to-end tests run the real bundle.

ELK's lines come with its boxes (PP-278): its orthogonal routes and label
places, kept in the sidecar's ``routing`` section as mode ``"elk"`` beside
hand-made ``"orthogonal"`` routes.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner
from fastapi.testclient import TestClient

from c4studio.cli.main import cli
from c4studio.graph.react_flow import react_flow_graph
from c4studio.graph.view_graph import (
    LAYOUT_ENGINE_PROPERTY,
    declared_layout_engine,
    layout_engine,
)
from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.layout_sidecar import read_routing
from c4studio.lint.rules import InvalidLayoutEngine
from c4studio.models import View, Workspace
from c4studio.render import (
    RenderError,
    node_executable,
    render_view,
    renderer_script,
)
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
    def test_elk_when_nothing_declares_an_engine(self) -> None:
        """The default since PP-305; dagre before."""
        ws = _workspace()
        assert declared_layout_engine(ws, _view(ws, "cont")) is None
        assert layout_engine(ws, _view(ws, "cont")) == "elk"

    def test_a_view_property_chooses_for_that_view_only(self) -> None:
        ws = _workspace(view_engine="dagre")
        assert layout_engine(ws, _view(ws, "cont")) == "dagre"
        assert layout_engine(ws, _view(ws, "ctx")) == "elk"

    def test_a_workspace_can_keep_dagre(self) -> None:
        ws = _workspace(workspace_engine="dagre")
        assert layout_engine(ws, _view(ws, "cont")) == "dagre"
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

    def test_an_unknown_engine_falls_back_to_the_default(self) -> None:
        ws = _workspace(view_engine="dagger")
        assert layout_engine(ws, _view(ws, "cont")) == "elk"

    def test_a_filtered_view_inherits_its_base_views_engine(self) -> None:
        ws = _workspace()
        _view(ws, "ctx").properties[LAYOUT_ENGINE_PROPERTY] = "dagre"
        assert layout_engine(ws, _view(ws, "ctxFiltered")) == "dagre"


class TestPayload:
    def test_the_engine_travels_in_the_graph_payload(self) -> None:
        ws = _workspace(view_engine="elk")
        payload: dict[str, Any] = dict(react_flow_graph(ws, _view(ws, "cont")))
        assert payload["layoutEngine"] == "elk"

    def test_the_default_is_sent_too(self) -> None:
        ws = _workspace()
        payload: dict[str, Any] = dict(react_flow_graph(ws, _view(ws, "cont")))
        assert payload["layoutEngine"] == "elk"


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
    def test_an_elk_route_is_saved_and_served_back(self, tmp_path: Path) -> None:
        """Mode ``elk`` survives a save, a reload and a graph request."""
        source = tmp_path / "ws.dsl"
        source.write_text(DSL.format(workspace_properties="", view_properties=""))
        client = TestClient(create_app(tmp_path, initial=source))
        graph = client.get("/api/views/cont/graph").json()
        elk_edge, hand_edge = (edge["id"] for edge in graph["edges"][:2])
        positions = {node["id"]: [0, 0] for node in graph["nodes"]}
        response = client.post(
            "/api/views/cont/layout",
            json={
                "positions": positions,
                "waypoints": {elk_edge: [[10, 20], [10, 80]], hand_edge: [[5, 5]]},
                "labels": {elk_edge: [-30, 4]},
                "routing": {elk_edge: "elk", hand_edge: "orthogonal"},
            },
        )
        assert response.status_code == 200
        assert read_routing(source) == {
            "cont": {elk_edge: "elk", hand_edge: "orthogonal"}
        }
        served = {
            edge["id"]: edge
            for edge in client.get("/api/views/cont/graph").json()["edges"]
        }
        assert served[elk_edge]["routing"] == "elk"
        assert served[elk_edge]["waypoints"] == [[10, 20], [10, 80]]
        assert served[elk_edge]["labelOffset"] == [-30, 4]
        assert served[hand_edge]["routing"] == "orthogonal"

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
        assert render("--layout-engine", "ELK") == default
        assert render("--layout-engine", "dagre") != default

    def test_the_cli_rejects_an_unknown_engine(self, tmp_path: Path) -> None:
        source = tmp_path / "ws.dsl"
        source.write_text(DSL.format(workspace_properties="", view_properties=""))
        result = CliRunner().invoke(
            cli, ["render", str(source), "--layout-engine", "graphviz"]
        )
        assert result.exit_code != 0
        assert "graphviz" in result.output


#: A relationship line in the renderer's output: the only paths with an arrow.
_LINE = re.compile(r'<path d="([^"]*)"[^>]*marker-end=')


def _lines(svg: str) -> list[str]:
    return _LINE.findall(svg)


def _is_orthogonal(path: str) -> bool:
    """Only straight runs, each one horizontal or vertical."""
    if re.search(r"[A-KN-Za-km-z]", path):
        return False
    numbers = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", path)]
    points = list(zip(numbers[::2], numbers[1::2], strict=True))
    return all(
        abs(ax - bx) < 0.01 or abs(ay - by) < 0.01
        for (ax, ay), (bx, by) in zip(points, points[1:], strict=False)
    )


@needs_node
class TestRoutes:
    """ELK's lines and label places come with its boxes (PP-278)."""

    def _payload(self, engine: str) -> dict[str, Any]:
        ws = _workspace()
        payload: dict[str, Any] = dict(react_flow_graph(ws, _view(ws, "cont")))
        payload["layoutEngine"] = engine
        return payload

    def test_a_fresh_elk_layout_draws_elks_routes(self) -> None:
        """In the Bezier style, dagre's lines curve and ELK's do not.

        Except a line into a boundary with its own direction (the system's
        ``c4studio.autolayout "lr"``): ELK draws that one to the boundary,
        which stops short of the element, so it keeps the automatic line.
        """
        elk = _lines(_run_renderer(renderer_script(), self._payload("elk")).stdout)
        dagre = _lines(_run_renderer(renderer_script(), self._payload("dagre")).stdout)
        assert len(elk) == len(dagre) == 3
        # Payload order: user -> web (into the boundary), web -> api, api -> db.
        assert [_is_orthogonal(line) for line in elk] == [False, True, True], elk
        assert not any(_is_orthogonal(line) for line in dagre), dagre

    def test_labels_sit_where_elk_put_them(self) -> None:
        """Beside the line, in the room ELK left, rather than across it."""

        def label_plate(svg: str, text: str) -> tuple[float, float, float]:
            before = svg[: svg.index(f">{text}</text>")]
            rect = re.findall(
                r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)"', before
            )[-1]
            x, y, width = (float(v) for v in rect)
            return x, y, width

        def points(line: str) -> list[tuple[float, float]]:
            numbers = [float(n) for n in re.findall(r"-?\d+(?:\.\d+)?", line)]
            return list(zip(numbers[::2], numbers[1::2], strict=True))

        elk = _run_renderer(renderer_script(), self._payload("elk")).stdout
        x, top, width = label_plate(elk, "Calls the API")
        route = points(_lines(elk)[1])  # web -> api: one horizontal run
        assert len({y for _, y in route}) == 1
        line_y = route[0][1]
        xs = [px for px, _ in route]
        assert top >= line_y, "the plate should clear the line, not straddle it"
        assert top - line_y < 16, "and stay beside it"
        assert min(xs) <= x and x + width <= max(xs), "along its own line"

        dagre = _run_renderer(renderer_script(), self._payload("dagre")).stdout
        _, dagre_top, _ = label_plate(dagre, "Calls the API")
        dagre_y = points(_lines(dagre)[1])[0][1]
        assert dagre_top < dagre_y < dagre_top + 16, "dagre centres it on the line"

    def test_a_saved_elk_route_is_drawn_through_its_corners(self) -> None:
        """``c4 render`` over a sidecar draws the route the Studio saved."""
        payload = self._payload("dagre")
        for i, node in enumerate(n for n in payload["nodes"] if not n.get("parentId")):
            node["position"] = {"x": i * 400, "y": i * 300}
        for i, node in enumerate(n for n in payload["nodes"] if n.get("parentId")):
            node["position"] = {"x": 40 + i * 400, "y": 400 + i * 300}
        edge = payload["edges"][1]
        edge["waypoints"] = [[333, 777], [999, 777]]
        edge["routing"] = "elk"
        lines = _lines(_run_renderer(renderer_script(), payload).stdout)
        routed = [line for line in lines if "333 777" in line or "333,777" in line]
        assert len(routed) == 1
        assert _is_orthogonal(routed[0])
        assert "999" in routed[0]


def _places(body: str, engine: str) -> dict[str, tuple[float, float]]:
    """The centre of each box, by name, in a view of the whole ``body``."""
    workspace = parse_dsl(f"""
workspace {{
    model {{
        {body}
    }}
    views {{
        systemLandscape V {{
            include *
            autoLayout lr
        }}
    }}
}}
""")
    svg = render_view(workspace, workspace.views[0], layout_engine=engine)
    found = re.findall(
        r'<text x="([-\d.]+)" y="([-\d.]+)"[^>]*font-size="13"[^>]*>([^<]+)<', svg
    )
    return {name: (float(x), float(y)) for x, y, name in found}


def _systems(count: int, prefix: str = "S") -> str:
    return "\n".join(f'softwareSystem "{prefix}{i}"' for i in range(count))


@needs_node
@pytest.mark.parametrize("engine", ["dagre", "elk"])
class TestNothingJoined:
    """A view with no relationships is a grid, not one line (PP-409)."""

    def test_boxes_are_in_rows_in_the_order_written(self, engine: str) -> None:
        places = _places(_systems(9), engine)
        assert sorted(places, key=lambda n: places[n][::-1]) == [
            f"S{i}" for i in range(9)
        ]
        columns, rows = (len({at[axis] for at in places.values()}) for axis in (0, 1))
        assert columns > 1 and rows > 1 and columns * rows - 9 < columns

    def test_so_are_the_boxes_in_a_group(self, engine: str) -> None:
        body = f'group "G" {{\n{_systems(6)}\n}}\ngroup "H" {{\n{_systems(5, "T")}\n}}'
        places = _places(body, engine)
        for prefix in "ST":
            inside = [at for name, at in places.items() if name.startswith(prefix)]
            assert len({x for x, _ in inside}) > 1 and len({y for _, y in inside}) > 1

    def test_a_few_stay_a_line_the_way_the_view_goes(self, engine: str) -> None:
        places = _places(_systems(3), engine)
        assert len({y for _, y in places.values()}) == 3
        assert len({x for x, _ in places.values()}) == 1

    def test_one_relationship_is_an_order_to_show(self, engine: str) -> None:
        joined = _systems(5) + '\na = softwareSystem "A"\nb = softwareSystem "B"\n'
        places = _places(joined + 'a -> b "Calls"', engine)
        assert places["A"][0] < places["B"][0]
