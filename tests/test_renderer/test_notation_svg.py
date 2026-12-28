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


def _node(svg: str, element_id: str) -> str:
    """The markup of one box."""
    body = svg.split(f'<g class="c4-node" data-c4-id="{element_id}">', 1)[1]
    return body.split('<g class="c4-node"', 1)[0]


def test_badges_are_pills_on_the_top_edge() -> None:
    svg = _render("notation_v0.5.dsl", "Context")
    fraud = _node(svg, "fraud")
    assert "<title>OPN-002, OPN-007</title>" in fraud
    box = re.search(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)"', fraud)
    pills = re.findall(
        r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="14" rx="7"', fraud
    )
    assert box and len(pills) == 2
    left, top, width = map(float, box.groups())
    for x, y, w in ([float(v) for v in pill] for pill in pills):
        assert y == pytest.approx(top - 7, abs=0.02)  # astride the edge
        assert left < x and x + w < left + width


def test_three_badges_collapse_and_keep_the_whole_list() -> None:
    svg = _render("notation_v0.5.dsl", "Context")
    assert ">OPN-002 +2</text>" in _node(svg, "hub")
    assert "<title>OPN-002, ASM-008, RSK-011</title>" in _node(svg, "hub")


def test_a_lines_badge_follows_its_label() -> None:
    svg = _render("notation_v0.5.dsl", "Containers")
    label = svg.split(">Sends card payments</text>", 1)[1].split("</g></g>", 1)[0]
    assert ">RSK-011</text>" in label
