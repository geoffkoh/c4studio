"""The ``c4studio.*`` drawing keys: read once, reported when unusable (PP-363)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from c4studio.generators.flowchart import FlowchartGenerator
from c4studio.graph import notation
from c4studio.graph.react_flow import react_flow_graph
from c4studio.graph.view_graph import BOUNDARY_LEGEND, _boundary_legend_entry
from c4studio.languages.structurizr.dsl import parse_dsl, parse_dsl_file
from c4studio.lint import lint
from c4studio.models import Shape, Workspace


def _workspace(
    element_style: str = "", line_style: str = "", extra: str = ""
) -> Workspace:
    """``user -> shop``, with the bodies of the two catch-all rules."""
    return parse_dsl(f"""
workspace {{
    model {{
        user = person "User" "u"
        shop = softwareSystem "Shop" "s" {{
            tags "Mine"
        }}
        user -> shop "Orders from" "Web" "Flow"
    }}
    views {{
        systemContext shop Context {{
            include *
        }}
        styles {{
            element "Element" {{ {element_style} }}
            relationship "Relationship" {{ {line_style} }}
            {extra}
        }}
    }}
}}
""")


def _properties(**values: str) -> str:
    pairs = "\n".join(f'"c4studio.{k}" "{v}"' for k, v in values.items())
    return f"properties {{\n{pairs}\n}}"


def _node(workspace: Workspace, element_id: str = "shop") -> dict[str, Any]:
    graph = react_flow_graph(workspace, next(iter(workspace.views)))
    found: dict[str, Any] = next(
        n["data"] for n in graph["nodes"] if n["id"] == element_id
    )
    return found


def _edge(workspace: Workspace) -> dict[str, Any]:
    edge: dict[str, Any] = react_flow_graph(workspace, next(iter(workspace.views)))[
        "edges"
    ][0]
    return edge


def _found(workspace: Workspace) -> list[str]:
    return [d.message for d in lint(workspace) if d.code == "invalid-notation"]


def test_nothing_is_added_when_no_rule_asks() -> None:
    workspace = _workspace("strokeWidth 2", "thickness 2")
    assert "notation" not in _node(workspace)
    assert "notation" not in _edge(workspace)


@pytest.mark.parametrize(
    ("written", "drawn"), [("1.5", 1.5), (" 1.5 ", 1.5), ("4", 4), (".5", 0.5)]
)
def test_a_fractional_width_is_drawn(written: str, drawn: float) -> None:
    workspace = _workspace(
        "strokeWidth 1\n" + _properties(strokeWidth=written),
        "thickness 1\n" + _properties(thickness=written),
    )
    node, edge = _node(workspace), _edge(workspace)
    assert (node["strokeWidth"], node["notation"]) == (drawn, {"strokeWidth": drawn})
    assert (edge["thickness"], edge["notation"]) == (drawn, {"thickness": drawn})
    assert not _found(workspace)
    # Structurizr reads the whole number beside it.
    assert workspace.views.configuration.styles.element_styles[0].stroke_width == 1


def test_a_later_rules_standard_width_wins_it_back() -> None:
    workspace = _workspace(
        _properties(strokeWidth="1.5"), extra='element "Mine" { strokeWidth 4 }'
    )
    assert _node(workspace)["strokeWidth"] == 4
    assert "notation" not in _node(workspace)
    assert _node(workspace, "user")["strokeWidth"] == 1.5


@pytest.mark.parametrize("written", ["thin", "0", "-1", "21", "1,5", ""])
def test_a_width_it_cannot_use_is_ignored_and_reported(written: str) -> None:
    workspace = _workspace(
        "strokeWidth 2\n" + _properties(strokeWidth=written),
        _properties(thickness=written),
    )
    assert _node(workspace)["strokeWidth"] == 2
    assert "thickness" not in _edge(workspace)
    messages = _found(workspace)
    assert len(messages) == 2
    assert "element style 'Element': c4studio.strokeWidth" in messages[0]
    assert "relationship style 'Relationship': c4studio.thickness" in messages[1]


def test_a_theme_files_values_are_checked_too(tmp_path: Path) -> None:
    rule = {"tag": "Element", "properties": {"c4studio.strokeWidth": "wide"}}
    theme = json.dumps({"elements": [rule]})
    (tmp_path / "house.json").write_text(theme, encoding="utf-8")
    path = tmp_path / "w.dsl"
    path.write_text(
        'workspace { model { a = softwareSystem "A" "a" } '
        'views { theme "house.json" } }',
        encoding="utf-8",
    )
    assert len(_found(parse_dsl_file(path))) == 1


@pytest.mark.parametrize("written", ["1.5", '"1.5"'])
def test_a_fraction_in_the_standard_keyword_is_reported(written: str) -> None:
    """It was read as 1, the ``.5`` skipped without a word."""
    workspace = _workspace(
        f"strokeWidth {written}\nbackground #ffffff",
        f"thickness {written}\ncolor #111111",
    )
    codes = [d.code for d in workspace.diagnostics]
    assert codes == ["fractional-width", "fractional-width"]
    assert "'1.5'" in workspace.diagnostics[0].message
    assert "c4studio.strokeWidth" in workspace.diagnostics[0].message
    assert "strokeWidth" not in _node(workspace)
    # What follows on the next line is still read.
    assert _node(workspace)["background"] == "#ffffff"
    assert _edge(workspace)["color"] == "#111111"


def _boundaries(styles: str, view: str = "container shop V") -> dict[str, Any]:
    """The boundaries of a view of one shop, by label, and its legend."""
    workspace = parse_dsl(f"""
workspace {{
    model {{
        properties {{
            "structurizr.groupSeparator" "/"
        }}
        enterprise "Bank" {{
            shop = softwareSystem "Shop" "s" {{
                tags "Mine"
                group "Net" {{
                    group "Inner" {{
                        web = container "Web" "w" "React" {{
                            part = component "Part" "p" "TS"
                        }}
                    }}
                }}
                db = container "Orders" "o" "SQL"
            }}
        }}
        web -> db "Reads"
        live = deploymentEnvironment "Live" {{
            deploymentNode "Host" "h" "Linux" "Machine" {{
                containerInstance web
            }}
        }}
    }}
    views {{
        {view} {{
            include *
        }}
        styles {{
            {styles}
        }}
    }}
}}
""")
    graph = react_flow_graph(workspace, next(iter(workspace.views)))
    found = {
        n["data"]["label"]: n["data"]
        for n in graph["nodes"]
        if n["data"]["kind"] == "boundary"
    }
    return {**found, "legend": graph["legend"], "lint": lint(workspace)}


def test_box_rules_never_reach_a_boundary() -> None:
    drawn = _boundaries("""
        element "Element" { background #111111 }
        element "Software System" { stroke #222222 }
    """)
    assert "background" not in drawn["Shop"]
    assert "stroke" not in drawn["Shop"]
    assert [e["label"] for e in drawn["legend"] if e.get("shape") == "Boundary"] == [
        "Boundary"
    ]


@pytest.mark.parametrize(
    ("tag", "styled", "view"),
    [
        ("Boundary", {"Shop"}, "container shop V"),
        ("Boundary:SoftwareSystem", {"Shop"}, "container shop V"),
        ("Boundary:Container", {"Web"}, "component web V"),
        ("Boundary:Enterprise", {"Bank"}, "systemLandscape V"),
        ("Mine", {"Shop"}, "container shop V"),
        ("Group", {"Net", "Inner"}, "container shop V"),
        ("Group:Inner", {"Inner"}, "container shop V"),
        ("Group:Net/Inner", {"Inner"}, "container shop V"),
        ("Group:In*", {"Inner"}, "container shop V"),
        ("Group:Net*", {"Net", "Inner"}, "container shop V"),
        ("Group:Net/*", {"Inner"}, "container shop V"),
        ("Machine", {"Host"}, 'deployment shop "Live" V'),
    ],
)
def test_a_boundary_is_styled_by_its_tags(
    tag: str, styled: set[str], view: str
) -> None:
    drawn = _boundaries(f'element "{tag}" {{ stroke #123456 }}', view)
    boundaries = {k: v for k, v in drawn.items() if k not in ("legend", "lint")}
    assert {k for k, v in boundaries.items() if v.get("stroke") == "#123456"} == styled
    rows = [e for e in drawn["legend"] if e.get("shape") == "Boundary"]
    assert {"stroke": "#123456", "label": tag}.items() <= next(
        r for r in rows if r["label"] == tag
    ).items()
    assert not [d for d in drawn["lint"] if d.code == "unused-style"]


def test_a_wildcard_is_between_every_group_and_one() -> None:
    drawn = _boundaries("""
        element "Group:Inner" { stroke #333333 }
        element "Group:Inn*" { stroke #222222
            background #bbbbbb
        }
        element "Group:I*" { background #aaaaaa
            color #444444
        }
        element "Group" { stroke #111111
            color #555555
        }
        element "Group:Other*" { stroke #666666 }
        element "Sh*" { stroke #777777 }
    """)
    inner = drawn["Inner"]
    colours = (inner["stroke"], inner["background"], inner["textColor"])
    assert colours == ("#333333", "#bbbbbb", "#444444")
    assert drawn["Net"]["stroke"] == "#111111"
    assert "stroke" not in drawn["Shop"]
    unused = [d.message for d in drawn["lint"] if d.code == "unused-style"]
    assert len(unused) == 2
    assert "'Group:Other*'" in unused[0] and "'Sh*'" in unused[1]


def test_a_boundarys_rules_go_from_its_tags_to_its_type() -> None:
    drawn = _boundaries("""
        element "Boundary:SoftwareSystem" { stroke #333333 }
        element "Boundary" { stroke #222222
            background #eeeeee
        }
        element "Mine" { stroke #111111
            color #444444
        }
    """)["Shop"]
    assert (drawn["stroke"], drawn["background"]) == ("#333333", "#eeeeee")
    assert drawn["textColor"] == "#444444"


def test_fill_opacity_and_label_position() -> None:
    drawn = _boundaries("""
        element "Boundary" {
            properties {
                "c4studio.fill.opacity" "0.3"
                "c4studio.boundary.label" "Top-Left"
            }
        }
    """)
    assert drawn["Shop"]["notation"] == {
        "fillOpacity": 0.3,
        "boundaryLabel": "top-left",
    }


@pytest.mark.parametrize("written", ["1.1", "-0.1", "30%", "faint"])
def test_a_fill_opacity_it_cannot_use(written: str) -> None:
    workspace = _workspace(
        f'properties {{\n"c4studio.fill.opacity" "{written}"\n'
        '"c4studio.boundary.label" "middle"\n}'
    )
    assert "notation" not in _node(workspace)
    assert [
        "fill.opacity" in m or "boundary.label" in m for m in _found(workspace)
    ] == [
        True,
        True,
    ]


def test_an_unused_boundary_tag_is_still_reported() -> None:
    drawn = _boundaries('element "Group:Nowhere" { stroke #123456 }')
    assert [d.code for d in drawn["lint"] if d.code == "unused-style"]


def test_a_zone_is_a_boundary_style_and_has_its_own_legend_row() -> None:
    drawn = _boundaries("""
        element "Group" {
            properties {
                "c4studio.boundary.style" "zone"
            }
        }
        element "Group:Inner" {
            properties {
                "c4studio.boundary.style" "outline"
            }
        }
    """)
    assert drawn["Net"]["notation"] == {"boundaryStyle": "zone"}
    assert drawn["Inner"]["notation"] == {"boundaryStyle": "outline"}
    rows = [e for e in drawn["legend"] if e.get("shape") == "Boundary"]
    assert [(r["label"], r.get("notation")) for r in rows] == [
        ("Boundary", None),
        ("Group", {"boundaryStyle": "zone"}),
        ("Group:Inner", {"boundaryStyle": "outline"}),
    ]


@pytest.mark.parametrize("kind", ["filled", "open", "hollow", "none"])
def test_an_arrowhead_reaches_the_line_and_its_legend_row(kind: str) -> None:
    workspace = _workspace(line_style=_properties(arrowhead=kind.title()))
    assert _edge(workspace)["notation"] == {"arrowhead": kind}
    legend = react_flow_graph(workspace, next(iter(workspace.views)))["legend"]
    rows = [e for e in legend if e["kind"] == "relationship"]
    assert [r["notation"] for r in rows] == [{"arrowhead": kind}]
    assert not _found(workspace)


def test_an_unknown_arrowhead_is_reported() -> None:
    workspace = _workspace(line_style=_properties(arrowhead="diamond"))
    assert "notation" not in _edge(workspace)
    assert "one of filled, open, hollow, none" in _found(workspace)[0]


def _marked(element: str = "", line: str = "") -> Workspace:
    """``user -> shop.web``, with the bodies of web's and the line's properties."""
    return parse_dsl(f"""
workspace {{
    model {{
        user = person "User" "u"
        shop = softwareSystem "Shop" "s" {{
            group "Net" {{
                web = container "Web" "w" "React" {{
                    properties {{
                        {element}
                    }}
                }}
            }}
        }}
        user -> web "Orders from" {{
            properties {{
                {line}
            }}
        }}
        live = deploymentEnvironment "Live" {{
            deploymentNode "Host" "h" "Linux" {{
                one = containerInstance web
                two = containerInstance web {{
                    properties {{
                        "c4studio.badges" "MINE-1"
                    }}
                }}
            }}
        }}
    }}
    views {{
        container shop Containers {{
            include *
        }}
        systemContext shop Context {{
            include *
        }}
        deployment shop "Live" Live {{
            include *
        }}
    }}
}}
""")


def _graph(
    workspace: Workspace, key: str, collapse: set[str] | None = None
) -> dict[str, Any]:
    view = next(v for v in workspace.views if v.key == key)
    return react_flow_graph(workspace, view, collapse=collapse)


def test_badges_reach_the_box_and_the_line() -> None:
    workspace = _marked(
        '"c4studio.badges" " OPN-1, , ASM-2,OPN-1 "', '"c4studio.badges" "RSK-3"'
    )
    graph = _graph(workspace, "Containers")
    web = next(n for n in graph["nodes"] if n["data"]["label"] == "Web")
    assert web["data"]["marks"] == {"badges": ["OPN-1", "ASM-2"]}
    assert graph["edges"][0]["marks"] == {"badges": ["RSK-3"]}
    assert not _found(workspace)
    # A drawing setting, so not among the facts the details card lists.
    assert "properties" not in web["data"]


def test_a_line_that_stands_for_others_has_no_badges() -> None:
    workspace = _marked(line='"c4studio.badges" "RSK-3"')
    assert "marks" not in _graph(workspace, "Context")["edges"][0]
    graph = _graph(workspace, "Containers")
    group = next(n["id"] for n in graph["nodes"] if n["data"]["label"] == "Net")
    collapsed = _graph(workspace, "Containers", {group})
    assert "marks" not in collapsed["edges"][0]


def test_an_instance_shows_its_containers_badges_or_its_own() -> None:
    graph = _graph(_marked('"c4studio.badges" "OPN-1"'), "Live")
    badges = [
        n["data"]["marks"]["badges"] for n in graph["nodes"] if "marks" in n["data"]
    ]
    assert sorted(badges) == [["MINE-1"], ["OPN-1"]]


def test_empty_badges_are_reported_where_they_are() -> None:
    workspace = _marked('"c4studio.badges" " , "', '"c4studio.badges" ""')
    found = [d for d in lint(workspace) if d.code == "invalid-notation"]
    assert len(found) == 2
    assert found[0].message.startswith("Web: c4studio.badges ' , '")
    assert "user -> web: c4studio.badges ''" in found[1].message


def test_the_badge_colour_is_a_style() -> None:
    prop = _properties(**{"badges.color": "#ABCDEF"})
    workspace = _workspace(prop, prop)
    assert _node(workspace)["notation"] == {"badgesColor": "#abcdef"}
    assert _edge(workspace)["notation"] == {"badgesColor": "#abcdef"}
    wrong = _properties(**{"badges.color": "red"})
    assert len(_found(_workspace(wrong, wrong))) == 2


@pytest.mark.parametrize(
    ("written", "read"),
    [
        ("?", {"state": "?"}),
        ("Hourglass", {"state": "hourglass"}),
        ("~", {"change": "~"}),
        ("+, cross", {"change": "+", "state": "cross"}),
    ],
)
def test_a_glyph_goes_in_its_corner(written: str, read: dict[str, str]) -> None:
    workspace = _marked(f'"c4studio.glyph" "{written}"')
    web = next(
        n
        for n in _graph(workspace, "Containers")["nodes"]
        if n["data"]["label"] == "Web"
    )
    assert web["data"]["marks"] == {"glyph": read}
    assert not _found(workspace)


@pytest.mark.parametrize("written", ["star", "", "+, -", "?, star"])
def test_a_glyph_it_does_not_know_is_reported(written: str) -> None:
    workspace = _marked(f'"c4studio.glyph" "{written}"')
    nodes = _graph(workspace, "Containers")["nodes"]
    assert not [n for n in nodes if "marks" in n["data"]]
    assert "Web: c4studio.glyph" in _found(workspace)[0]


def test_a_shape_of_our_own_stands_in_for_the_plain_one() -> None:
    workspace = _workspace("shape Box\n" + _properties(shape="pill"))
    assert _node(workspace)["shape"] == "Pill"
    assert not _found(workspace)
    # Structurizr still gets the shape it knows.
    assert "([" in FlowchartGenerator(workspace).generate_view(
        next(iter(workspace.views))
    )
    style = workspace.views.configuration.styles.element_styles[0]
    assert style.shape is Shape.BOX


def test_a_later_plain_shape_wins_it_back() -> None:
    workspace = _workspace(
        _properties(shape="Pill"), extra='element "Mine" { shape Hexagon }'
    )
    assert _node(workspace)["shape"] == "Hexagon"
    assert _node(workspace, "user")["shape"] == "Pill"


def test_a_shape_nobody_has_is_reported_and_the_plain_one_drawn() -> None:
    workspace = _workspace("shape Box\n" + _properties(shape="Star"))
    assert _node(workspace)["shape"] == "Box"
    assert "Pill" in _found(workspace)[0]


def test_only_a_shape_that_holds_others_reaches_a_boundary() -> None:
    """A system drawn as a pill is a plain boundary once it is opened."""

    def boundary(shape: str) -> dict[str, Any]:
        workspace = parse_dsl(f"""
workspace {{
    model {{
        shop = softwareSystem "Shop" "" "Mine" {{
            container "Web"
        }}
    }}
    views {{
        container shop V {{
            include *
        }}
        styles {{
            element "Mine" {{
                {_properties(shape=shape)}
            }}
        }}
    }}
}}
""")
        graph = _graph(workspace, "V")
        found: dict[str, Any] = next(
            n["data"] for n in graph["nodes"] if n["data"]["label"] == "Shop"
        )
        return found

    assert "notation" not in boundary("Pill")
    assert "matchedStyles" not in boundary("Pill")
    assert boundary("Node")["notation"] == {"shape": "Node"}


def test_a_boundary_with_only_a_badge_colour_keeps_the_plain_legend_row() -> None:
    """The row explains the box, and the box is the plain dashed one."""
    row = _boundary_legend_entry({"notation": {"badgesColor": "#123456"}})
    assert row == {"kind": "element", **BOUNDARY_LEGEND}
    styled = _boundary_legend_entry({"notation": {"shape": "Node"}, "styleTag": "M"})
    assert styled["label"] == "M"


def test_a_hatch_is_in_the_legend_and_a_later_rule_can_undo_it() -> None:
    workspace = _workspace(
        _properties(**{"fill.pattern": "Hatch"}),
        extra=f'element "Mine" {{ {_properties(**{"fill.pattern": "none"})} }}',
    )
    assert _node(workspace, "user")["notation"] == {"fillPattern": "hatch"}
    assert _node(workspace)["notation"] == {"fillPattern": "none"}
    legend = _graph(workspace, "Context")["legend"]
    row = next(r for r in legend if r["label"] == "Person")
    assert row["notation"] == {"fillPattern": "hatch"}


def test_the_tags_to_show_are_one_or_two() -> None:
    workspace = _marked('"c4studio.tags.show" "SaaS, on-prem"')
    web = next(
        n
        for n in _graph(workspace, "Containers")["nodes"]
        if n["data"]["label"] == "Web"
    )
    assert web["data"]["marks"] == {"tags": ["SaaS", "on-prem"]}
    assert not _found(workspace)
    assert "one or two" in _found(_marked('"c4studio.tags.show" "a, b, c"'))[0]


@pytest.mark.parametrize(
    ("written", "shown"),
    [("true", "web"), ("REQ-014", "REQ-014"), ("false", None)],
)
def test_the_identifier_to_print(written: str, shown: str | None) -> None:
    workspace = _marked(f'"c4studio.label.id" "{written}"')
    data = next(
        n["data"]
        for n in _graph(workspace, "Containers")["nodes"]
        if n["data"]["label"] == "Web"
    )
    assert data.get("marks", {}).get("labelId") == shown
    assert not _found(workspace)


def test_an_instance_prints_its_containers_identifier() -> None:
    """Not its own, which nobody wrote: unless it is the one that asks."""
    workspace = parse_dsl("""
workspace {
    model {
        shop = softwareSystem "Shop" {
            web = container "Web" {
                properties {
                    "c4studio.label.id" "true"
                }
            }
        }
        deploymentEnvironment "Live" {
            deploymentNode "One" {
                containerInstance web
            }
            deploymentNode "Two" {
                second = containerInstance web {
                    properties {
                        "c4studio.label.id" "true"
                    }
                }
            }
        }
    }
    views {
        deployment shop "Live" D {
            include *
        }
    }
}
""")
    printed = [
        n["data"]["marks"]["labelId"]
        for n in _graph(workspace, "D")["nodes"]
        if n["data"]["label"] == "Web"
    ]
    assert sorted(printed) == ["second", "web"]


def test_proposed_is_true_or_false() -> None:
    def marks(written: str) -> Any:
        workspace = _marked(f'"c4studio.proposed" "{written}"')
        nodes = _graph(workspace, "Containers")["nodes"]
        data = next(n["data"] for n in nodes if n["data"]["label"] == "Web")
        return data.get("marks"), _found(workspace)

    assert marks("True") == ({"proposed": True}, [])
    assert marks("false") == (None, [])
    assert "true or false" in marks("maybe")[1][0]


def _line_marks(*properties: str) -> tuple[Any, list[str]]:
    """What a relationship with ``properties`` has drawn on it, and findings."""
    workspace = parse_dsl(f"""
workspace {{
    model {{
        a = softwareSystem "A" "One."
        b = softwareSystem "B" "Two."
        a -> b "Uses" "HTTP" {{
            properties {{
                {chr(10).join(properties)}
            }}
        }}
    }}
    views {{
        systemLandscape V {{
            include *
        }}
    }}
}}
""")
    [edge] = _graph(workspace, "V")["edges"]
    return edge.get("marks"), _found(workspace)


def test_the_initiator_is_one_of_the_two_ends() -> None:
    assert _line_marks('"c4studio.initiator" "Target"') == ({"initiator": "target"}, [])
    marks, found = _line_marks('"c4studio.initiator" "both"')
    assert not marks and "source, target" in found[0]


def test_a_line_takes_the_signs_an_element_does() -> None:
    marks, found = _line_marks('"c4studio.glyph" "+, hourglass"')
    assert marks == {"glyph": {"change": "+", "state": "hourglass"}}
    assert not found
    marks, found = _line_marks('"c4studio.glyph" "star"')
    assert not marks and "hourglass" in found[0]


def test_a_label_colour_is_a_colour_or_the_lines() -> None:
    workspace = parse_dsl("""
workspace {
    model {
        a = softwareSystem "A" "One."
        b = softwareSystem "B" "Two."
        a -> b "Uses" "HTTP"
    }
    views {
        systemLandscape V {
            include *
        }
        styles {
            relationship "Relationship" {
                properties {
                    "c4studio.label.color" "red"
                }
            }
        }
    }
}
""")
    assert "or line for the line's own" in _found(workspace)[0]


_REFERENCES = """
workspace {
    model {
        group "Core" {
            a = softwareSystem "A" "One."
            b = softwareSystem "B" "Two."
        }
        c = softwareSystem "C" "Three."
        d = softwareSystem "D" "Four."
        a -> c "Reads" "SQL"
        b -> c "Writes" "SQL"
        d -> c "Audits" "HTTP" {
            properties {
                "c4studio.ref" "4"
                "volume" "40 a second"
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


def test_the_key_lists_a_numbered_line_with_its_facts() -> None:
    [note] = _graph(parse_dsl(_REFERENCES), "V")["notes"]
    assert note == {
        "marker": 4,
        "reference": True,
        "relationships": [
            {
                "source": "D",
                "target": "C",
                "description": "Audits",
                "technology": "HTTP",
                "properties": {"volume": "40 a second"},
            }
        ],
    }


def test_merged_lines_number_on_from_the_references() -> None:
    workspace = parse_dsl(_REFERENCES)
    view = next(iter(workspace.views))
    group = next(
        n["id"]
        for n in _graph(workspace, "V")["nodes"]
        if n["data"].get("boundaryLabel") == "Group"
    )
    graph = react_flow_graph(workspace, view, collapse={group})
    assert [(n["marker"], n.get("reference")) for n in graph["notes"]] == [
        (4, True),
        (5, None),
    ]
    assert "2 relationships [5]" in {e["label"] for e in graph["edges"]}


@pytest.mark.parametrize("written", ["0", "100", "1.5", "one", "²"])
def test_a_reference_is_a_small_whole_number(written: str) -> None:
    marks, found = _line_marks(f'"c4studio.ref" "{written}"')
    assert not marks and "from 1 to 99" in found[0]


_CUES = """
workspace {
    model {
        a = softwareSystem "A" "One." {
            tags "New" "In scope"
        }
        b = softwareSystem "B" "Two." {
            tags "In scope"
        }
        a -> b "Uses" "HTTP" "Late"
    }
    views {
        systemLandscape V {
            include *
            properties {
                "c4studio.legend.mode" "MODE"
            }
        }
        styles {
            element "Element" {
                background #ffffff
            }
            element "In scope" {
                properties {
                    "c4studio.strokeWidth" "4"
                    "c4studio.legend" "In scope"
                }
            }
            element "New" {
                background #93abee
                properties {
                    "c4studio.legend" "Introduced here"
                }
            }
            element "Retiring" {
                border Dashed
                properties {
                    "c4studio.legend" "On its way out"
                }
            }
            relationship "Late" {
                style Dotted
                properties {
                    "c4studio.legend" "Overnight"
                }
            }
        }
    }
}
"""


def test_a_key_of_cues_has_a_row_per_rule_in_use_showing_only_that_rule() -> None:
    legend = _graph(parse_dsl(_CUES.replace("MODE", "cues")), "V")["legend"]
    assert [row["label"] for row in legend] == [
        "In scope",
        "Introduced here",
        "Overnight",
    ]
    scope, new, late = legend
    assert scope["strokeWidth"] == 4 and "colour" not in scope
    assert new["colour"] == "#93abee" and "strokeWidth" not in new
    assert late["lineStyle"] == "dotted" and "colour" not in late
    assert late["notation"] == {"arrowhead": "none"}


def test_the_key_is_otherwise_one_row_per_look() -> None:
    legend = _graph(parse_dsl(_CUES.replace("MODE", "styles")), "V")["legend"]
    assert (
        legend
        == _graph(parse_dsl(_CUES.replace("legend.mode", "legend.none")), "V")["legend"]
    )
    assert not any(row.get("cue") for row in legend)


def test_an_unknown_key_mode_is_reported() -> None:
    [found] = _found(parse_dsl(_CUES.replace("MODE", "rules")))
    assert "view 'V'" in found and "styles, cues" in found


@pytest.mark.parametrize(
    ("value", "read"),
    [
        ("#B3261E", "#b3261e"),
        ("ASM: #E8741C", {"ASM": "#e8741c"}),
        ("#b3261e, ASM:#e8741c", {"": "#b3261e", "ASM": "#e8741c"}),
        ("ASM", None),
        ("ASM: orange", None),
        (": #e8741c", None),
        ("#b3261e,", None),
    ],
)
def test_badge_colours(value: str, read: object) -> None:
    assert notation.BADGES_COLOUR.read(value) == read


@pytest.mark.parametrize(
    ("styled", "own", "drawn"),
    [
        ("cross", None, {"state": "cross"}),
        (None, "+", {"change": "+"}),
        ("cross", "hourglass", {"state": "hourglass"}),
        ("cross", "-", {"state": "cross", "change": "-"}),
        ("cross", "none", None),
        ("none", "~", {"change": "~"}),
        ("none", None, None),
    ],
)
def test_an_elements_sign_wins_over_its_styles(
    styled: str | None, own: str | None, drawn: dict[str, str] | None
) -> None:
    def body(value: str | None) -> str:
        return _properties(glyph=value) if value else ""

    payload = react_flow_graph(
        workspace := parse_dsl(f"""
workspace {{
    model {{
        a = softwareSystem "A" {{ {body(own)} }}
        b = softwareSystem "B"
        a -> b "Calls" {{ {body(own)} }}
    }}
    views {{
        systemLandscape V {{ include * }}
        styles {{
            element "Element" {{ {body(styled)} }}
            relationship "Relationship" {{ {body(styled)} }}
        }}
    }}
}}
"""),
        workspace.views[0],
    )
    node = next(n["data"] for n in payload["nodes"] if n["id"] == "a")
    [edge] = payload["edges"]
    for item in (node, edge):
        assert item.get("marks", {}).get("glyph") == drawn
        assert "glyph" not in item.get("notation", {})


def test_a_rule_that_only_gives_a_sign_has_it_in_the_key() -> None:
    workspace = parse_dsl("""
workspace {
    model {
        a = softwareSystem "A" "" "Going"
    }
    views {
        systemLandscape V {
            include *
            properties {
                "c4studio.legend.mode" "cues"
            }
        }
        styles {
            element "Going" {
                properties {
                    "c4studio.glyph" "cross"
                    "c4studio.legend" "Retiring"
                }
            }
        }
    }
}
""")
    [row] = react_flow_graph(workspace, workspace.views[0])["legend"]
    assert row["label"] == "Retiring"
    assert row["notation"] == {"glyph": {"state": "cross"}}


@pytest.mark.parametrize(
    ("whole", "view", "drawn"),
    [
        ("", "+, ~, -", {"state": "cross"}),
        ("cross, +", "", None),
        ("cross, +", "none", {"state": "cross", "change": "+"}),
        ("", "plus", {"state": "cross", "change": "+"}),
    ],
)
def test_a_view_hides_signs(
    whole: str, view: str, drawn: dict[str, str] | None
) -> None:
    def hide(value: str) -> str:
        return _properties(**{"glyphs.hide": value}) if value else ""

    workspace = parse_dsl(f"""
workspace {{
    {hide(whole)}
    model {{
        a = softwareSystem "A" {{ {_properties(glyph="+")} }}
        b = softwareSystem "B"
        a -> b "Calls" {{ {_properties(glyph="+")} }}
    }}
    views {{
        systemLandscape V {{
            include *
            {hide(view)}
        }}
        styles {{
            element "Element" {{ {_properties(glyph="cross")} }}
            relationship "Relationship" {{ {_properties(glyph="cross")} }}
        }}
    }}
}}
""")
    payload = react_flow_graph(workspace, workspace.views[0])
    node = next(n["data"] for n in payload["nodes"] if n["id"] == "a")
    [edge] = payload["edges"]
    for item in (node, edge):
        assert item.get("marks", {}).get("glyph") == drawn


def test_a_hidden_sign_is_not_in_the_key() -> None:
    def legend(hidden: str) -> list[str]:
        settings = {"legend.mode": "cues", "glyphs.hide": hidden}
        workspace = parse_dsl(f"""
workspace {{
    model {{
        a = softwareSystem "A" "" "New,Going"
    }}
    views {{
        systemLandscape V {{
            include *
            {_properties(**settings)}
        }}
        styles {{
            element "New" {{ {_properties(glyph="+", legend="Added")} }}
            element "Going" {{
                background #eeeeee
                {_properties(glyph="cross", legend="Retiring")}
            }}
        }}
    }}
}}
""")
        rows = react_flow_graph(workspace, workspace.views[0])["legend"]
        return [row["label"] for row in rows]

    assert legend("none") == ["Added", "Retiring"]
    # The row for a colour stays; the one for the sign alone has nothing.
    assert legend("+, cross") == ["Retiring"]


def test_mermaid_has_the_same_type_line() -> None:
    workspace = _workspace(_properties(type="L4 function"))
    chart = FlowchartGenerator(workspace).generate_view(workspace.views[0])
    assert "Shop<br/>[L4 function]" in chart


def _captions(*rules: tuple[str, str]) -> list[dict[str, Any]]:
    """The key of cues where each ``(selector, body)`` rule says "Shared"."""
    tags = ",".join(f"T{i}" for i in range(len(rules)))
    written = "\n".join(
        f'{kind} "T{i}" {{\n{body}\n{_properties(legend="Shared")}\n}}'
        for i, (kind, body) in enumerate(rules)
    )
    workspace = parse_dsl(f"""
workspace {{
    model {{
        a = softwareSystem "A" "" "{tags}"
        b = softwareSystem "B"
        a -> b "Calls" "" "{tags}"
    }}
    views {{
        systemLandscape V {{
            include *
            {_properties(**{"legend.mode": "cues"})}
        }}
        styles {{
            {written}
        }}
    }}
}}
""")
    legend: list[dict[str, Any]] = react_flow_graph(workspace, workspace.views[0])[
        "legend"
    ]
    return legend


def test_rules_with_one_caption_are_one_row_with_each_swatch() -> None:
    [row] = _captions(
        ("element", "strokeWidth 4"),
        ("element", "background #eeeeee"),
        ("relationship", "thickness 4"),
        ("element", "background #eeeeee"),
    )
    assert (row["label"], row["strokeWidth"]) == ("Shared", 4)
    fill, line = row["also"]
    assert fill["colour"] == "#eeeeee" and "strokeWidth" not in fill
    assert (line["kind"], line["thickness"]) == ("relationship", 4)


def test_mermaid_leaves_a_boundarys_type_out_too() -> None:
    def chart(value: str) -> str:
        workspace = parse_dsl(f"""
workspace {{
    model {{
        a = softwareSystem "A" {{
            container "Web"
        }}
    }}
    views {{
        container a V {{
            include *
        }}
        styles {{
            element "Boundary" {{ {_properties(**{"boundary.type": value})} }}
        }}
    }}
}}
""")
        return FlowchartGenerator(workspace).generate_view(workspace.views[0])

    assert "A<br/>[Software System]" in chart("true")
    assert "[Software System]" not in chart("false")


@pytest.mark.parametrize(
    ("own", "asked", "shown"),
    [
        ("", "SaaS, on-prem", ["SaaS", "on-prem"]),
        # Carried, so shown, first, and in the workspace's order.
        ("Secret,Other,AI", "", ["AI", "Secret"]),
        ("Secret,AI", "SaaS, on-prem", ["AI", "Secret", "SaaS", "on-prem"]),
        # Asked for by name, it counts as protected and shows once.
        ("AI", "SaaS, AI, on-prem", ["AI", "SaaS", "on-prem"]),
        ("", "SaaS, EUC, on-prem", ["EUC", "SaaS", "on-prem"]),
        ("ai", "", None),
        ("AI", "a, b, c", ["AI"]),
        ("", "a, b, c", None),
    ],
)
def test_protected_tags_come_first_and_do_not_count(
    own: str, asked: str, shown: list[str] | None
) -> None:
    written = _properties(**{"tags.show": asked}) if asked else ""
    workspace = parse_dsl(f"""
workspace {{
    {_properties(**{"tags.protected": "AI, EUC, Secret"})}
    model {{
        a = softwareSystem "A" "" "{own}" {{
            {written}
            web = container "Web" "" "" "{own}" {{ {written} }}
        }}
        deploymentEnvironment "Live" {{
            deploymentNode "Host" "" "" "{own}" {{ containerInstance web }}
        }}
    }}
    views {{
        systemLandscape L {{
            include *
        }}
        container a C {{
            include *
        }}
        deployment a "Live" D {{
            include *
        }}
    }}
}}
""")
    for key in "LCD":
        view = next(v for v in workspace.views if v.key == key)
        for node in react_flow_graph(workspace, view)["nodes"]:
            tags = node["data"].get("marks", {}).get("tags")
            # A boundary has no row for them.
            expected = None if node["data"]["kind"] == "boundary" else shown
            assert tags == expected, (key, node["id"])
    assert len(_found(workspace)) == (2 if asked == "a, b, c" else 0)


def test_no_protected_tags_is_a_mistake() -> None:
    workspace = parse_dsl(
        f"workspace {{ {_properties(**{'tags.protected': ' , '})}\n model {{ }} }}"
    )
    assert "c4studio.tags.protected" in _found(workspace)[0]


@pytest.mark.parametrize(
    ("asked", "lit", "lines"),
    [
        ("web", {"web"}, set()),
        ("Web, Database", {"web", "db"}, {"Reads", "Writes"}),
        ("tag:Going", {"web"}, set()),
        # A line is lit with its ends, but not another between them.
        ("tag:Old line", {"web", "db"}, {"Writes"}),
        # A boundary, or a group, keeps what it holds.
        ("group:Store", {"db", "Store"}, set()),
        ("a", {"a", "web", "db", "Store"}, {"Reads", "Writes"}),
        ("tag:Going, bank", {"web", "bank"}, {"Pays"}),
        ("none", None, None),
        # Nothing by that name here: the view is left as it is.
        ("nobody", None, None),
        ("tag:Absent", None, None),
    ],
)
def test_a_highlight_fades_the_rest(
    asked: str, lit: set[str] | None, lines: set[str] | None
) -> None:
    workspace = _highlighted(_properties(highlight=asked))
    payload = react_flow_graph(workspace, workspace.views[0])
    names = {
        n["id"]: n["data"]["label"] if "groupPath" in n["data"] else n["id"]
        for n in payload["nodes"]
    }
    shown = {names[n["id"]] for n in payload["nodes"] if "muted" not in n["data"]}
    drawn = {e["label"] for e in payload["edges"] if "muted" not in e}
    everything = {"a", "web", "db", "Store", "bank"}
    assert shown == (everything if lit is None else lit)
    assert drawn == ({"Reads", "Writes", "Pays"} if lines is None else lines)
    rows = [row["label"] for row in payload["legend"]]
    assert rows.count("Not highlighted") == (0 if lit is None else 1)
    # Its own rows stay: what is lit has the colours it always had.
    assert len(rows) > 1
    assert bool(_found(workspace)) == (asked in ("nobody", "tag:Absent"))


def _highlighted(view: str, whole: str = "") -> Workspace:
    return parse_dsl(f"""
workspace {{
    {whole}
    model {{
        bank = softwareSystem "Bank"
        a = softwareSystem "A" {{
            web = container "Web" "" "" "Going"
            group "Store" {{
                db = container "Database"
            }}
        }}
        web -> db "Reads"
        web -> db "Writes" "" "Old line"
        web -> bank "Pays"
        deploymentEnvironment "Live" {{
            deploymentNode "Host" {{
                containerInstance web
                containerInstance db
            }}
        }}
    }}
    views {{
        container a V {{
            include *
            {view}
        }}
        deployment a "Live" D {{
            include *
        }}
    }}
}}
""")


def test_the_workspaces_highlight_reaches_instances_and_a_view_undoes_it() -> None:
    workspace = _highlighted(
        _properties(highlight="none"), _properties(highlight="web")
    )
    containers, deployment = (react_flow_graph(workspace, v) for v in workspace.views)
    assert not any("muted" in n["data"] for n in containers["nodes"])
    lit = {n["data"]["label"] for n in deployment["nodes"] if "muted" not in n["data"]}
    assert lit == {"Web"}


@pytest.mark.parametrize(
    ("written", "read"),
    [
        ("Outline", "outline"),
        ("ASM: outline, OPN: dashed", {"ASM": "outline", "OPN": "dashed"}),
        ("outline, RSK: solid", {"": "outline", "RSK": "solid"}),
        ("dotted", None),
        ("ASM: outline, wavy", None),
        (": outline", None),
    ],
)
def test_badge_styles_are_read_as_their_colours_are(
    written: str, read: str | dict[str, str] | None
) -> None:
    prop = _properties(**{"badges.style": written})
    workspace = _workspace(prop, prop)
    wanted = None if read is None else {"badgesStyle": read}
    assert _node(workspace).get("notation") == wanted
    assert _edge(workspace).get("notation") == wanted
    assert len(_found(workspace)) == (2 if read is None else 0)


def test_a_boundarys_badges_look_as_its_box_has_them() -> None:
    def styled(tag: str, **settings: str) -> str:
        return f'element "{tag}" {{\n background #ff0000\n{_properties(**settings)}\n}}'

    source = f"""
workspace {{
    model {{
        a = softwareSystem "A" "" "Own" {{
            {_properties(badges="ASM-1")}
            web = container "Web"
        }}
        b = softwareSystem "B" {{
            api = container "Api"
        }}
        web -> api "Calls"
    }}
    views {{
        systemContext a Box {{
            include *
        }}
        container a Boundary {{
            include *
        }}
        styles {{
            {styled("Element", **{"badges.style": "ASM: outline", "badges.color": "#111111"})}
            {styled("Software System", **{"badges.style": "OPN: dashed"})}
            {styled("Own", **{"badges.color": "ASM: #222222"})}
        }}
    }}
}}
"""
    workspace = parse_dsl(source)
    wanted = {
        "badgesStyle": {"ASM": "outline", "OPN": "dashed"},
        "badgesColor": {"": "#111111", "ASM": "#222222"},
    }
    for view in workspace.views:
        nodes = react_flow_graph(workspace, view)["nodes"]
        assert next(n for n in nodes if n["id"] == "a")["data"]["notation"] == wanted
