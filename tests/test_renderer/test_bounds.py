"""A rendered SVG holds every line and label (PP-312).

The document was sized from the boxes, the title and the legend only, so
a line ELK routed around the outside of the boxes, and its label, was cut
off at the boxes' edge. Seen in ``c4 publish``'s data-flow diagram; true
of any view ``c4 render`` lays out.
"""

from __future__ import annotations

import re

import pytest

from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.render import RenderError, node_executable, render_view

# A chain with one long jump: ELK routes the jump around the chain.
DSL = """
workspace "W" {
    model {
        a = softwareSystem "A"
        b = softwareSystem "B"
        c = softwareSystem "C"
        d = softwareSystem "D"
        e = softwareSystem "E"
        a -> b "One"
        b -> c "Two"
        c -> d "Three"
        d -> e "Four"
        b -> e "A long jump with a label"
    }
    views {
        systemLandscape "Chain" {
            include *
        }
    }
}
"""


def _node_available() -> bool:
    try:
        node_executable()
    except RenderError:
        return False
    return True


@pytest.mark.skipif(not _node_available(), reason="no node")
def test_every_line_and_label_is_inside_the_document() -> None:
    workspace = parse_dsl(DSL)
    svg = render_view(workspace, workspace.views[0], show_title=False)
    size = re.search(r'width="([\d.]+)" height="([\d.]+)"', svg)
    shift = re.search(r'<g transform="translate\((-?[\d.]+),(-?[\d.]+)\)">', svg)
    assert size is not None and shift is not None
    width, height = (float(n) for n in size.groups())
    dx, dy = (float(n) for n in shift.groups())
    points = [
        (float(x) + dx, float(y) + dy)
        for d in re.findall(r'<path d="([^"]+)" fill="none"', svg)
        for x, y in re.findall(r"(-?[\d.]+) (-?[\d.]+)", d)
    ]
    assert points, "no lines drawn"
    for x, y in points:
        assert 0 <= x <= width and 0 <= y <= height, (x, y, width, height)
    labels = re.findall(
        r'<rect x="(-?[\d.]+)" y="(-?[\d.]+)" width="([\d.]+)" height="([\d.]+)" '
        r'rx="4" ry="4"',
        svg,
    )
    assert labels, "no labels drawn"
    for x, y, w, h in labels:
        left, top = float(x) + dx, float(y) + dy
        assert left >= 0 and top >= 0
        assert left + float(w) <= width and top + float(h) <= height
