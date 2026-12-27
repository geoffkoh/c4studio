"""A boundary is at least as wide as its label (PP-273).

A deployment node's label, ``<name> [Deployment Node: <technology>]``, is
one line that never wraps, drawn at the boundary's bottom left. Sized from
its children alone, a boundary with a long technology let the label run
past its edge and into a sibling's.
"""

from __future__ import annotations

import re

import pytest

from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.render import RenderError, node_executable, render_view

TECHNOLOGY = "PostgreSQL 16, Patroni, pgBouncer, WAL-G and a long tail of tooling"

DSL = f"""
workspace "W" {{
    !identifiers hierarchical
    model {{
        s = softwareSystem "S" {{
            db = container "DB"
        }}
        live = deploymentEnvironment "Live" {{
            cluster = deploymentNode "Cluster" "" "{TECHNOLOGY}" {{
                containerInstance s.db
            }}
        }}
    }}
    views {{
        deployment * live "Live" {{
            include *
            autoLayout {{direction}}
        }}
    }}
}}
"""


def _node_available() -> bool:
    try:
        node_executable()
    except RenderError:
        return False
    return True


def _boundary_width(svg: str) -> float:
    group = svg.split('class="c4-boundary"')[1]
    match = re.search(r'<rect [^>]*\swidth="([\d.]+)"', group)
    assert match is not None
    return float(match.group(1))


@pytest.mark.skipif(not _node_available(), reason="no node")
@pytest.mark.parametrize("engine", ["dagre", "elk"])
@pytest.mark.parametrize("direction", ["tb", "lr"])
def test_the_boundary_holds_its_label(engine: str, direction: str) -> None:
    dsl = DSL.replace("{direction}", direction).replace(
        "model {",
        f'properties {{\n "c4studio.layout.engine" "{engine}"\n }}\n model {{',
        1,
    )
    workspace = parse_dsl(dsl)
    svg = render_view(workspace, workspace.views[0], show_title=False)
    # Bold name, the bracket in the regular weight: at 12px, well over 5px
    # a character. The child alone is 220 wide plus padding.
    label = f"Cluster [Deployment Node: {TECHNOLOGY}]"
    assert TECHNOLOGY in svg
    assert _boundary_width(svg) > 5 * len(label)
