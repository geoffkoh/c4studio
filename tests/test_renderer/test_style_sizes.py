"""Sizes in styles, in proportion to Structurizr's defaults (PP-436)."""

from __future__ import annotations

import re

import pytest

from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.render import RenderError, node_executable, render_view


def _node_available() -> bool:
    try:
        node_executable()
    except RenderError:
        return False
    return True


needs_node = pytest.mark.skipif(
    not _node_available(), reason="no node available for headless render"
)

LABEL = "Sends every confirmed order, with its lines, to"


def _svg(styles: str, name: str = "API") -> str:
    workspace = parse_dsl(
        f"""
        workspace {{
            model {{
                s = softwareSystem "S" {{
                    a = container "{name}" "" "" "T"
                    b = container "Orders"
                    a -> b "{LABEL}"
                }}
            }}
            views {{
                container s C {{
                    include a b
                    autoLayout
                }}
                styles {{ {styles} }}
            }}
        }}
        """
    )
    return render_view(workspace, next(iter(workspace.views)))


def _group(svg: str, kind: str, number: int = 0) -> str:
    found: list[str] = re.findall(rf'<g class="{kind}".*?</g>', svg, flags=re.DOTALL)
    return found[number]


def _box(svg: str, number: int = 0) -> tuple[float, float]:
    match = re.search(
        r'<rect [^>]*?width="([\d.]+)" height="([\d.]+)"',
        _group(svg, "c4-node", number),
    )
    assert match
    return float(match[1]), float(match[2])


def _sizes(markup: str) -> set[float]:
    return {float(n) for n in re.findall(r'font-size="([\d.]+)"', markup)}


@needs_node
class TestElements:
    def test_structurizrs_defaults_change_nothing(self) -> None:
        plain = _svg('element "T" { background #123456 }')
        assert _svg('element "T" { background #123456 width 450 fontSize 24 }') == plain

    def test_a_width_is_in_proportion(self) -> None:
        svg = _svg('element "T" { width 900 }')
        assert _box(svg)[0] == 400
        assert _box(svg, 1)[0] == 200

    def test_a_height_is_in_proportion(self) -> None:
        assert _box(_svg('element "T" { height 450 }'))[1] == 200

    def test_a_box_is_never_smaller_than_usual(self) -> None:
        assert _box(_svg('element "T" { width 90 height 30 }')) == _box(_svg(""))

    def test_the_text_scales_and_its_box_widens(self) -> None:
        svg = _svg('element "T" { fontSize 48 }')
        assert _sizes(_group(svg, "c4-node")) == {26, 20}
        assert _box(svg)[0] == 400
        assert _sizes(_group(svg, "c4-node", 1)) == {13, 10}

    def test_a_long_word_survives_larger_text(self) -> None:
        name = "Reconciliationservices"
        assert name in _svg('element "T" { fontSize 60 }', name)

    def test_a_circle_keeps_its_pixels(self) -> None:
        svg = _svg('element "T" { shape Circle width 90 height 90 }')
        assert 'rx="45"' in svg or 'r="45"' in svg


@needs_node
class TestLabels:
    def test_the_text_scales(self) -> None:
        svg = _svg('relationship "Relationship" { fontSize 48 }')
        assert _sizes(_group(svg, "c4-edge-label")) == {20}

    def test_the_width_is_where_it_wraps(self) -> None:
        wide = _group(
            _svg('relationship "Relationship" { width 600 }'), "c4-edge-label"
        )
        assert LABEL in wide
        usual = _group(_svg(""), "c4-edge-label")
        narrow = _group(
            _svg('relationship "Relationship" { width 100 }'), "c4-edge-label"
        )
        assert narrow.count("<text") > usual.count("<text") > 1

    def test_no_word_is_cut(self) -> None:
        svg = _svg('relationship "Relationship" { width 20 fontSize 48 }')
        assert "…" not in _group(svg, "c4-edge-label")
