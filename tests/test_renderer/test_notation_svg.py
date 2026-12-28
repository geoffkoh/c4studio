"""What ``c4 render`` writes for the ``c4studio.*`` drawing keys (PP-362 on)."""

from __future__ import annotations

import re
from functools import cache
from pathlib import Path

import pytest

from c4studio.languages.structurizr.dsl import parse_dsl_file
from c4studio.render import RenderError, node_executable, render_view

SAMPLES = Path(__file__).parents[2] / "samples" / "structurizr"


def _node_available() -> bool:
    try:
        node_executable()
    except RenderError:
        return False
    return True


pytestmark = pytest.mark.skipif(not _node_available(), reason="no node")


@cache
def _render(sample: str, key: str) -> str:
    workspace = parse_dsl_file(SAMPLES / sample)
    view = next(v for v in workspace.views if v.key == key)
    return render_view(workspace, view)


def _line_from(svg: str, label: str) -> str:
    """The path of the line whose label says ``label``."""
    edge = re.search(
        rf'<g class="c4-edge-label" data-c4-id="([^"]+)">(?:(?!</g>).)*>{label}<', svg
    )
    assert edge, label
    line = re.search(
        rf'<g class="c4-edge" data-c4-id="{re.escape(edge[1])}"[^>]*>(<path[^>]*>)', svg
    )
    assert line, label
    return line[1]


def test_a_boundary_has_its_tint_outline_and_top_label() -> None:
    svg = _render("notation_v0.5.dsl", "Containers")
    hub = svg.split('<g class="c4-boundary" data-c4-id="hub">', 1)[1].split("</g>", 1)[
        0
    ]
    assert 'fill="#93abee" fill-opacity="0.16" stroke="#2443aa" stroke-width="4"' in hub
    assert ">Payments hub</text>" in hub
    assert ">[Software System] Accepts, checks and routes every payment.</text>" in hub


@pytest.mark.parametrize(
    ("label", "marker"),
    [
        ("Writes orders and fills to", "url(#arrow-filled-1f4e79-2)"),
        ("Rejects breaching orders back", "url(#arrow-open-2e86c1-2)"),
        (r"Sends the day's trades to", "url(#arrow-hollow-b9770e-2)"),
        ("Publishes every decision to", None),
        # No style names one: the head every line had before.
        ("Investigates breaks in", "url(#arrow-7d3c98)"),
    ],
)
def test_each_arrowhead_is_drawn_and_defined(label: str, marker: str | None) -> None:
    svg = _render("line_styles.dsl", "Containers")
    line = _line_from(svg, label)
    if marker is None:
        assert "marker-end" not in line
        return
    assert f'marker-end="{marker}"' in line
    assert svg.count(f'<marker id="{marker[5:-1]}"') == 1
