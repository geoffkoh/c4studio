"""Several views side by side in one drawing (PP-385)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest
from click.testing import CliRunner

from c4studio.cli.main import cli
from c4studio.graph.panels import panel_sets
from c4studio.languages.structurizr.dsl import parse_dsl_file
from c4studio.lint import lint
from c4studio.models import Workspace
from c4studio.publish import publish
from c4studio.render import Panel, render_panels, render_view

SAMPLE = Path(__file__).parents[2] / "samples/notation/workspace.dsl"


@pytest.fixture(scope="module")
def workspace() -> Workspace:
    return parse_dsl_file(SAMPLE)


def _size(svg: str) -> tuple[int, int]:
    match = re.search(r'width="(\d+)" height="(\d+)"', svg)
    assert match
    return int(match[1]), int(match[2])


def test_each_panel_is_the_view_as_it_is_drawn_alone(workspace: Workspace) -> None:
    [found] = panel_sets(workspace)
    alone = [render_view(workspace, view) for view in found.views]
    together = render_panels([Panel(workspace, view) for view in found.views])
    for svg in alone:
        body = svg.split('fill="#ffffff"/>', 1)[1].removesuffix("</svg>\n")
        assert body in together
    sizes = [_size(svg) for svg in alone]
    assert _size(together) == (sum(w for w, _ in sizes), max(h for _, h in sizes))


def test_a_definition_is_written_once(workspace: Workspace) -> None:
    [found] = panel_sets(workspace)
    ids = re.findall(
        r' id="([^"]+)"',
        render_panels([Panel(workspace, view) for view in found.views]),
    )
    assert ids and len(ids) == len(set(ids))


def test_panels_by_name_or_by_key(tmp_path: Path) -> None:
    def render(panels: str) -> str:
        args = ["render", str(SAMPLE), "--no-layout", "--panels", panels]
        result = CliRunner().invoke(cli, [*args, "-o", str(tmp_path)])
        assert result.exit_code == 0, result.output
        return result.output

    render("Transition")
    render("Today, Interim, Target")
    named, listed = tmp_path / "Transition.svg", tmp_path / "Today-Interim-Target.svg"
    assert named.read_text(encoding="utf-8") == listed.read_text(encoding="utf-8")
    assert "Payments hub: From July" in named.read_text(encoding="utf-8")


@pytest.mark.parametrize(
    ("args", "said"),
    [
        (["--panels", "Today,Nowhere"], "Nowhere"),
        (["--panels", " , "], "Available"),
        (["--panels", "Today", "--view", "Today"], "cannot be used together"),
    ],
)
def test_what_cannot_be_drawn_is_refused(args: list[str], said: str) -> None:
    result = CliRunner().invoke(cli, ["render", str(SAMPLE), *args])
    assert result.exit_code != 0 and said in result.output


def test_a_set_has_a_page_with_each_view_linked(
    workspace: Workspace, tmp_path: Path
) -> None:
    publish(workspace, tmp_path)
    page = (tmp_path / "panels/transition.html").read_text(encoding="utf-8")
    assert page.count('<div class="diagram"><svg') == 3
    assert '<a href="../views/interim.html">Payments hub: Both run' in page
    # The sample's portal lists it beside the views of its tab.
    beside = (tmp_path / "views/interim.html").read_text(encoding="utf-8")
    assert "../panels/transition.html" in beside


def test_a_key_that_is_no_view_is_reported(workspace: Workspace) -> None:
    properties = workspace.views.configuration.properties
    before = properties["c4studio.panels.Transition"]
    properties["c4studio.panels.Transition"] = "Today, Nowhere"
    try:
        found = [d.message for d in lint(workspace) if d.code == "invalid-notation"]
    finally:
        properties["c4studio.panels.Transition"] = before
    assert found == ["panels 'Transition': 'Nowhere' is not a view that can be drawn"]
