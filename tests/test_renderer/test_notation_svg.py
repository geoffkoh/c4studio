"""What ``c4 render`` writes for the ``c4studio.*`` drawing keys (PP-362 on)."""

from __future__ import annotations

import math
import re
from functools import cache
from itertools import pairwise
from pathlib import Path

import pytest

from c4studio.languages.structurizr.dsl import parse_dsl, parse_dsl_file
from c4studio.render import RenderError, node_executable, render_view
from c4studio.sources import load_workspace

SAMPLES = Path(__file__).parents[2] / "samples"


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
    svg = _render("notation/workspace.dsl", "Containers")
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
    svg = _render(
        "structurizr/rendering-checks/line-styles/workspace.dsl", "Containers"
    )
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
    svg = _render("notation/workspace.dsl", "Context")
    fraud = _node(svg, "fraud")
    assert "<title>OPN-002, OPN-007</title>" in fraud
    # Dashed ones: the line is inside the 14 px a filled one has.
    box = re.search(r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)"', fraud)
    pills = re.findall(
        r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="12.8" rx="6.4"',
        fraud,
    )
    assert box and len(pills) == 2
    left, top, width = map(float, box.groups())
    for x, y, w in ([float(v) for v in pill] for pill in pills):
        assert y == pytest.approx(top - 6.4, abs=0.02)  # astride the edge
        assert left < x and x + w < left + width


def test_three_badges_collapse_and_keep_the_whole_list() -> None:
    svg = _render("notation/workspace.dsl", "Context")
    assert ">OPN-002 +2</text>" in _node(svg, "hub")
    assert "<title>OPN-002, RSK-011, ASM-008</title>" in _node(svg, "hub")


def test_a_lines_badge_follows_its_label() -> None:
    svg = _render("notation/workspace.dsl", "Containers")
    label = svg.split(">Sends card payments</text>", 1)[1].split("</g></g>", 1)[0]
    assert ">RSK-011</text>" in label


SHAPES = [
    "RoundedBox",
    "Box",
    "Person",
    "Robot",
    "Circle",
    "Ellipse",
    "Hexagon",
    "Cylinder",
    "Bucket",
    "Pipe",
    "Folder",
    "WebBrowser",
    "Window",
    "MobileDevicePortrait",
    "MobileDeviceLandscape",
]
#: Named by `c4studio.shape`, as Structurizr has no keyword for them.
OWN_SHAPES = ["Pill", "Chevron", "Document", "Parallelogram", "Card", "Node"]
ALL_SHAPES = SHAPES + OWN_SHAPES


@cache
def _shapes_with_marks() -> str:
    elements = "\n".join(
        f"""s{i} = softwareSystem "{shape} named at some length" "Words." "{shape}" {{
            properties {{
                "c4studio.glyph" "+, ?"
                "c4studio.badges" "OPN-1"
            }}
        }}"""
        for i, shape in enumerate(ALL_SHAPES)
    )
    rules = "\n".join(f'element "{s}" {{ shape {s} }}' for s in SHAPES)
    rules += "\n".join(
        f'element "{s}" {{ properties {{\n"c4studio.shape" "{s}"\n}} }}'
        for s in OWN_SHAPES
    )
    workspace = parse_dsl(f"""
workspace {{
    model {{
        {elements}
    }}
    views {{
        systemLandscape All {{
            include *
        }}
        styles {{
            {rules}
        }}
    }}
}}
""")
    return render_view(workspace, next(iter(workspace.views)), show_legend=False)


@pytest.mark.parametrize("shape", ALL_SHAPES)
def test_glyphs_and_badges_keep_clear_of_each_other_and_the_name(shape: str) -> None:
    node = _node(_shapes_with_marks(), f"s{ALL_SHAPES.index(shape)}")
    glyphs = re.findall(
        r'class="c4-glyph" transform="translate\(([-\d.]+) ([-\d.]+)', node
    )
    (left, y), (right, y2) = [(float(gx), float(gy)) for gx, gy in glyphs]
    # A document's right-hand glyph is under its fold.
    assert y == y2 or shape == "Document"
    assert 150 < right - left < 200
    # The name's lines, centred between the two.
    centre = (left + right) / 2
    names = re.findall(
        r'<text x="([-\d.]+)" y="([-\d.]+)"[^>]*font-size="13"[^>]*>([^<]+)<', node
    )
    assert names
    for nx, ny, text in names:
        # A chevron's right-hand glyph is a little further in than its left.
        assert float(nx) == pytest.approx(centre, abs=5)
        if abs(float(ny) - 4.5 - y) < 8 + 5:  # beside the glyphs
            half = len(text) * 13 * 0.55 / 2
            assert left + 8 < centre - half and centre + half < right - 8, text
    # The badge ends short of the disc, or is well above it.
    pill = re.search(
        r'<rect x="([-\d.]+)" y="([-\d.]+)" width="([-\d.]+)" height="14" rx="7"', node
    )
    assert pill
    x, top, width = map(float, pill.groups())
    assert x + width <= right - 8 or top + 14 <= y - 8


def test_a_boundarys_glyph_is_on_its_edge_beside_its_badges() -> None:
    """Its corners hold the label, and the Studio's collapse control."""
    workspace = parse_dsl("""
workspace {
    model {
        shop = softwareSystem "Shop" {
            properties {
                "c4studio.glyph" "hourglass, ~"
                "c4studio.badges" "OPN-1"
            }
            container "Web"
        }
    }
    views {
        container shop V {
            include *
        }
    }
}
""")
    svg = render_view(workspace, next(iter(workspace.views)))
    boundary = svg.split('<g class="c4-boundary"', 1)[1].split("c4-node", 1)[0]
    edge = re.search(r'<rect x="[-\d.]+" y="([-\d.]+)" width="[-\d.]+"', boundary)
    assert edge
    places = re.findall(r"translate\(([-\d.]+) ([-\d.]+)", boundary)
    assert [float(y) for _, y in places] == [float(edge[1])] * 2
    assert "OPN-1" in boundary


def _own_shape(shape: str, name: str, extra: str = "") -> str:
    """``a -> b``, both drawn in ``shape``; ``a`` is called ``name``."""
    workspace = parse_dsl(f"""
workspace {{
    model {{
        a = softwareSystem "{name}"
        b = softwareSystem "B"
        a -> b "Uses"
    }}
    views {{
        systemLandscape V {{
            include *
            autoLayout lr
        }}
        styles {{
            element "Element" {{
                {extra}
                properties {{
                    "c4studio.shape" "{shape}"
                }}
            }}
        }}
    }}
}}
""")
    return render_view(workspace, next(iter(workspace.views)), show_legend=False)


def _outline(svg: str, element: str) -> tuple[str, list[tuple[float, float]]]:
    """An element's outline: its path, and the points it goes through."""
    path = re.search(r'<path d="([^"]+)"', _node(svg, element))
    assert path
    points = [p.split()[-2:] for p in re.findall(r"[MLA] ([-\d. ]+)", path[1])]
    return path[1], [(float(x), float(y)) for x, y in points]


@pytest.mark.parametrize(
    ("name", "width"), [("Short", 200), ("A pill with a name this long", None)]
)
def test_a_pill_has_round_ends_and_grows_for_its_name(
    name: str, width: int | None
) -> None:
    svg = _own_shape("Pill", name)
    path, points = _outline(svg, "a")
    radius = float(re.findall(r"A ([\d.]+)", path)[0])
    xs, ys = [x for x, _ in points], [y for _, y in points]
    assert radius == pytest.approx((max(ys) - min(ys)) / 2, abs=0.05)
    drawn = max(xs) - min(xs) + 2 * radius
    if width:
        assert drawn == pytest.approx(width, abs=0.1)
    else:
        assert 200 < drawn <= 320
    assert f">{name}</text>" in _node(svg, "a")  # on one line


def test_an_own_shape_takes_the_styles_outline() -> None:
    svg = _own_shape("Pill", "A", "border dashed\nstroke #2443aa\nstrokeWidth 3")
    path = re.search(r"<path [^>]+>", _node(svg, "a"))
    assert path
    assert 'stroke="#2443aa" stroke-width="3" stroke-dasharray=' in path[0]


def _side_gaps(points: list[tuple[float, float]], y: float) -> tuple[float, float]:
    """The leftmost and rightmost x the outline crosses at height ``y``."""
    crossings = []
    for (x1, y1), (x2, y2) in pairwise([*points, points[0]]):
        if min(y1, y2) <= y <= max(y1, y2) and y1 != y2:
            crossings.append(x1 + (x2 - x1) * (y - y1) / (y2 - y1))
    return min(crossings), max(crossings)


def test_a_chevron_points_right_and_its_text_stays_off_the_points() -> None:
    svg = _own_shape("Chevron", "Receive the payment instruction and check it")
    points = _outline(svg, "a")[1]
    left = min(x for x, _ in points)
    top, bottom = min(y for _, y in points), max(y for _, y in points)
    middle = (top + bottom) / 2
    # Halfway down, the notch and the point.
    assert [round(x - left) for x, y in points if abs(y - middle) < 0.02] == [200, 16]
    texts = re.findall(
        r'<text x="([\d.]+)" y="([\d.]+)"[^>]*font-size="([\d.]+)"[^>]*>([^<]+)<',
        _node(svg, "a"),
    )
    assert len(texts) >= 2
    for x, y, size, text in texts:
        half = len(text) * float(size) * 0.5 / 2
        start, end = _side_gaps(points, float(y))
        assert start < float(x) - half and float(x) + half < end, text


def test_a_document_has_a_folded_corner_with_its_fold_drawn() -> None:
    svg = _own_shape("Document", "A", "stroke #2443aa\nstrokeWidth 2")
    points = _outline(svg, "a")[1]
    right, top = max(x for x, _ in points), min(y for _, y in points)
    assert (right - 16, top) in points
    assert (right, top + 16) in points
    assert (right, top) not in points
    fold = re.findall(r'<path d="([^"]+)" fill="none" stroke="#2443aa"', svg)
    assert fold[0].split() == [
        *("M", f"{right - 16:g}", f"{top:g}"),
        *("L", f"{right - 16:g}", f"{top + 16:g}"),
        *("L", f"{right:g}", f"{top + 16:g}"),
    ]


def test_a_parallelogram_leans_and_holds_its_text() -> None:
    svg = _own_shape("Parallelogram", "Every payment is cleared the day it arrives")
    points = _outline(svg, "a")[1]
    left, top = min(x for x, _ in points), min(y for _, y in points)
    assert [round(x - left) for x, y in points if y == top] == [12, 200]
    assert [round(x - left) for x, y in points if y != top] == [188, 0]
    texts = re.findall(
        r'<text x="([\d.]+)" y="([\d.]+)"[^>]*font-size="([\d.]+)"[^>]*>([^<]+)<',
        _node(svg, "a"),
    )
    for x, y, size, text in texts:
        half = len(text) * float(size) * 0.5 / 2
        start, end = _side_gaps(points, float(y))
        assert start < float(x) - half and float(x) + half < end, text


def test_a_card_has_a_rule_down_its_left_side() -> None:
    svg = _own_shape("Card", "A", "stroke #2443aa\nstrokeWidth 2")
    points = _outline(svg, "a")[1]
    left, top = min(x for x, _ in points), min(y for _, y in points)
    bottom = max(y for _, y in points)
    rule = re.findall(r'<path d="([^"]+)" fill="none" stroke="#2443aa"', svg)[0]
    assert rule.split() == [
        *("M", f"{left + 7:g}", f"{top:g}"),
        *("L", f"{left + 7:g}", f"{bottom:g}"),
    ]


def test_a_node_has_a_top_and_a_side() -> None:
    svg = _own_shape("Node", "A", "stroke #2443aa\nstrokeWidth 2")
    points = _outline(svg, "a")[1]
    left, right = min(x for x, _ in points), max(x for x, _ in points)
    top, bottom = min(y for _, y in points), max(y for _, y in points)
    assert points == [
        (left, top + 7),
        (left + 7, top),
        (right, top),
        (right, pytest.approx(bottom - 7)),
        (right - 7, bottom),
        (left, bottom),
    ]
    assert len(re.findall(r'fill="#000000" fill-opacity="0.(?:06|16)"', svg)) == 4


def test_a_deployment_node_with_parts_is_drawn_as_a_machine() -> None:
    """Its label is on the front face, and its parts below the top one."""
    workspace = parse_dsl(
        """
workspace {
    model {
        shop = softwareSystem "Shop" {
            web = container "Web"
        }
        deploymentEnvironment "Live" {
            deploymentNode "Server" "" "Linux" "Machine" {
                containerInstance web
            }
        }
    }
    views {
        deployment shop "Live" D {
            include *
        }
        styles {
            element "Machine" {
                PROPERTIES
            }
        }
    }
}
""".replace("PROPERTIES", 'properties {\n"c4studio.shape" "Node"\n}')
    )
    svg = render_view(workspace, next(iter(workspace.views)), show_legend=True)
    boundary = svg.split('<g class="c4-boundary"', 1)[1]
    path = re.search(r'<path d="([^"]+)"', boundary)
    assert path
    ys = [float(y) for y in re.findall(r"[ML] [\d.]+ ([\d.]+)", path[1])]
    child = re.search(r'<rect x="[\d.]+" y="([\d.]+)" width="200"', svg)
    assert child
    assert float(child[1]) - min(ys) >= 28 + 7
    assert "Machine" in svg  # its legend row


@pytest.mark.parametrize("shape", ["Person", "Cylinder", "Folder", "Hexagon", "Box"])
def test_a_hatch_covers_every_part_of_a_shape(shape: str) -> None:
    """Each part is hatched as itself, so the lines cannot leave the shape."""
    workspace = parse_dsl(f"""
workspace {{
    model {{
        a = softwareSystem "A" "Words." "Old"
        b = softwareSystem "B" "Words." "Old"
    }}
    views {{
        systemLandscape V {{
            include *
        }}
        styles {{
            element "Old" {{
                shape {shape}
                background #d4d8de
                color #111827
                properties {{
                    "c4studio.fill.pattern" "hatch"
                }}
            }}
        }}
    }}
}}
""")
    svg = render_view(workspace, next(iter(workspace.views)))
    assert svg.count("<pattern ") == 1
    assert 'width="7" height="7"' in svg and 'stroke-opacity="0.4"' in svg
    node = _node(svg, "a")
    filled = re.findall(r'<(\w+) [^>]*fill="#d4d8de"', node)
    lines = re.findall(r'<(\w+) [^>]*fill="url\(#c4-hatch\)"', node)
    assert filled and filled == lines
    # The text is over the lines, unfaded.
    assert node.index("<text") > node.rindex("c4-hatch")
    # And so does the key's swatch.
    assert svg.count("url(#c4-hatch)") > 2 * len(lines)


def test_no_pattern_is_written_when_nothing_is_hatched() -> None:
    assert "<pattern" not in _own_shape("Pill", "A")


def _marked_box(properties: str, style: str = "", name: str = "Ledger") -> str:
    """One box, 200 wide, with ``properties`` of its own; its markup."""
    workspace = parse_dsl(f"""
workspace {{
    model {{
        a = softwareSystem "{name}" "What it does." {{
            properties {{
                "kept" "yes"
                {properties}
            }}
        }}
    }}
    views {{
        systemLandscape V {{
            include *
        }}
        styles {{
            element "Element" {{
                background #ffffff
                color #111827
                {style}
            }}
        }}
    }}
}}
""")
    view = next(iter(workspace.views))
    return _node(render_view(workspace, view, show_legend=False), "a")


def _texts_in(node: str) -> list[tuple[float, float, str]]:
    """``(x, baseline, text)`` for every line of text, top first."""
    found = re.findall(r'<text x="([-\d.]+)" y="([-\d.]+)"[^>]*>([^<]*)<', node)
    return sorted(((float(x), float(y), t) for x, y, t in found), key=lambda t: t[1])


def _box_height(node: str) -> float:
    match = re.search(r'<rect [^>]*width="200" height="([\d.]+)"', node)
    assert match
    return float(match[1])


def test_tags_are_between_the_type_and_the_description() -> None:
    plain = _marked_box("")
    node = _marked_box('"c4studio.tags.show" "SaaS, on-prem"')
    order = [text for _, _, text in _texts_in(node)]
    assert order == [
        "Ledger",
        "[Software System]",
        "SaaS",
        "on-prem",
        "What it does.",
    ]
    assert _box_height(node) == pytest.approx(_box_height(plain) + 18, abs=0.1)
    # The description moved down by the same amount.
    assert _texts_in(node)[-1][1] == pytest.approx(
        _texts_in(plain)[-1][1] + 18, abs=0.1
    )
    pills = re.findall(
        r'<rect x="([\d.]+)" y="[\d.]+" width="([\d.]+)" height="13"', node
    )
    left, right = float(pills[0][0]), float(pills[1][0]) + float(pills[1][1])
    assert (left + right) / 2 == pytest.approx(_texts_in(node)[0][0], abs=0.6)


def test_tags_too_long_for_the_box_are_cut() -> None:
    long = "a tag far too long for half a box, another just as long as that one"
    node = _marked_box(f'"c4studio.tags.show" "{long}"')
    centre = _texts_in(node)[0][0]
    for x, width in re.findall(
        r'<rect x="([\d.]+)" y="[\d.]+" width="([\d.]+)" height="13"', node
    ):
        assert centre - 88 < float(x) and float(x) + float(width) < centre + 88
    assert f"<title>{long}</title>" in node


def test_an_identifier_is_above_the_name_and_costs_one_line() -> None:
    plain, node = _marked_box(""), _marked_box('"c4studio.label.id" "REQ-014"')
    lines = _texts_in(node)
    assert [text for _, _, text in lines[:2]] == ["REQ-014", "Ledger"]
    assert re.search(r'font-family="ui-monospace[^>]*font-size="9"[^>]*>REQ-014', node)
    assert _box_height(node) == pytest.approx(_box_height(plain) + 12, abs=0.1)
    assert lines[1][1] == pytest.approx(_texts_in(plain)[0][1] + 12, abs=0.1)


def test_a_long_identifier_is_cut_to_the_box() -> None:
    node = _marked_box(f'"c4studio.label.id" "{"long-" * 20}"')
    text = _texts_in(node)[0][2]
    assert text.endswith("…") and len(text) * 9 * 0.61 <= 174


@pytest.mark.parametrize(
    "name", ["Ledger", "Payment event contract for every scheme", "Same-day clearing"]
)
def test_the_ring_is_after_the_last_line_of_the_name(name: str) -> None:
    node = _marked_box('"c4studio.proposed" "true"', name=name)
    ring = re.search(r'<circle [^>]*cx="([\d.]+)" cy="([\d.]+)" r="2.75"', node)
    assert ring
    names = re.findall(
        r'<text x="([\d.]+)" y="([\d.]+)"[^>]*font-size="13"[^>]*>([^<]+)<', node
    )
    x, baseline, last = names[-1]
    assert " ".join(t for _, _, t in names).replace("- ", "-") == name
    # Beside the last line, a little above its baseline, inside the box.
    assert float(baseline) - 6 < float(ring[2]) < float(baseline)
    # The line is written up to its end, so no font closes the gap to the ring.
    assert f'<text x="{x}" y="{baseline}"' in node
    assert re.search(rf'x="{x}"[^>]*text-anchor="end"[^>]*>{last}<', node)
    assert float(ring[1]) - 3.5 - float(x) == pytest.approx(6, abs=0.1)
    # The line and its ring are centred together under the lines above.
    if len(names) > 1:
        assert float(ring[1]) + 3.5 > float(names[0][0])


def test_a_boundarys_name_has_the_ring_before_its_type() -> None:
    workspace = parse_dsl("""
workspace {
    model {
        shop = softwareSystem "Shop" {
            properties {
                "c4studio.proposed" "true"
            }
            container "Web"
        }
    }
    views {
        container shop V {
            include *
        }
    }
}
""")
    svg = render_view(workspace, next(iter(workspace.views)))
    boundary = svg.split('<g class="c4-boundary"', 1)[1].split("c4-node", 1)[0]
    assert 'class="c4-proposed"' in boundary
    assert re.search(r'<tspan [^>]*dx="13"', boundary)


def test_the_smaller_text_takes_its_own_colour_at_full_strength() -> None:
    properties = '"c4studio.label.id" "X-1"'
    plain = _marked_box(properties)
    node = _marked_box(
        properties, style='properties {\n"c4studio.color.secondary" "#2F3744"\n}'
    )

    def paint(markup: str, text: str) -> tuple[str, bool]:
        tag = next(
            t for t in re.findall(r"<text [^>]*>[^<]*<", markup) if f">{text}<" in t
        )
        colour = re.search(r'fill="([^"]+)"', tag)
        assert colour
        return colour[1], "opacity" in tag

    for text in ("X-1", "[Software System]", "What it does."):
        assert paint(plain, text) == ("#111827", True)
        assert paint(node, text) == ("#2f3744", False)
    assert paint(node, "Ledger") == ("#111827", False)


def _line(properties: str, *, routing: str = "", extra: str = "") -> str:
    """The markup of one relationship with ``properties`` of its own."""
    workspace = parse_dsl(f"""
workspace {{
    model {{
        a = softwareSystem "A" "One."
        b = softwareSystem "B" "Two."
        a -> b "Uses" "HTTP" {{
            properties {{
                "kept" "yes"
                {properties}
            }}
        }}
    }}
    views {{
        systemLandscape V {{
            include *
            autolayout lr
        }}
        styles {{
            relationship "Relationship" {{
                color #aa0000
                {routing}
                {extra}
            }}
        }}
    }}
}}
""")
    return render_view(workspace, next(iter(workspace.views)), show_legend=False)


@pytest.mark.parametrize("routing", ["", "routing Direct", "routing Orthogonal"])
@pytest.mark.parametrize("end", ["source", "target"])
def test_the_initiator_dot_is_20_from_its_end(end: str, routing: str) -> None:
    svg = _line(f'"c4studio.initiator" "{end}"', routing=routing)
    path = re.search(
        r'<path d="M ?([-\d.]+),? ?([-\d.]+)[^"]*?([-\d.]+),? ?([-\d.]+)" fill="none" stroke="#aa0000"',
        svg,
    )
    dot = re.search(
        r'<circle class="c4-initiator" cx="([-\d.]+)" cy="([-\d.]+)"[^>]*fill="#aa0000" stroke="#ffffff"',
        svg,
    )
    assert path and dot
    x, y = (path[1], path[2]) if end == "source" else (path[3], path[4])
    away = math.dist((float(x), float(y)), (float(dot[1]), float(dot[2])))
    assert away == pytest.approx(20, abs=0.2)


def test_a_line_that_says_nothing_has_no_dot() -> None:
    assert "c4-initiator" not in _line("")


def test_a_sign_beside_a_label_is_inside_its_box() -> None:
    svg = _line('"c4studio.glyph" "cross"')
    box = re.search(
        r'<rect x="([-\d.]+)" y="([-\d.]+)" width="([\d.]+)" height="([\d.]+)" rx="4"',
        svg,
    )
    sign = re.search(
        r'translate\(([-\d.]+) ([-\d.]+)\) scale\(0.75\)"><g class="c4-glyph"', svg
    )
    assert box and sign
    left, top, width, height = map(float, box.groups())
    x, y = map(float, sign.groups())
    assert left < x - 6 and x + 6 < left + width
    assert y == pytest.approx(top + height / 2, abs=0.1)


def test_a_sign_with_no_words_is_on_the_line_without_a_box() -> None:
    svg = _line('"c4studio.glyph" "cross"', extra="description false")
    assert re.search(r'scale\(1\)"><g class="c4-glyph"', svg)
    assert ">Uses<" not in svg
    assert not re.search(r'<rect [^>]*rx="4" ry="4"', svg)


@pytest.mark.parametrize(
    ("written", "drawn"), [("", "#6b7684"), ("line", "#aa0000"), ("#123456", "#123456")]
)
def test_the_labels_colour(written: str, drawn: str) -> None:
    extra = f'properties {{\n"c4studio.label.color" "{written}"\n}}' if written else ""
    svg = _line("", extra=extra)
    assert re.search(rf'<text [^>]*fill="{drawn}"[^>]*>Uses<', svg)


def test_a_numbered_line_has_its_number_and_the_key_explains_it() -> None:
    workspace = parse_dsl("""
workspace {
    model {
        a = softwareSystem "A" "One."
        b = softwareSystem "B" "Two."
        a -> b "Uses" "HTTP" {
            properties {
                "c4studio.ref" "12"
                "c4studio.initiator" "source"
                "owner" "Payments"
            }
        }
    }
    views {
        systemLandscape V {
            include *
            autolayout lr
        }
    }
}
""")
    svg = render_view(workspace, next(iter(workspace.views)))
    assert svg.count('<g class="c4-ref">') == 2
    assert "A → B: Uses [HTTP] (owner: Payments)" in svg
    disc = re.search(
        r'<g class="c4-ref"><circle cx="([\d.]+)" cy="([\d.]+)" r="8.25"', svg
    )
    dot = re.search(r'<circle class="c4-initiator" cx="([\d.]+)" cy="([\d.]+)"', svg)
    label = re.search(
        r'<rect x="([\d.]+)" y="([\d.]+)" width="([\d.]+)" height="([\d.]+)" rx="4"',
        svg,
    )
    assert disc and dot and label
    x, y = float(disc[1]), float(disc[2])
    assert math.dist((x, y), (float(dot[1]), float(dot[2]))) > 9 + 5
    left, top, width, height = map(float, label.groups())
    assert not (
        left < x + 9 and x - 9 < left + width and top < y + 9 and y - 9 < top + height
    )


def test_a_cues_swatch_is_plain_but_for_its_rule() -> None:
    workspace = parse_dsl("""
workspace {
    model {
        a = softwareSystem "A" "One." {
            tags "Heavy" "New"
        }
    }
    views {
        systemLandscape V {
            include *
            properties {
                "c4studio.legend.mode" "cues"
            }
        }
        styles {
            element "Heavy" {
                properties {
                    "c4studio.strokeWidth" "4"
                    "c4studio.legend" "Heavy"
                }
            }
            element "New" {
                background #93abee
                properties {
                    "c4studio.legend" "New"
                }
            }
        }
    }
}
""")
    svg = render_view(workspace, next(iter(workspace.views)))
    swatches = re.findall(r'<rect [^>]*rx="3" [^>]*stroke="#8590a2"[^>]*>', svg)
    assert len(swatches) == 2
    heavy, new = swatches
    assert 'stroke-width="3"' in heavy and 'fill="#ffffff"' in heavy
    assert 'stroke-width="1"' in new and 'fill="#93abee"' in new


_CROSSED = """
workspace {
    model {
        a = softwareSystem "A"
        s = softwareSystem "A system with a name as wide as its boxes" {
            tags "Wash"
            b = container "B" "" "Go"
        }
        a -> b "Calls"
        BACK
    }
    views {
        container s "V" {
            include *
            autoLayout tb
        }
        styles {
            element "Wash" {
                background #0000ff
                properties {
                    "c4studio.fill.opacity" "0.5"
                    "c4studio.boundary.label" "WHERE"
                }
            }
        }
    }
}
"""


def _crossed(where: str, back: str = "") -> str:
    workspace = parse_dsl(_CROSSED.replace("WHERE", where).replace("BACK", back))
    return render_view(workspace, next(iter(workspace.views)))


def test_a_title_a_line_runs_through_is_over_the_line_on_its_own_colour() -> None:
    """PP-397: a bottom title, and a line that leaves through the bottom."""
    svg = _crossed("bottom-left", 'd = softwareSystem "D"\n b -> d "Tells"')
    title = svg.index('class="c4-boundary-title"')
    assert svg.rindex('class="c4-edge"') < title < svg.index('class="c4-node"')
    # Half-strength blue on white; and the words are there once.
    assert 'fill="#8080ff"' in svg[title:]
    assert svg.count("A system with a name as wide as its boxes") == 1


def test_a_title_no_line_touches_stays_with_its_boundary() -> None:
    svg = _crossed("bottom-left")
    assert "c4-boundary-title" not in svg
    assert "#8080ff" not in svg


def _draw(dsl: str, key: str | None = None) -> str:
    """One view of ``dsl``, the first unless ``key`` names another."""
    workspace = parse_dsl(dsl)
    view = next(v for v in workspace.views if key in (None, v.key))
    return render_view(workspace, view)


def test_dotted_is_round_dots_on_everything_that_can_be_dotted() -> None:
    """No length and round ends: a dot, a line's width from the next."""
    svg = _draw("""
workspace {
    model {
        shop = softwareSystem "Shop" {
            web = container "Web" "" "" "Dots"
            group "Office" {
                db = container "Orders"
            }
        }
        web -> db "Reads" "" "Dots"
    }
    views {
        container shop V {
            include *
        }
        styles {
            element "Dots" {
                border dotted
                strokeWidth 4
                stroke #111111
            }
            element "Group" {
                border dotted
                strokeWidth 3
                stroke #222222
            }
            relationship "Dots" {
                style dotted
                thickness 2
                color #333333
            }
        }
    }
}
""")
    for colour, gap in (("#111111", 8), ("#222222", 6), ("#333333", 4)):
        drawn = [tag for tag in re.findall(r"<[^>]*>", svg) if f'"{colour}"' in tag]
        dotted = [tag for tag in drawn if "stroke-dasharray" in tag]
        assert any(f'stroke-dasharray="0 {gap}"' in tag for tag in dotted), colour
        assert all('stroke-linecap="round"' in tag for tag in dotted), colour
    # The key's box, whose outline is drawn dark enough to see.
    assert 'stroke-width="1.25" stroke-dasharray="0 2.5" stroke-linecap="round"' in svg


def _pills(svg: str) -> list[tuple[str, str, str]]:
    """Each badge drawn: its fill, its letters' colour and its text."""
    return [
        (fill, ink, text)
        for row in re.findall(r'<g class="c4-badges">(.*?)</g>', svg)
        for fill, ink, text in re.findall(
            r'<rect[^>]* fill="(#\w+)"/><text[^>]* fill="(#\w+)">([^<]*)<', row
        )
    ]


def test_badges_are_coloured_by_prefix_the_plain_colour_first() -> None:
    svg = _draw("""
workspace {
    model {
        few = softwareSystem "Few" {
            properties {
                "c4studio.badges" "ASM-1, RSK-2"
            }
        }
        many = softwareSystem "Many" {
            properties {
                "c4studio.badges" "ASM-3, DEC-4, OPN-5"
            }
        }
        few -> many "Feeds" {
            properties {
                "c4studio.badges" "ASM-6"
            }
        }
    }
    views {
        systemLandscape V {
            include *
        }
        styles {
            element "Element" {
                properties {
                    "c4studio.badges.color" "#b3261e, DEC: #2443aa"
                }
            }
            element "Software System" {
                properties {
                    "c4studio.badges.color" "ASM: #E8741C"
                }
            }
            relationship "Relationship" {
                properties {
                    "c4studio.badges.color" "ASM: #E8741C"
                }
            }
        }
    }
}
""")
    assert sorted(_pills(svg)) == [
        ("#b3261e", "#ffffff", "OPN-5 +2"),
        ("#b3261e", "#ffffff", "RSK-2"),
        ("#e8741c", "#111827", "ASM-1"),
        ("#e8741c", "#111827", "ASM-6"),
    ]
    assert svg.index("RSK-2</text>") < svg.index("ASM-1</text>")
    assert "<title>OPN-5, DEC-4, ASM-3</title>" in svg


def _styled(shape: str, *settings: str, width: int = 0, height: int = 0) -> str:
    """``Start -> Box``, with a style for ``Start`` alone."""
    size = f"width {width}\n height {height}" if width else ""
    pairs = "\n".join(settings)
    return f"""
workspace {{
    model {{
        a = softwareSystem "Start" "What happened" "Odd"
        b = softwareSystem "Box"
        a -> b "Leads to"
    }}
    views {{
        systemLandscape V {{
            include *
            autoLayout lr
        }}
        styles {{
            element "Element" {{
                background #ffffff
                color #ffffff
            }}
            element "Odd" {{
                background #123456
                shape {shape}
                {size}
                properties {{
                    {pairs}
                }}
            }}
        }}
    }}
}}
"""


def _numbers(tag: str, *names: str) -> list[float]:
    return [float(re.search(rf' {n}="([^"]+)"', tag)[1]) for n in names]  # type: ignore[index]


def _start(svg: str) -> list[float]:
    """Where the one line starts."""
    path = re.search(r'<g class="c4-edge" [^>]*><path d="M ([\d.]+) ([\d.]+)', svg)
    assert path
    return [float(path[1]), float(path[2])]


BELOW = '"c4studio.label.position" "below"'


def test_a_circle_is_the_size_its_style_gives_with_the_text_under_it() -> None:
    svg = _draw(_styled("Circle", BELOW, width=44, height=44))
    ellipse = re.search(r"<ellipse[^>]*>", _node(svg, "a"))
    assert ellipse
    cx, cy, rx, ry = _numbers(ellipse[0], "cx", "cy", "rx", "ry")
    assert (rx, ry) == (22, 22)
    name = re.search(r"<text[^>]*>Start<", _node(svg, "a"))
    assert name
    x, y = _numbers(name[0], "x", "y")
    assert x == cx and y > cy + ry
    # White was chosen to be read on the box; on the canvas it is not.
    assert 'fill="#111827"' in name[0]
    # The line leaves the circle's edge, level with its middle.
    assert _start(svg) == [cx + rx, cy]


def test_a_name_that_does_not_fit_a_sized_circle_goes_under_it() -> None:
    def name_is_under(svg: str) -> bool:
        node = _node(svg, "a")
        ellipse = re.search(r"<ellipse[^>]*>", node)
        name = re.search(r"<text[^>]*>Start<", node)
        assert ellipse and name
        cy, ry = _numbers(ellipse[0], "cy", "ry")
        return _numbers(name[0], "y")[0] > cy + ry

    assert name_is_under(_draw(_styled("Circle", width=50, height=50)))
    assert not name_is_under(_draw(_styled("Circle", width=180, height=180)))
    assert not name_is_under(_draw(_styled("Circle")))
    inside = '"c4studio.label.position" "inside"'
    assert not name_is_under(_draw(_styled("Circle", inside, width=50, height=50)))


def test_any_shape_can_have_its_text_under_it() -> None:
    svg = _draw(_styled("Cylinder", BELOW))
    node = _node(svg, "a")
    cap = re.search(r"<ellipse[^>]*>", node)
    assert cap
    assert _numbers(cap[0], "rx") == [36]
    assert "What happened" in node


def test_a_line_from_the_bottom_starts_below_the_text() -> None:
    svg = _draw(_styled("Circle", BELOW).replace("autoLayout lr", "autoLayout tb"))
    last = re.search(r"<text[^>]*>What happened<", _node(svg, "a"))
    assert last
    assert _start(svg)[1] > _numbers(last[0], "y")[0]


@pytest.mark.parametrize(("size", "under"), [(0, True), (260, False)])
def test_a_diamond_holds_its_text_when_it_fits(size: int, under: bool) -> None:
    svg = _draw(_styled("Diamond", width=size, height=size))
    shape = re.search(r'<path d="M ([^"]*) Z"', _node(svg, "a"))
    name = re.search(r"<text[^>]*>Start<", _node(svg, "a"))
    assert shape and name
    points = [tuple(map(float, p.split())) for p in shape[1].split(" L ")]
    top, right, bottom, left = points
    assert right[0] - left[0] == bottom[1] - top[1] == (size or 56)
    assert (_numbers(name[0], "y")[0] > bottom[1]) is under
    # The line leaves from its right-hand point.
    assert _start(svg) == [*right]


def test_a_type_is_the_houses_own_words_the_elements_first() -> None:
    svg = _draw("""
workspace {
    model {
        a = softwareSystem "Clear payments" "" "Step"
        b = softwareSystem "Match" "" "Step" {
            properties {
                "c4studio.type" "[L5 function]"
            }
        }
        shop = softwareSystem "Shop" "" "Step" {
            web = container "Web" "" "Java"
        }
    }
    views {
        container shop V {
            include a b web
        }
        styles {
            element "Step" {
                properties {
                    "c4studio.type" "L4 function"
                }
            }
        }
    }
}
""")
    assert ">[L4 function]</text>" in _node(svg, "a")
    assert ">[L5 function]</text>" in _node(svg, "b")
    assert ">[Container: Java]</text>" in svg
    # The boundary round the web container has it too.
    assert "Software System" not in svg and " [L4 function]</tspan>" in svg


@pytest.mark.parametrize(
    "key", ["Context", "Containers", "Traceability", "Today", "Interim"]
)
def test_a_key_of_cues_says_nothing_twice(key: str) -> None:
    svg = _render("notation/workspace.dsl", key)
    legend = svg[svg.rindex('rx="6" fill="#ffffff"') :]
    said = re.findall(r'font-size="11"[^>]*>([^<]+)<', legend)
    assert said and len(set(said)) == len(said)


@pytest.mark.parametrize(
    "name", ["The settlement contract", "Monthly settlement file", "Fee contract"]
)
def test_a_documents_ring_is_clear_of_its_fold(name: str) -> None:
    node = _marked_box(
        '"c4studio.proposed" "true"',
        style='properties {\n"c4studio.shape" "Document"\n}',
        name=name,
    )
    page = re.search(r' d="M [\d.]+ [\d.]+ L ([\d.]+) ([\d.]+) L [\d.]+ ([\d.]+)', node)
    ring = re.search(r'<circle [^>]*cx="([\d.]+)" cy="([\d.]+)" r="2.75"', node)
    assert page and ring
    fold, _, foot = map(float, page.groups())
    # Left of the fold, or below it, with room to see between them.
    assert float(ring[1]) + 3.5 < fold - 3 or float(ring[2]) - 3.5 > foot + 3


@pytest.mark.parametrize("look", ["", '"c4studio.boundary.style" "zone"'])
def test_a_boundarys_type_can_be_left_out(look: str) -> None:
    def draw(*settings: str) -> str:
        properties = "\n".join([look, *settings])
        return _draw(f"""
workspace {{
    model {{
        group "Office" {{
            a = softwareSystem "A" "" "" {{
                web = container "Web" "Pages." "Java"
            }}
        }}
    }}
    views {{
        container a V {{
            include *
        }}
        styles {{
            element "Boundary" {{
                stroke #112233
                properties {{
                    {properties}
                }}
            }}
        }}
    }}
}}
""")

    off, own = '"c4studio.boundary.type" "false"', '"c4studio.type" "Service"'
    assert "[Software System]" in draw()
    assert "[Service]" in draw(own)
    for svg in (draw(off), draw(off, own)):
        assert "[Software System]" not in svg and "[Service]" not in svg
        assert "[Container: Java]" in svg


def test_more_tags_than_fit_a_row_take_another_uncut() -> None:
    shown = ["AI", "Secret", "Customer facing", "Restricted region"]
    workspace = """
workspace {
    properties {
        "c4studio.tags.protected" "AI, Secret, Customer facing"
    }
    model {
        a = softwareSystem "A" "What it does." "Secret,AI,Customer facing" {
            properties {
                "c4studio.tags.show" "Restricted region"
            }
        }
    }
    views {
        systemLandscape V {
            include *
        }
    }
}
"""
    node = _node(_draw(workspace, "V"), "a")
    rows = {text: y for _, y, text in _texts_in(node) if text in shown}
    assert list(rows) == shown
    assert len(set(rows.values())) == 2
    assert _texts_in(node)[-1][1] > max(rows.values()) + 10
    for x, width in re.findall(
        r'<rect x="([\d.]+)" y="[\d.]+" width="([\d.]+)" height="13"', node
    ):
        assert float(x) > 11 and float(x) + float(width) < 189


def test_what_a_highlight_leaves_out_is_faint_in_the_svg() -> None:
    workspace = load_workspace(SAMPLES / "notation/workspace.dsl")
    view = next(v for v in workspace.views if v.key == "Retiring")
    svg = render_view(workspace, view)
    assert '<g opacity="0.1">' in _node(svg, "hub")
    assert 'opacity="0.1"' not in _node(svg, "batch")
    assert ">Not highlighted<" in svg
    # A perspective is shown instead of the highlight, not over it.
    shown = render_view(workspace, view, perspective="Nothing")
    assert '<g opacity="0.1">' in _node(shown, "batch")
    assert ">Not highlighted<" not in shown


def test_a_badge_is_filled_outlined_or_dashed_by_its_prefix() -> None:
    svg = _draw("""
workspace {
    model {
        a = softwareSystem "A" {
            properties {
                "c4studio.badges" "ASM-1, OPN-2"
            }
        }
        b = softwareSystem "B" {
            properties {
                "c4studio.badges" "DEC-3"
            }
        }
        a -> b "Feeds" {
            properties {
                "c4studio.badges" "RSK-4"
            }
        }
    }
    views {
        systemLandscape V {
            include *
        }
        styles {
            element "Element" {
                properties {
                    "c4studio.badges.color" "#b3261e, ASM: #e8741c"
                    "c4studio.badges.style" "ASM: outline"
                }
            }
            element "Software System" {
                properties {
                    "c4studio.badges.style" "opn: dashed"
                }
            }
            relationship "Relationship" {
                properties {
                    "c4studio.badges.style" "outline"
                }
            }
        }
    }
}
""")

    def pill(text: str) -> dict[str, str]:
        found = re.search(rf"<rect ([^>]*)/><text ([^>]*)>{text}</text>", svg)
        assert found
        names = ("fill", "stroke", "stroke-dasharray")
        read = {n: re.search(rf'(?:^| ){n}="([^"]+)"', found[1]) for n in names}
        ink = re.search(r' fill="([^"]+)"', found[2])
        assert ink
        return {**{n: m[1] for n, m in read.items() if m}, "ink": ink[1]}

    # Orange cannot be read on white, so its text is dark.
    orange = {"fill": "#ffffff", "stroke": "#e8741c", "ink": "#111827"}
    red = {"fill": "#ffffff", "stroke": "#b3261e", "ink": "#b3261e"}
    assert pill("ASM-1") == orange
    assert pill("OPN-2") == {**red, "stroke-dasharray": "3 2"}
    assert pill("DEC-3") == {"fill": "#b3261e", "ink": "#ffffff"}
    assert pill("RSK-4") == red
