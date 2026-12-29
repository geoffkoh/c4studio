"""Labels drawn by ``c4 render`` as the Studio draws them.

The Studio is the reference. Each test renders a PP-255 sample and checks
one label against what the canvas shows.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from c4studio.languages.structurizr.dsl import parse_dsl_file
from c4studio.render import RenderError, node_executable, render_view

SAMPLES = Path(__file__).parent.parent.parent / "samples" / "structurizr"


def _node_available() -> bool:
    try:
        node_executable()
    except RenderError:
        return False
    return True


pytestmark = pytest.mark.skipif(not _node_available(), reason="no node")


def _render(sample: str, key: str) -> str:
    workspace = parse_dsl_file(SAMPLES / sample)
    view = next(v for v in workspace.views if v.key == key)
    return render_view(workspace, view, show_legend=False)


def test_a_deployment_node_is_labelled_with_its_technology() -> None:
    """`gateway [Deployment Node: Pod]`, as the canvas has it (PP-260)."""
    svg = _render("rendering-checks/deployment-flow/workspace.dsl", "LiveDeployment")
    for technology in ("Pod", "EKS", "AWS region", "Redis 7", "iOS or Android"):
        assert f"[Deployment Node: {technology}]" in svg


def test_an_opacity_style_fades_the_line_and_not_its_label() -> None:
    """`opacity 40` on Faint: the canvas fades the line only (PP-262)."""
    svg = _render("rendering-checks/line-styles/workspace.dsl", "Containers")
    faded = re.findall(r'<path [^>]*opacity="0.4"', svg)
    assert len(faded) == 2  # Order Manager and Pre-trade Risk to Audit Log
    for label in ("Publishes every decision to", "Publishes every state change"):
        text = re.search(rf"<g opacity=\"[\d.]+\">(?:(?!</g>).)*{label}", svg)
        assert text is None, f"{label!r} is faded"


def test_a_line_without_the_shown_perspective_fades_its_label_too() -> None:
    """Dimmed, the canvas fades a label to 0.15 (`.edge-label--future`)."""
    workspace = parse_dsl_file(
        SAMPLES / "rendering-checks/icons-and-groups/workspace.dsl"
    )
    view = next(v for v in workspace.views if v.key == "Containers")
    svg = render_view(workspace, view, show_legend=False, perspective="owner")
    # No relationship in the sample carries a perspective.
    assert len(re.findall(r'<g opacity="0.15">', svg)) == 8


def test_line_labels_are_painted_above_the_boxes() -> None:
    """As React Flow's label layer has them: a box hid a step's number."""
    svg = _render("rendering-checks/line-styles/workspace.dsl", "OrderLifecycle")
    plates = [m.start() for m in re.finditer(r'fill="rgba\(255,255,255,0.92\)"', svg)]
    boxes = [
        svg.rindex(f">{name}<")
        for name in ("Order Manager", "Smart Router", "FIX Engine", "Trading Venue")
    ]
    assert len(plates) == 8
    assert min(plates) > max(boxes)
