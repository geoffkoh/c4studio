"""Labels drawn by ``c4 render`` as the Studio draws them.

The Studio is the reference. Each test renders a PP-255 sample and checks
one label against what the canvas shows.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from c4studio.parser.dsl import parse_dsl_file
from c4studio.render import RenderError, node_executable, render_view

SAMPLES = Path(__file__).parent.parent / "samples"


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
    svg = _render("deployment_flow.dsl", "LiveDeployment")
    for technology in ("Pod", "EKS", "AWS region", "Redis 7", "iOS or Android"):
        assert f"[Deployment Node: {technology}]" in svg
