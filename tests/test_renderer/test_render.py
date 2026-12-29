"""Headless SVG rendering (PP-93).

Rendering is the one command that needs Node, so the tests split in two:
everything that can be checked without it (error paths, the bundled
renderer being present, the CLI's view selection) always runs, and the
end-to-end renders skip when no ``node`` is available.
"""

from __future__ import annotations

import base64
import json
import re
from collections.abc import Callable
from pathlib import Path

import pytest
from click.testing import CliRunner

from c4studio.cli.main import cli
from c4studio.languages.structurizr.dsl import parse_dsl_file
from c4studio.models import View, Workspace
from c4studio.render import (
    LEGACY_NODE_ENV_VAR,
    NODE_ENV_VAR,
    RenderError,
    node_executable,
    render_view,
    renderer_script,
)

SAMPLES = Path(__file__).parent.parent.parent / "samples" / "structurizr"


def _node_available() -> bool:
    try:
        node_executable()
    except RenderError:
        return False
    return True


needs_node = pytest.mark.skipif(
    not _node_available(),
    reason=f"no node on PATH and {NODE_ENV_VAR} unset",
)


@pytest.fixture(scope="module")
def banking() -> Workspace:
    return parse_dsl_file(SAMPLES / "start-here/internet-banking/workspace.dsl")


def _height(svg: str) -> float:
    match = re.search(r'height="([\d.]+)"', svg)
    assert match is not None
    return float(match.group(1))


def _view(workspace: Workspace, key: str) -> View:
    return next(v for v in workspace.views if v.key == key)


class TestPerspectiveFlag:
    """`c4 render --perspective` (PP-178).

    The overlay the viewer has shown since PP-173, in the file that gets
    committed — so a security or ownership view can be an artefact rather
    than something you have to open the app to see.
    """

    LOGISTICS = SAMPLES / "features/full-dsl-tour/workspace.dsl"

    def test_an_unknown_name_is_refused_with_the_available_ones(self) -> None:
        """A name nothing carries would render a uniformly faded diagram.

        The viewer can afford that — its picker lists what exists. At the
        command line the same result is indistinguishable from a bug.
        """
        runner = CliRunner()
        result = runner.invoke(
            cli, ["render", str(self.LOGISTICS), "--perspective", "nope"]
        )
        assert result.exit_code != 0
        assert "No perspective named 'nope'" in result.output
        assert "capacity, reliability, security" in result.output

    def test_the_check_happens_before_node_is_needed(self) -> None:
        """So the refusal reads the same on a machine without Node."""
        runner = CliRunner()
        result = runner.invoke(
            cli, ["render", str(self.LOGISTICS), "--perspective", "nope"]
        )
        assert "Node" not in result.output

    @needs_node
    def test_the_diagram_is_repainted_for_the_perspective(self) -> None:
        workspace = parse_dsl_file(self.LOGISTICS)
        view = _view(workspace, "PlatformContainers")
        plain = render_view(workspace, view)
        shown = render_view(workspace, view, perspective="security")

        # The value badge, which only the overlay draws.
        assert ">security</text>" in shown
        assert ">security</text>" not in plain
        # Everything without it fades; `opacity` is what the emitter
        # already honours, so the overlay needs no notion of its own.
        assert 'opacity="0.1"' in shown
        assert 'opacity="0.1"' not in plain

    @needs_node
    def test_a_relationship_label_carries_its_perspective_value(self) -> None:
        """As the canvas's `.edge-label__perspective` pill does (PP-272).

        Every `Firewall` value in this sample is on a relationship, so the
        badges can only have come from the lines.
        """
        workspace = parse_dsl_file(SAMPLES / "features/network-security/workspace.dsl")
        view = _view(workspace, "ProductionNetwork")
        plain = render_view(workspace, view)
        shown = render_view(workspace, view, perspective="Firewall")

        assert ">allow</text>" in shown
        assert ">deny</text>" in shown
        assert ">allow</text>" not in plain
        # Drawn inside the label it belongs to, in the canvas's accent.
        label = next(
            part.split("</g>")[0]
            for part in shown.split('class="c4-edge-label"')[1:]
            if ">allow</text>" in part.split("</g>")[0]
        )
        assert 'fill="#e8f1fb"' in label
        assert 'fill="#1976d2"' in label

    @needs_node
    def test_the_legend_lists_the_perspective_not_the_styles(self) -> None:
        workspace = parse_dsl_file(self.LOGISTICS)
        view = _view(workspace, "PlatformContainers")
        shown = render_view(workspace, view, perspective="security")
        assert ">Not in security</text>" in shown
        # A style row here would explain a colour the diagram is no longer
        # painted with.
        assert ">Message Bus</text>" not in shown

    @needs_node
    def test_without_the_flag_nothing_changes(self) -> None:
        workspace = parse_dsl_file(self.LOGISTICS)
        view = _view(workspace, "PlatformContainers")
        assert render_view(workspace, view) == render_view(
            workspace, view, perspective=None
        )


class TestWithoutNode:
    def test_the_bundled_renderer_ships_with_the_package(self) -> None:
        """The wheel must carry it; a stale checkout is the usual cause."""
        script = renderer_script()
        assert script.exists(), f"{script} missing — run npm run build"
        assert script.read_text(encoding="utf-8").lstrip().startswith("//")

    def test_missing_node_is_an_actionable_error(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv(NODE_ENV_VAR, raising=False)
        monkeypatch.delenv(LEGACY_NODE_ENV_VAR, raising=False)
        monkeypatch.setattr("c4studio.render.shutil.which", lambda _: None)
        with pytest.raises(RenderError) as excinfo:
            node_executable()
        message = str(excinfo.value)
        assert "Node.js" in message
        assert NODE_ENV_VAR in message
        # It must also say what still works, so nobody thinks the tool broke.
        assert "generate" in message

    def test_configured_node_must_exist(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        monkeypatch.setenv(NODE_ENV_VAR, str(tmp_path / "nope"))
        with pytest.raises(RenderError, match="does not exist"):
            node_executable()

    def test_the_pre_rename_variable_still_works(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        """PYSTRUCTURIZR_NODE usually lives in CI config (PP-106)."""
        monkeypatch.delenv(NODE_ENV_VAR, raising=False)
        monkeypatch.setenv(LEGACY_NODE_ENV_VAR, str(tmp_path / "nope"))
        with pytest.raises(RenderError, match="does not exist"):
            node_executable()

    def test_the_current_variable_wins_over_the_legacy_one(
        self, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
    ) -> None:
        node = tmp_path / "node"
        node.write_text("")
        monkeypatch.setenv(NODE_ENV_VAR, str(node))
        monkeypatch.setenv(LEGACY_NODE_ENV_VAR, str(tmp_path / "nope"))
        assert node_executable() == str(node)

    def test_unknown_view_is_rejected_before_node_is_needed(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        monkeypatch.delenv(NODE_ENV_VAR, raising=False)
        monkeypatch.delenv(LEGACY_NODE_ENV_VAR, raising=False)
        monkeypatch.setattr("c4studio.render.shutil.which", lambda _: None)
        result = CliRunner().invoke(
            cli,
            [
                "render",
                str(SAMPLES / "start-here/internet-banking/workspace.dsl"),
                "-v",
                "Nope",
            ],
        )
        assert result.exit_code != 0
        assert "not found or not renderable" in result.output
        assert "SystemContext" in result.output


@needs_node
class TestRendering:
    def test_renders_a_standalone_svg(self, banking: Workspace) -> None:
        svg = render_view(banking, _view(banking, "Containers"))
        assert svg.startswith("<svg xmlns=")
        assert svg.rstrip().endswith("</svg>")
        assert "<title>" in svg

    def test_no_external_references(self, banking: Workspace) -> None:
        """A file that phones home renders differently offline."""
        svg = render_view(banking, _view(banking, "Containers"))
        # Images are allowed, but only as embedded data: URIs (PP-94).
        assert 'href="http' not in svg
        assert "@import" not in svg
        assert "<link" not in svg
        # The only URL allowed is the SVG namespace itself.
        urls = re.findall(r"https?://[^\s\"']+", svg)
        assert urls == ["http://www.w3.org/2000/svg"]

    def test_deterministic(self, banking: Workspace) -> None:
        """Committed diagrams must not churn between runs."""
        view = _view(banking, "Containers")
        assert render_view(banking, view) == render_view(banking, view)

    def test_every_element_reaches_the_output(self, banking: Workspace) -> None:
        view = _view(banking, "Containers")
        svg = render_view(banking, view)
        for name in (
            "Web Application",
            "API Gateway",
            "Accounts Database",
            "Personal Banking Customer",
        ):
            assert name.split()[0] in svg, name

    def test_boundary_and_metadata_are_drawn(self, banking: Workspace) -> None:
        svg = render_view(banking, _view(banking, "Containers"))
        assert "stroke-dasharray" in svg  # the boundary
        assert "[Software System]" in svg  # its type caption
        assert "[Container: Kong]" in svg  # an element's metadata line

    def test_suppressed_metadata_is_not_drawn(self, tmp_path: Path) -> None:
        source = tmp_path / "ws.dsl"
        source.write_text(
            """
            workspace "W" {
                model {
                    u = person "User"
                    s = softwareSystem "S" {
                        db = container "DB" "Storage" "PostgreSQL" {
                            tags "Datastore"
                        }
                    }
                    u -> db "Uses"
                }
                views {
                    container s "cont" { include * }
                    styles {
                        element "Datastore" { metadata false }
                    }
                }
            }
            """,
            encoding="utf-8",
        )
        workspace = parse_dsl_file(source)
        svg = render_view(workspace, _view(workspace, "cont"))
        assert "[Container: PostgreSQL]" not in svg
        assert "DB" in svg

    def test_theme_icons_are_embedded(
        self, tmp_path: Path, serve: Callable[[Path], str]
    ) -> None:
        """A themed element's logo travels inside the file (PP-94)."""
        icon = tmp_path / "lambda.png"
        icon.write_bytes(
            base64.b64decode(
                "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mP8z8"
                "BQDwAEhQGAhKmMIQAAAABJRU5ErkJggg=="
            )
        )
        theme = tmp_path / "theme.json"
        theme.write_text(
            json.dumps(
                {
                    "name": "Test",
                    "elements": [{"tag": "Serverless", "icon": "lambda.png"}],
                }
            ),
            encoding="utf-8",
        )
        source = tmp_path / "ws.dsl"
        source.write_text(
            f"""
            workspace "W" {{
                model {{
                    u = person "User"
                    s = softwareSystem "S" {{
                        fn = container "Function" {{
                            tags "Serverless"
                        }}
                    }}
                    u -> fn "Calls"
                }}
                views {{
                    container s "cont" {{ include * }}
                    theme "{serve(theme)}"
                }}
            }}
            """,
            encoding="utf-8",
        )
        workspace = parse_dsl_file(source)
        svg = render_view(workspace, _view(workspace, "cont"))
        assert "<image" in svg
        assert 'href="data:image/png;base64,' in svg
        # Still nothing to fetch at view time.
        assert 'href="file:' not in svg and 'href="http' not in svg

    def test_title_and_legend_can_be_switched_off(self, banking: Workspace) -> None:
        """The switches existed in the TS options but nothing reached them."""
        view = _view(banking, "Containers")
        full = render_view(banking, view)
        bare = render_view(banking, view, show_title=False, show_legend=False)
        assert "Internet Banking – Containers</text>" in full
        assert "Internet Banking – Containers</text>" not in bare
        # The document <title> is metadata, not ink: it stays either way.
        assert "<title>" in bare
        # Dropping both shrinks the canvas, since they extend it.
        assert _height(bare) < _height(full)

    def test_each_switch_acts_alone(self, banking: Workspace) -> None:
        view = _view(banking, "Containers")
        full = _height(render_view(banking, view))
        no_title = _height(render_view(banking, view, show_title=False))
        no_legend = _height(render_view(banking, view, show_legend=False))
        assert no_title < full
        assert no_legend < full
        assert no_legend < no_title  # the legend is the taller block

    @pytest.mark.parametrize(
        "key",
        ["Landscape", "OmsContext", "OmsContainers", "PlaceOrder", "OmsProduction"],
    )
    def test_every_view_type_renders(self, key: str) -> None:
        """Landscape, context, container, dynamic and deployment views."""
        workspace = parse_dsl_file(SAMPLES / "complete/hedge-fund" / "workspace.dsl")
        svg = render_view(workspace, _view(workspace, key))
        assert svg.startswith("<svg xmlns=")
        assert svg.count("<text") > 1

    def test_cli_writes_one_file_per_view(self, tmp_path: Path) -> None:
        result = CliRunner().invoke(
            cli,
            [
                "render",
                str(SAMPLES / "start-here/internet-banking/workspace.dsl"),
                "--output",
                str(tmp_path),
            ],
        )
        assert result.exit_code == 0, result.output
        written = sorted(p.name for p in tmp_path.glob("*.svg"))
        assert written == ["Containers.svg", "SystemContext.svg"]
        assert (tmp_path / "Containers.svg").read_text().startswith("<svg")

    def test_cli_flags_reach_the_renderer(self) -> None:
        runner = CliRunner()
        base = [
            "render",
            str(SAMPLES / "start-here/internet-banking/workspace.dsl"),
            "-v",
            "Containers",
        ]
        full = runner.invoke(cli, base)
        bare = runner.invoke(cli, [*base, "--no-title", "--no-legend"])
        assert full.exit_code == 0 and bare.exit_code == 0, bare.output
        assert _height(bare.output) < _height(full.output)

    def test_cli_prints_a_single_view_to_stdout(self) -> None:
        result = CliRunner().invoke(
            cli,
            [
                "render",
                str(SAMPLES / "start-here/internet-banking/workspace.dsl"),
                "-v",
                "SystemContext",
            ],
        )
        assert result.exit_code == 0, result.output
        assert result.output.startswith("<svg xmlns=")
