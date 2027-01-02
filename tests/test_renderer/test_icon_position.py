"""Where a style puts an icon: over, under or beside the text (PP-235)."""

from __future__ import annotations

import re

import pytest

from c4studio.graph.view_graph import build_view_graph
from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.models import Workspace
from c4studio.render import RenderError, node_executable, render_view

PNG = (
    "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR4"
    "nGNgYGBgAAAABQABpfZFQAAAAABJRU5ErkJggg=="
)


def _node_available() -> bool:
    try:
        node_executable()
    except RenderError:
        return False
    return True


needs_node = pytest.mark.skipif(
    not _node_available(), reason="no node available for headless render"
)


def _workspace(styles: str) -> Workspace:
    return parse_dsl(
        f"""
        workspace {{
            model {{
                s = softwareSystem "S" {{
                    a = container "Function" "Resizes each picture." "Lambda" "T"
                }}
            }}
            views {{
                container s C {{
                    include a
                    autoLayout
                }}
                styles {{ {styles} }}
            }}
        }}
        """
    )


def _data(styles: str) -> dict[str, object]:
    workspace = _workspace(styles)
    graph = build_view_graph(workspace, next(iter(workspace.views)))
    data: dict[str, object] = next(n["data"] for n in graph["nodes"] if n["id"] == "a")
    return data


def _drawn(position: str) -> tuple[tuple[float, float], tuple[float, float]]:
    """The icon's corner, and its name's middle and baseline."""
    svg = render_view(
        workspace := _workspace(f'element "T" {{ icon "{PNG}" {position} }}'),
        next(iter(workspace.views)),
    )
    icon = re.search(r'<image x="([\d.]+)" y="([\d.]+)"', svg)
    name = re.search(r'<text x="([\d.]+)" y="([\d.]+)"[^>]*>Function<', svg)
    assert icon and name
    return (float(icon[1]), float(icon[2])), (float(name[1]), float(name[2]))


def test_the_last_rule_that_says_wins() -> None:
    icon = 'icon "https://example.com/a.png"'
    left = f'element "Element" {{ {icon} iconPosition Left }}'
    assert _data(left)["iconPosition"] == "Left"
    assert _data(left + ' element "T" { iconPosition Bottom }')["iconPosition"] == (
        "Bottom"
    )
    # `Top` is what an icon without a rule has, so it is not repeated.
    assert "iconPosition" not in _data(left + ' element "T" { iconPosition Top }')


#: Plain text, so the browser library's reader is compared on it too.
PLACED = """
workspace {
    model {
        a = softwareSystem "A" "" "Left"
        b = softwareSystem "B" "" "Left,Top"
        c = softwareSystem "C"
    }
    views {
        systemLandscape L {
            include *
        }
        styles {
            element "Element" {
                icon "https://example.com/a.png"
                iconPosition bottom
            }
            element "Left" {
                iconPosition Left
            }
            element "Top" {
                iconPosition Top
            }
        }
    }
}
"""


def test_each_element_gets_its_own() -> None:
    workspace = parse_dsl(PLACED)
    graph = build_view_graph(workspace, next(iter(workspace.views)))
    placed = {n["id"]: n["data"].get("iconPosition") for n in graph["nodes"]}
    assert placed == {"a": "Left", "b": None, "c": "Bottom"}


def test_without_an_icon_there_is_nothing_to_place() -> None:
    assert "iconPosition" not in _data('element "T" { iconPosition Left }')


@needs_node
def test_each_position_is_drawn() -> None:
    (x, y), (middle, baseline) = _drawn("")
    assert y + 30 < baseline
    assert abs(x + 15 - middle) < 1
    assert _drawn("iconPosition Top") == ((x, y), (middle, baseline))

    (x, y), (middle, baseline) = _drawn("iconPosition Bottom")
    assert y > baseline + 20
    assert abs(x + 15 - middle) < 1

    (x, y), (middle, baseline) = _drawn("iconPosition Left")
    assert x + 30 < middle
    assert y < baseline < y + 30
