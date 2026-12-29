"""Shapes drawn by ``c4 render`` as the Studio's CSS draws them (PP-258).

The Studio is the reference: each ``.node--*`` rule in ``index.css`` has a
counterpart in ``svg.ts``. These check the part of each that a plain box
would not have, on the sample that draws every shape at once.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from c4studio.languages.structurizr.dsl import parse_dsl_file
from c4studio.models import Workspace
from c4studio.render import RenderError, node_executable, render_view

SAMPLES = Path(__file__).parent.parent.parent / "samples" / "structurizr"


def _node_available() -> bool:
    try:
        node_executable()
    except RenderError:
        return False
    return True


pytestmark = pytest.mark.skipif(not _node_available(), reason="no node")


@pytest.fixture(scope="module")
def svg() -> str:
    workspace: Workspace = parse_dsl_file(
        SAMPLES / "rendering-checks/shapes/workspace.dsl"
    )
    view = next(v for v in workspace.views if v.key == "Containers")
    return render_view(workspace, view, show_legend=False)


def test_the_document_is_a_whole_number_of_pixels(svg: str) -> None:
    """Boxes are drawn to fractions of a pixel; the document is not."""
    match = re.match(r'<svg [^>]*width="([^"]+)" height="([^"]+)"', svg)
    assert match is not None
    assert all(value.isdigit() for value in match.groups())


def test_a_pipe_lies_on_its_side(svg: str) -> None:
    """`border-radius: 18px / 50%`, where it used to be a cylinder."""
    # A person's body is `rx="18" ry="18"` too; a pipe's ends are half its
    # height tall.
    radii = re.findall(r'<rect [^>]*rx="18" ry="([\d.]+)"', svg)
    assert [ry for ry in radii if ry != "18"]


def test_a_browser_and_a_window_have_a_title_bar(svg: str) -> None:
    bars = re.findall(r'fill="#000000" fill-opacity="0.22"', svg)
    assert len(bars) == 2
    # Three dots each, and an address only in the browser's.
    assert len(re.findall(r'<circle [^>]*r="1.75"', svg)) == 6
    assert len(re.findall(r'<rect [^>]*height="6" rx="3"', svg)) == 1


def test_a_mobile_device_has_a_frame(svg: str) -> None:
    """Portrait and landscape: 7px sides, cut out of the box's outline."""
    frames = re.findall(r'fill-opacity="0.28" fill-rule="evenodd"', svg)
    assert len(frames) == 2


def test_a_folder_has_a_tab(svg: str) -> None:
    """The tab's outline: open at the bottom, two 6px top corners."""
    tabs = re.findall(
        r'<path d="M [^"Z]*A 6 6 0 0 1[^"Z]*A 6 6 0 0 1[^"Z]*" fill="none"', svg
    )
    assert len(tabs) == 1


def test_a_cylinder_has_the_studios_curve(svg: str) -> None:
    """`border-radius: 0 0 55px 55px / 0 0 14px 14px`, and its cap."""
    # Two cylinders (database and bucket), two bottom corners each.
    assert len(re.findall(r"A 55 14 0 0 1", svg)) == 4
    assert len(re.findall(r'<ellipse [^>]*ry="13"', svg)) == 2


def test_a_hexagon_is_cut_at_a_quarter(svg: str) -> None:
    """`clip-path: polygon(25% 0, 75% 0, …)`: a 200px box slants 50px."""
    points = re.findall(r'<polygon points="([^"]+)"', svg)
    hexagons = [p for p in points if len(p.split()) == 6]
    assert len(hexagons) == 1
    xs = [float(pair.split(",")[0]) for pair in hexagons[0].split()]
    assert xs[0] - min(xs) == pytest.approx(50)


def test_a_diamond_is_the_studios_rounded_box(svg: str) -> None:
    """The Studio has no diamond rule; its name ran off a diamond's points."""
    points = re.findall(r'<polygon points="([^"]+)"', svg)
    assert [p for p in points if len(p.split()) == 4] == []
    assert "Discount Rules" in svg
