"""Text that is unusual but allowed: commas, underscores, Windows lines (PP-350)."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from c4studio.graph.view_graph import build_view_graph
from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.languages.structurizr.style_edit import (
    add_element_tag,
    is_own_tag,
    own_tag_name,
    set_rule_property,
)
from c4studio.markdown import render
from c4studio.webapp.server import create_app

# --- tags -----------------------------------------------------------------


def test_a_name_with_a_comma_makes_one_tag() -> None:
    tag = own_tag_name("Orders, returns", set())
    assert tag == "Orders returns"
    assert is_own_tag(tag, "Orders, returns")
    assert is_own_tag(own_tag_name("Orders, returns", {tag}), "Orders, returns")


def test_a_name_with_a_quote_reads_back() -> None:
    text = 'workspace {\nmodel {\na = person "The \\"boss\\""\n}\n}\n'
    edited = add_element_tag(text, 3, 'The "boss"')
    edited = set_rule_property(edited, "element", 'The "boss"', "background", "#112233")
    # And finds that rule again, rather than adding another.
    edited = set_rule_property(edited, "element", 'The "boss"', "background", "#445566")
    workspace = parse_dsl(edited)
    assert workspace.people[0].tags == ['The "boss"']
    [style] = workspace.views.configuration.styles.element_styles
    assert (style.tag, style.background) == ('The "boss"', "#445566")


def test_recolouring_a_windows_file_keeps_its_lines() -> None:
    text = 'workspace {\r\nmodel {\r\na = person "A"\r\n}\r\n}\r\n'
    edited = set_rule_property(text, "element", "Person", "background", "#112233")
    assert "#112233" in edited
    assert edited.count("\n") == edited.count("\r\n")


# --- groups and steps -----------------------------------------------------


def test_a_group_with_a_comma_in_its_name_collapses(tmp_path: Path) -> None:
    source = tmp_path / "w.dsl"
    source.write_text(
        'workspace {\nmodel {\ngroup "Sales, EMEA" {\na = person "A"\n'
        'b = person "B"\n}\n}\nviews {\nsystemLandscape L {\ninclude *\n}\n}\n}\n',
        encoding="utf-8",
    )
    client = TestClient(create_app(tmp_path, source))
    nodes = client.get("/api/views/L/graph").json()["nodes"]
    [group] = [n["id"] for n in nodes if "Sales, EMEA" in n["id"]]
    data = client.get("/api/views/L/graph", params={"collapse": [group]}).json()
    assert data["collapsedIds"] == [group]
    assert {n["id"] for n in data["nodes"]}.isdisjoint({"a", "b"})


def test_a_step_between_ids_with_underscores_is_drawn() -> None:
    workspace = parse_dsl(
        'workspace {\nmodel {\na__x = softwareSystem "A"\nb__y = softwareSystem "B"\n'
        'a__x -> b__y "uses"\n}\nviews {\ndynamic * D {\na__x -> b__y "asks"\n}\n}\n}\n'
    )
    [edge] = build_view_graph(workspace, workspace.views[0])["edges"]
    assert (edge["source"], edge["target"]) == ("a__x", "b__y")


# --- Markdown -------------------------------------------------------------


@pytest.mark.parametrize(
    "opening", ['```js title="a.js"', "``` js", "~~~js", "````js", "```js {1,3}"]
)
def test_a_fence_may_say_more_than_a_language(opening: str) -> None:
    mark = opening[: len(opening) - len(opening.lstrip("`~"))]
    html = render(f"{opening}\n# not a heading\n{mark}\nafter")
    assert html == (
        '<pre><code class="language-js"># not a heading</code></pre>\n<p>after</p>'
    )


def test_a_fence_is_closed_only_by_its_own_mark() -> None:
    html = render("````\n```js\nx\n```\n````\nafter")
    assert html == "<pre><code>```js\nx\n```</code></pre>\n<p>after</p>"


def test_an_address_is_not_emphasised() -> None:
    html = render("[_see_ it](https://x.test/_a_/*b*/c) ![d](i/_e_.png) and *this*")
    assert '<a href="https://x.test/_a_/*b*/c"><em>see</em> it</a>' in html
    assert '<img src="i/_e_.png" alt="d">' in html
    assert "<em>this</em>" in html
