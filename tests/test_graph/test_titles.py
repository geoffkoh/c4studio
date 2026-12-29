"""View titles with properties in them (PP-384)."""

from __future__ import annotations

import pytest

from c4studio.generators.mermaid_common import view_title
from c4studio.graph.react_flow import views_index
from c4studio.graph.titles import shown_title, unset_names
from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.languages.structurizr.json_writer import workspace_to_json
from c4studio.lint import lint
from c4studio.models import Workspace


def _workspace(title: str, before: str = "") -> Workspace:
    return parse_dsl(f"""
workspace {{
    {before}
    properties {{
        "scope" "workspace"
        "owner" "workspace"
        "team" "workspace"
    }}
    model {{
        a = softwareSystem "A" "One."
    }}
    views {{
        properties {{
            "scope" "views"
            "owner" "views"
        }}
        systemLandscape V {{
            title "{title}"
            include *
            properties {{
                "scope" "view"
            }}
        }}
    }}
}}
""")


@pytest.mark.parametrize(
    ("title", "shown"),
    [
        ("Plain", "Plain"),
        ("${scope}, ${owner}, ${team}", "view, views, workspace"),
        ("${ scope }", "view"),
        ("${nobody}: ${scope}", "${nobody}: view"),
        ("$scope {scope} ${}", "$scope {scope} ${}"),
    ],
)
def test_the_nearest_property_fills_the_title(title: str, shown: str) -> None:
    workspace = _workspace(title)
    assert shown_title(workspace, workspace.views[0]) == shown


def test_a_const_wins() -> None:
    workspace = _workspace("${scope}", '!const scope "const"')
    assert shown_title(workspace, workspace.views[0]) == "const"


def test_a_value_is_not_read_for_names_again() -> None:
    workspace = _workspace("${loop}")
    view = workspace.views[0]
    view.properties["loop"] = "${loop}"
    assert shown_title(workspace, view) == "${loop}"
    assert not unset_names(workspace, view)


def test_every_reader_sees_the_filled_title_and_the_export_the_pattern() -> None:
    workspace = _workspace("${scope}")
    assert views_index(workspace)[0]["title"] == "view"
    assert view_title(workspace, workspace.views[0]) == "view"
    [exported] = workspace_to_json(workspace)["workspace"]["views"][
        "systemLandscapeViews"
    ]
    assert exported["title"] == "${scope}"


def test_a_name_nothing_sets_is_reported_once() -> None:
    workspace = _workspace("${gone} ${gone} ${scope}")
    found = [d.message for d in lint(workspace) if d.code == "invalid-notation"]
    assert len(found) == 1 and "${gone}" in found[0]
