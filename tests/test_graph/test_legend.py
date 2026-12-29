"""Legend entries derived once in the graph layer (PP-99).

A legend exists for people who did not build the diagram, which means it
has to survive export — so it is derived here rather than assembled in the
viewer, and both renderers consume the same entries.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

from c4studio.graph.react_flow import react_flow_graph
from c4studio.graph.view_graph import build_view_graph, legend_entries
from c4studio.languages.structurizr.dsl import parse_dsl, parse_dsl_file
from c4studio.models import Styles, View, Workspace

SAMPLES = Path(__file__).parent.parent.parent / "samples" / "structurizr"


@pytest.fixture(autouse=True)
def _no_remote_themes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "c4studio.graph.view_graph.theme_styles", lambda workspace: Styles()
    )


WORKSPACE = """
workspace "W" {
    model {
        u = person "User"
        admin = person "Admin" {
            tags "Staff"
        }
        s = softwareSystem "S" {
            web = container "Web"
            api = container "API"
            db = container "DB" {
                tags "Datastore"
            }
        }
        ext = softwareSystem "Partner" {
            tags "External System"
        }
        u -> web "Uses"
        api -> db "Reads"
        api -> ext "Calls"
    }
    views {
        container s "cont" { include * }
        systemLandscape "land" { include * }
        styles {
            element "Datastore" {
                shape Cylinder
                background #aa0000
            }
        }
    }
}
"""


RELATIONSHIPS = """
workspace "W" {{
    model {{
        s = softwareSystem "S" {{
            a = container "A"
            b = container "B"
            c = container "C"
        }}
        a -> b "Calls"
        b -> c "Queues work for" "Kafka" "Async,New"
        a -> c "Reads from"
    }}
    views {{
        container s "cont" {{ include * }}
        styles {{
            {styles}
        }}
    }}
}}
"""


def _view(workspace: Workspace, key: str) -> View:
    return next(v for v in workspace.views if v.key == key)


def _labels(workspace: Workspace, key: str) -> list[str]:
    data = build_view_graph(workspace, _view(workspace, key))
    return [entry["label"] for entry in data["legend"]]


class TestEntries:
    def test_one_entry_per_distinct_style(self) -> None:
        workspace = parse_dsl(WORKSPACE)
        labels = _labels(workspace, "cont")
        # Two plain containers collapse into one "Container" entry.
        assert labels.count("Container") == 1
        assert "Datastore" in labels
        assert "Boundary" in labels

    def test_style_tag_wins_over_the_kind_name(self) -> None:
        """A legend should say "Datastore", not "Container"."""
        workspace = parse_dsl(WORKSPACE)
        data = build_view_graph(workspace, _view(workspace, "cont"))
        datastore = next(e for e in data["legend"] if e["label"] == "Datastore")
        assert datastore["colour"] == "#aa0000"
        assert datastore["shape"] == "Cylinder"

    def test_externals_are_named_apart(self) -> None:
        """They carry a different colour, so one shared label would mislead."""
        workspace = parse_dsl(WORKSPACE)
        labels = _labels(workspace, "land")
        assert "Software System (external)" in labels
        assert "Software System" in labels

    def test_boundary_entry_only_when_the_view_draws_one(self) -> None:
        workspace = parse_dsl(WORKSPACE)
        assert "Boundary" in _labels(workspace, "cont")  # system boundary
        assert "Boundary" not in _labels(workspace, "land")  # flat landscape

    def test_order_follows_the_nodes(self) -> None:
        """Ordering by node order, not a set, keeps renders byte-identical."""
        workspace = parse_dsl(WORKSPACE)
        data = build_view_graph(workspace, _view(workspace, "cont"))
        assert data["legend"] == legend_entries(data["nodes"], data["edges"])
        again = build_view_graph(workspace, _view(workspace, "cont"))
        assert again["legend"] == data["legend"]

    def test_entries_carry_what_a_swatch_needs(self) -> None:
        workspace = parse_dsl(WORKSPACE)
        for entry in build_view_graph(workspace, _view(workspace, "cont"))["legend"]:
            if entry["kind"] == "relationship":
                # A relationship row carries only what a style set; the
                # renderers supply the rest from their own defaults (PP-174).
                assert entry["label"]
                assert set(entry) <= {
                    "kind",
                    "label",
                    "colour",
                    "lineStyle",
                    "thickness",
                }
                continue
            # `border` joined the contract in PP-107 so the swatch can draw
            # the outline the row's style declares.
            assert set(entry) == {"kind", "label", "colour", "shape", "border"}
            assert entry["colour"].startswith("#")
            assert entry["shape"]

    def test_boundaries_never_become_element_entries(self) -> None:
        workspace = parse_dsl(WORKSPACE)
        data = build_view_graph(workspace, _view(workspace, "cont"))
        boundary_labels = [
            n["data"]["label"] for n in data["nodes"] if n["data"]["kind"] == "boundary"
        ]
        entry_labels = [e["label"] for e in data["legend"]]
        for label in boundary_labels:
            assert label not in entry_labels


class TestRelationshipRows:
    """Rows for relationship styles (PP-174).

    Upstream's diagram key draws an arrow per relationship style in use
    (``structurizr-diagram.js:5040``) and labels it with every matched tag
    joined, via ``createTagsList``. c4studio painted those lines but left
    them unexplained.
    """

    def _entries(self, dsl: str) -> list[dict[str, Any]]:
        workspace = parse_dsl(dsl)
        data = build_view_graph(workspace, _view(workspace, "cont"))
        return [e for e in data["legend"] if e["kind"] == "relationship"]

    def test_unstyled_relationships_get_one_default_row(self) -> None:
        """The default dashed grey line is explained, as upstream does."""
        [row] = self._entries(RELATIONSHIPS.format(styles=""))
        assert row["label"] == "Relationship"
        # Nothing was set, so the renderers' own defaults draw the swatch.
        assert set(row) == {"kind", "label"}

    def test_a_styled_tag_names_its_row_and_carries_the_paint(self) -> None:
        rows = self._entries(
            RELATIONSHIPS.format(
                styles='relationship "New" { color #2e7d32 thickness 4 style solid }'
            )
        )
        new = next(r for r in rows if r["label"] == "New")
        assert new["colour"] == "#2e7d32"
        assert new["thickness"] == 4
        assert new["lineStyle"] == "solid"
        # The untagged relationships still contribute their own row.
        assert [r["label"] for r in rows] == ["Relationship", "New"]

    def test_several_matched_tags_are_joined_as_upstream_joins_them(self) -> None:
        rows = self._entries(
            RELATIONSHIPS.format(
                styles=(
                    'relationship "Async" { style dotted }\n'
                    '            relationship "New" { color #2e7d32 }'
                )
            )
        )
        assert "Async, New" in [r["label"] for r in rows]

    def test_a_tag_with_no_style_never_names_a_row(self) -> None:
        """Only styles in use appear, so an unstyled tag is invisible."""
        rows = self._entries(RELATIONSHIPS.format(styles=""))
        assert [r["label"] for r in rows] == ["Relationship"]

    def test_identically_styled_relationships_share_one_row(self) -> None:
        rows = self._entries(
            RELATIONSHIPS.format(styles='relationship "Relationship" { color #123456 }')
        )
        assert len(rows) == 1
        assert rows[0]["colour"] == "#123456"

    def test_a_view_with_no_edges_has_no_relationship_row(self) -> None:
        workspace = parse_dsl(
            """
            workspace "W" {
                model {
                    s = softwareSystem "S" {
                        a = container "A"
                    }
                }
                views {
                    container s "cont" { include * }
                }
            }
            """
        )
        data = build_view_graph(workspace, _view(workspace, "cont"))
        assert [e for e in data["legend"] if e["kind"] == "relationship"] == []

    def test_rows_come_after_the_element_rows(self) -> None:
        """Elements, then the boundary, then relationships."""
        workspace = parse_dsl(RELATIONSHIPS.format(styles=""))
        kinds = [
            e["kind"]
            for e in build_view_graph(workspace, _view(workspace, "cont"))["legend"]
        ]
        assert kinds == sorted(kinds, key=lambda k: k == "relationship")


class TestCaptions:
    """`c4studio.legend` names a row when the tag cannot (PP-175).

    Valid upstream DSL — a style is a `PropertyHolder` — so a workspace
    carrying one still parses everywhere; upstream just ignores the key.
    """

    CAPTIONS = """
    workspace "W" {{
        model {{
            s = softwareSystem "S" {{
                a = container "A" {{ tags "Datastore" }}
                b = container "B"
            }}
            a -> b "Reads" "" "New"
        }}
        views {{
            container s "cont" {{ include * }}
            styles {{
                {styles}
            }}
        }}
    }}
    """

    def _labels(self, styles: str) -> list[str]:
        workspace = parse_dsl(self.CAPTIONS.format(styles=styles))
        data = build_view_graph(workspace, _view(workspace, "cont"))
        return [e["label"] for e in data["legend"]]

    def test_caption_replaces_an_element_tag(self) -> None:
        labels = self._labels(
            'element "Datastore" { properties { "c4studio.legend" "Durable store" } }'
        )
        assert "Durable store" in labels
        assert "Datastore" not in labels

    def test_caption_replaces_a_relationship_tag(self) -> None:
        labels = self._labels(
            'relationship "New" { properties { "c4studio.legend" "Added in 24" } }'
        )
        assert "Added in 24" in labels
        assert "New" not in labels

    def test_a_style_without_one_still_uses_its_tag(self) -> None:
        labels = self._labels('element "Datastore" { shape Cylinder }')
        assert "Datastore" in labels

    def test_the_last_applied_style_wins_as_its_paint_does(self) -> None:
        """Tags apply in order, `Element` first (PP-331), not as declared."""
        styles = (
            'element "Datastore" { properties { "c4studio.legend" "First" } }\n'
            '                element "Element" '
            '{ properties { "c4studio.legend" "Second" } }'
        )
        workspace = parse_dsl(self.CAPTIONS.format(styles=styles))
        nodes = {
            n["id"]: n["data"]
            for n in build_view_graph(workspace, _view(workspace, "cont"))["nodes"]
        }
        # A's `Datastore` applies after `Element`; B has only `Element`.
        assert nodes["a"]["styleLabel"] == "First"
        assert nodes["b"]["styleLabel"] == "Second"

    def _rows(self, styles: str, kind: str) -> list[dict[str, Any]]:
        workspace = parse_dsl(self.STACKED.format(styles=styles))
        legend = build_view_graph(workspace, _view(workspace, "land"))["legend"]
        return [row for row in legend if row["kind"] == kind]

    STACKED = """
    workspace "W" {{
        model {{
            a = softwareSystem "A" {{ tags "Store" "New" }}
            b = softwareSystem "B" {{ tags "New" }}
            c = softwareSystem "C" {{ tags "Red" "New" }}
            a -> b "Sends" "" "Data,New line"
            b -> c "Asks" "" "Control,New line"
        }}
        views {{
            systemLandscape "land" {{ include * }}
            styles {{
                element "Store" {{ shape Cylinder }}
                element "Red" {{ background #ff0000 }}
                relationship "Data" {{ style solid }}
                relationship "Control" {{
                    style dashed
                    properties {{ "c4studio.arrowhead" "open" }}
                }}
                {styles}
            }}
        }}
    }}
    """

    def test_a_caption_has_one_row_whatever_the_shape(self) -> None:
        rows = self._rows(
            'element "New" { properties { "c4studio.legend" "Added in 24" } }',
            "element",
        )
        # C's colour is a look of its own; A's shape is not what is captioned.
        assert [(r["label"], r["shape"], r["colour"]) for r in rows] == [
            ("Added in 24", "RoundedBox", rows[0]["colour"]),
            ("Added in 24", "RoundedBox", "#ff0000"),
        ]

    def test_a_caption_has_one_row_whatever_the_dashes_or_head(self) -> None:
        [row] = self._rows(
            'relationship "New line" { properties { "c4studio.legend" "Added" } }',
            "relationship",
        )
        assert row["label"] == "Added" and row["lineStyle"] == "solid"
        assert row["notation"] == {"arrowhead": "none"}

    def test_a_tag_still_has_a_row_for_each_shape(self) -> None:
        """Only a written caption says what the row is about."""
        rows = self._rows('element "New" { color #000000 }', "element")
        assert [r["shape"] for r in rows if r["label"] == "New"][:2] == [
            "Cylinder",
            "RoundedBox",
        ]

    def test_an_unrelated_property_names_nothing(self) -> None:
        labels = self._labels('element "Datastore" { properties { "owner" "team-a" } }')
        assert "Datastore" in labels
        assert "team-a" not in labels


class TestEveryViewType:
    @pytest.mark.parametrize(
        "key",
        ["Landscape", "OmsContext", "OmsContainers", "PlaceOrder", "OmsProduction"],
    )
    def test_all_view_types_carry_a_legend(self, key: str) -> None:
        """Deployment, dynamic and filtered views take the same path."""
        workspace = parse_dsl_file(SAMPLES / "complete/hedge-fund" / "workspace.dsl")
        data = build_view_graph(workspace, _view(workspace, key))
        assert data["legend"], key
        assert all(e["label"] for e in data["legend"])

    def test_deployment_view_names_instance_kinds(self) -> None:
        workspace = parse_dsl_file(SAMPLES / "complete/hedge-fund" / "workspace.dsl")
        labels = _labels(workspace, "OmsProduction")
        assert "Container Instance" in labels
        assert "Infrastructure Node" in labels or any(
            "Web Services" in x for x in labels
        )


class TestApi:
    def test_the_viewer_receives_the_same_entries(self) -> None:
        workspace = parse_dsl(WORKSPACE)
        view = _view(workspace, "cont")
        assert (
            react_flow_graph(workspace, view)["legend"]
            == (build_view_graph(workspace, view)["legend"])
        )
