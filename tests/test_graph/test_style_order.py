"""Which style wins: tag order, as Structurizr resolves it (PP-331).

structurizr-core's ``Styles.findElementStyle`` and the web UI's
``structurizr-ui.js`` both walk an element's tags in order — ``Element``,
its kind, then its own tags — applying each tag's rules, so a more
specific tag wins however the rules are declared. An instance takes its
element's tags before its own (``getAllTagsForElement``).
"""

from __future__ import annotations

from typing import Any

from c4studio.graph.view_graph import build_view_graph
from c4studio.languages.structurizr.dsl import parse_dsl


def _nodes(styles: str, view: str = "deployment") -> dict[str, dict[str, Any]]:
    ws = parse_dsl(
        f"""
        workspace {{
            model {{
                s = softwareSystem "S" "" "Core" {{
                    db = container "DB" "" "Postgres" "Database"
                    web = container "Web"
                }}
                live = deploymentEnvironment "Live" {{
                    n = deploymentNode "Node" {{
                        dbi = containerInstance db "" "Primary"
                        webi = containerInstance web
                        si = softwareSystemInstance s
                    }}
                }}
            }}
            views {{
                container s Containers {{ include * }}
                deployment * live Live {{ include * }}
                styles {{
                    {styles}
                }}
            }}
        }}
        """
    )
    chosen = (
        ws.views.deployment_views[0]
        if view == "deployment"
        else ws.views.container_views[0]
    )
    return {n["id"]: n["data"] for n in build_view_graph(ws, chosen)["nodes"]}


def test_a_specific_tag_wins_wherever_it_is_declared() -> None:
    nodes = _nodes(
        'element "Database" { background #aa0000 }\n'
        'element "Container" { background #00aa00 }\n'
        'element "Element" { background #999999 }',
        view="container",
    )
    assert nodes["db"]["background"] == "#aa0000"
    assert nodes["web"]["background"] == "#00aa00"
    assert nodes["db"]["matchedStyles"] == ["Element", "Container", "Database"]


def test_an_instance_takes_its_elements_style() -> None:
    nodes = _nodes(
        'element "Database" { background #aa0000\n shape Cylinder }\n'
        'element "Container" { background #00aa00 }\n'
        'element "Core" { background #0000aa }'
    )
    assert (nodes["dbi"]["background"], nodes["dbi"]["shape"]) == (
        "#aa0000",
        "Cylinder",
    )
    assert nodes["webi"]["background"] == "#00aa00"
    assert nodes["si"]["background"] == "#0000aa"


def test_an_instances_own_tag_wins_over_its_elements() -> None:
    nodes = _nodes(
        'element "Primary" { background #ffaa00 }\n'
        'element "Database" { background #aa0000 }'
    )
    assert nodes["dbi"]["background"] == "#ffaa00"
    # The element's tags first, then the instance's, as upstream lists them.
    assert nodes["dbi"]["tags"] == ["Database", "Primary"]


def test_the_instance_kind_tag_sits_before_written_tags() -> None:
    # `Container Instance` is c4studio's own; upstream has no such tag. It
    # beats the kind but not a tag the author wrote.
    nodes = _nodes(
        'element "Database" { background #aa0000 }\n'
        'element "Container Instance" { background #cccccc }\n'
        'element "Container" { background #00aa00 }'
    )
    assert nodes["webi"]["background"] == "#cccccc"
    assert nodes["dbi"]["background"] == "#aa0000"


def test_two_rules_for_one_tag_apply_in_declaration_order() -> None:
    nodes = _nodes(
        'element "Database" { background #aa0000\n color #ffffff }\n'
        'element "Database" { background #550000 }',
        view="container",
    )
    assert nodes["db"]["background"] == "#550000"
    assert nodes["db"]["textColor"] == "#ffffff"


def test_a_relationship_tag_wins_over_relationship_wherever_declared() -> None:
    ws = parse_dsl(
        """
        workspace {
            model {
                a = softwareSystem "A"
                b = softwareSystem "B"
                a -> b "Calls" "" "Async"
            }
            views {
                systemLandscape L { include * }
                styles {
                    relationship "Async" { color #aa0000 }
                    relationship "Relationship" { color #00aa00 }
                }
            }
        }
        """
    )
    [edge] = build_view_graph(ws, ws.views.system_landscape_views[0])["edges"]
    assert edge["data"]["color"] == "#aa0000"
