"""Interactive sites: SVG hooks, ``model.js`` and the viewer's tags (PP-313).

A template that says ``interactive: true`` gets c4studio's viewer: every
page loads ``model.js`` and ``assets/viewer.js``, and the renderer marks
each box and line so the viewer can find it. A template that does not
say so is the site it always was, which the golden test holds byte for
byte; these tests hold the rest.
"""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any

import pytest

from c4studio.languages.structurizr.dsl import parse_dsl, parse_dsl_file
from c4studio.publish import publish
from c4studio.publish.layouts import render_page, viewer_head, viewer_scripts
from c4studio.publish.sitedata import SITE_GLOBAL, model_script
from c4studio.publish.template import copy_template, load_template
from c4studio.publish.yamlfile import TemplateError
from c4studio.render import RenderError, node_executable, render_view

SAMPLES = Path(__file__).resolve().parent.parent.parent / "samples" / "structurizr"
ARCHITECTURE_VIEW = SAMPLES / "complete/insurance-claims"

DSL = """
workspace "Shop" "Sells things" {
    model {
        u = person "Customer" "Buys things"
        s = softwareSystem "Shop" {
            web = container "Web" "Storefront" "React"
            api = container "API" "Orders" "Python" {
                properties {
                    "team" "Orders"
                }
            }
            web -> api "Calls" "HTTPS"
        }
        u -> web "Browses"
    }
    views {
        systemContext s "Context" {
            include *
        }
        container s "Containers" {
            include *
        }
        dynamic s "Checkout" {
            u -> web "Adds to basket"
            web -> api "Places the order"
        }
    }
}
"""


def _template(folder: Path, yaml: str, frame: str | None = None) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "template.yaml").write_text(yaml, encoding="utf-8")
    if frame is not None:
        (folder / "page.html").write_text(frame, encoding="utf-8")
    return folder


INTERACTIVE = """\
name: Interactive
layout: tabs
interactive: true
sections:
  - title: Overview
    kind: overview
  - title: Views
    kind: views
  - title: Elements
    kind: catalogue
"""


def _model(site: Path) -> dict[str, Any]:
    text = (site / "model.js").read_text(encoding="utf-8")
    prefix = f"window.{SITE_GLOBAL} = "
    assert text.startswith(prefix) and text.endswith(";\n")
    loaded: dict[str, Any] = json.loads(text[len(prefix) : -2])
    return loaded


def _node_available() -> bool:
    try:
        node_executable()
    except RenderError:
        return False
    return True


needs_node = pytest.mark.skipif(not _node_available(), reason="no node")


# --- the template key and the frame ----------------------------------------------


def test_interactive_is_off_unless_a_template_says_so(tmp_path: Path) -> None:
    plain = _template(
        tmp_path / "plain", INTERACTIVE.replace("interactive: true\n", "")
    )
    assert load_template(plain).interactive is False
    assert load_template(_template(tmp_path / "on", INTERACTIVE)).interactive is True


def test_interactive_must_be_true_or_false(tmp_path: Path) -> None:
    folder = _template(tmp_path / "t", INTERACTIVE.replace("true", '"yes"'))
    with pytest.raises(TemplateError, match="interactive"):
        load_template(folder)


def test_an_interactive_frame_needs_somewhere_for_the_viewer(tmp_path: Path) -> None:
    frame = "<html><head>$head</head><body>$content</body></html>"
    folder = _template(tmp_path / "t", INTERACTIVE, frame)
    with pytest.raises(TemplateError, match=r"no \$scripts"):
        load_template(folder)
    # The same frame is fine for a template that loads nothing.
    plain = _template(
        tmp_path / "plain", INTERACTIVE.replace("interactive: true\n", ""), frame
    )
    assert load_template(plain).frame == frame


def test_empty_head_and_scripts_leave_the_built_in_frames_as_they_were() -> None:
    workspace = parse_dsl(DSL)
    for layout in ("sidebar", "tabs"):
        page = render_page(
            layout=layout,
            frame=None,
            title="T",
            body="<p>x</p>",
            pages=[],
            current="views/a.html",
            current_tab="Views",
            workspace=workspace,
        )
        assert "<script" not in page
        assert '<link rel="stylesheet" href="../site.css">\n</head>' in page
        assert "</main></div>\n</body>" in page


def test_the_viewer_loads_last_from_the_site_s_top_folder() -> None:
    workspace = parse_dsl(DSL)
    page = render_page(
        layout="tabs",
        frame=None,
        title="T",
        body="<p>x</p>",
        pages=[],
        current="capabilities/map/claims.html",
        current_tab="Views",
        workspace=workspace,
        interactive=True,
    )
    tags = (
        '<script src="../../model.js"></script>\n'
        '<script src="../../assets/viewer.js"></script>\n'
    )
    assert tags == viewer_scripts("../../")
    assert page.endswith(tags + "</body>\n</html>\n")
    # Classic scripts: a browser refuses a module from a file:// page.
    assert 'type="module"' not in page
    # The viewer's stylesheet follows the site's, last in the head.
    assert (
        '<link rel="stylesheet" href="../../site.css">\n'
        '<link rel="stylesheet" href="../../assets/viewer.css">\n</head>'
    ) in page


# --- the site ----------------------------------------------------------------------


@pytest.fixture()
def interactive_site(tmp_path: Path, stubbed_render: None) -> Path:
    workspace = parse_dsl(DSL)
    out = tmp_path / "site"
    publish(
        workspace, out, template=load_template(_template(tmp_path / "t", INTERACTIVE))
    )
    return out


def test_every_page_loads_the_model_and_the_viewer(interactive_site: Path) -> None:
    pages = sorted(interactive_site.rglob("*.html"))
    assert pages
    for page in pages:
        text = page.read_text(encoding="utf-8")
        depth = len(page.relative_to(interactive_site).parts) - 1
        assert viewer_scripts("../" * depth) in text, page
        assert viewer_head("../" * depth) in text, page


#: What the viewer may weigh, unzipped (plan: "in the tens of kilobytes").
VIEWER_CEILING = 60_000
STYLESHEET_CEILING = 20_000


def test_the_viewer_is_copied_into_the_site(interactive_site: Path) -> None:
    import c4studio.publish

    assets = Path(c4studio.publish.__file__).parent / "assets"
    for name in ("viewer.js", "viewer.css"):
        copied = interactive_site / "assets" / name
        assert copied.read_bytes() == (assets / name).read_bytes()


def test_the_viewer_stays_small_and_reaches_nothing() -> None:
    import c4studio.publish

    assets = Path(c4studio.publish.__file__).parent / "assets"
    script = (assets / "viewer.js").read_text(encoding="utf-8")
    sheet = (assets / "viewer.css").read_text(encoding="utf-8")
    assert len(script.encode()) < VIEWER_CEILING
    assert len(sheet.encode()) < STYLESHEET_CEILING
    # The one URL in the script is the SVG namespace, which names and
    # fetches nothing.
    assert set(re.findall(r"https?://[^\s\"'`)]+", script)) <= {
        "http://www.w3.org/2000/svg"
    }
    for call in ("fetch(", "XMLHttpRequest", "WebSocket", "import(", "eval("):
        assert call not in script, call
    assert not re.search(r"url\(|@import", sheet)


def test_a_site_that_is_not_interactive_has_no_script(
    tmp_path: Path, stubbed_render: None
) -> None:
    workspace = parse_dsl(DSL)
    out = tmp_path / "site"
    publish(workspace, out)
    assert not (out / "model.js").exists()
    assert not (out / "assets").exists()
    for page in out.rglob("*.html"):
        assert "<script" not in page.read_text(encoding="utf-8"), page


def test_the_model_lists_elements_relationships_views_and_pages(
    interactive_site: Path,
) -> None:
    model = _model(interactive_site)
    assert model["version"] == 1
    assert model["template"] == "Interactive"
    assert model["workspace"] == {"name": "Shop", "description": "Sells things"}
    assert [s["kind"] for s in model["sections"]] == ["overview", "views", "catalogue"]

    api = model["elements"]["api"]
    assert api["name"] == "API"
    assert api["kind"] == "container"
    assert api["kindLabel"] == "Container"
    assert api["technology"] == "Python"
    assert api["parent"] == "s"
    assert api["properties"] == {"team": "Orders"}
    assert api["page"] == "elements/api.html"
    assert "views/containers.html" in api["drawnIn"]
    # Every view that zooms in, best first, as the box's link takes it.
    assert model["elements"]["s"]["zoom"] == [
        "views/containers.html",
        "views/context.html",
    ]
    # Empty values are left out, not spelled out.
    assert "description" not in model["elements"]["s"]

    calls = [
        r
        for r in model["relationships"]
        if r["source"] == "web" and r["target"] == "api"
    ]
    assert calls and calls[0]["description"] == "Calls"
    assert calls[0]["technology"] == "HTTPS"

    assert model["views"]["Containers"]["page"] == "views/containers.html"
    assert set(model["views"]["Containers"]["nodes"]) >= {"u", "web", "api"}
    assert model["views"]["Checkout"]["type"] == "dynamic"

    pages = {p["path"]: p for p in model["pages"]}
    assert pages["index.html"]["kind"] == "overview"
    assert pages["views/containers.html"]["section"] == "Views"
    assert pages["elements/api.html"]["kind"] == "catalogue"


def test_nothing_in_a_name_can_end_the_script(tmp_path: Path) -> None:
    script = model_script({"name": "</script><script>alert(1)</script>   café"})
    assert script.isascii()
    assert "<" not in script
    assert "\\u2028" in script
    prefix = f"window.{SITE_GLOBAL} = "
    assert json.loads(script[len(prefix) : -2])["name"].startswith("</script>")


def test_section_data_reaches_the_model(tmp_path: Path, stubbed_render: None) -> None:
    """The architecture-view template, made interactive: capabilities,
    records and data from the sample's own files."""
    sample = tmp_path / "sample"
    shutil.copytree(ARCHITECTURE_VIEW, sample)
    folder = tmp_path / "template"
    copy_template("architecture-view", folder)
    spec = folder / "template.yaml"
    spec.write_text(
        spec.read_text(encoding="utf-8").replace(
            "layout: tabs\n", "layout: tabs\ninteractive: true\n"
        ),
        encoding="utf-8",
    )
    workspace = parse_dsl_file(sample / "workspace.dsl")
    out = tmp_path / "site"
    publish(workspace, out, template=load_template(folder), source_dir=sample)
    model = _model(out)

    (capabilities,) = model["capabilityMaps"]
    assert capabilities["title"] == "Capabilities"
    nodes = {c["key"]: c for c in capabilities["capabilities"]}
    assert all((out / key).is_file() for key in nodes)
    roots = [c for c in nodes.values() if c["level"] == 1]
    assert roots and all("parent" not in c for c in roots)
    children = [c for c in nodes.values() if c["level"] > 1]
    assert children and all(c["parent"] in nodes for c in children)
    claimed = {e for c in nodes.values() for e in c.get("elements", [])}
    assert claimed and claimed <= set(model["elements"])
    for root in roots:
        under = [c for c in nodes.values() if c.get("parent") == root["key"]]
        for child in under:
            assert set(child.get("footprint", [])) <= set(root.get("footprint", []))

    (requirements,) = model["records"]
    assert requirements["title"] == "Requirements"
    assert requirements["items"] and all(
        (out / item["page"]).is_file() for item in requirements["items"]
    )

    assert model["dataConcepts"] and all(
        (out / c["page"]).is_file() for c in model["dataConcepts"]
    )
    assert model["dataFlows"] and all(
        f["source"] in model["elements"] and f["target"] in model["elements"]
        for f in model["dataFlows"]
    )
    # What a record or a capability says about an element is on it.
    related = {
        r["section"] for e in model["elements"].values() for r in e.get("related", [])
    }
    assert {"Capabilities", "Requirements"} <= related


def test_an_interactive_site_reaches_nothing_outside_its_folder(
    interactive_site: Path,
) -> None:
    for path in interactive_site.rglob("*.html"):
        text = path.read_text(encoding="utf-8")
        for ref in re.findall(r'<(?:script|link)\b[^>]*(?:src|href)="([^"]+)"', text):
            assert "://" not in ref and not ref.startswith("//"), (path, ref)
            assert (
                (path.parent / ref).resolve().is_relative_to(interactive_site.resolve())
            ), (path, ref)


# --- the hooks the renderer adds ------------------------------------------------


@needs_node
def test_boxes_lines_and_labels_are_marked_for_the_viewer() -> None:
    workspace = parse_dsl(DSL)
    view = next(v for v in workspace.views if v.key == "Containers")
    svg = render_view(workspace, view)
    nodes = set(re.findall(r'<g class="c4-node" data-c4-id="([^"]+)">', svg))
    assert {"u", "web", "api"} <= nodes
    assert '<g class="c4-boundary" data-c4-id="s">' in svg
    edges = re.findall(
        r'<g class="c4-edge" data-c4-id="([^"]+)" data-c4-source="([^"]+)" '
        r'data-c4-target="([^"]+)">',
        svg,
    )
    assert ("web", "api") in {(s, t) for _, s, t in edges}
    labels = set(re.findall(r'<g class="c4-edge-label" data-c4-id="([^"]+)">', svg))
    assert labels == {e for e, _, _ in edges}
    assert "data-c4-order" not in svg


@needs_node
def test_a_dynamic_view_s_lines_carry_their_step() -> None:
    workspace = parse_dsl(DSL)
    view = next(v for v in workspace.views if v.key == "Checkout")
    svg = render_view(workspace, view)
    steps = re.findall(
        r'data-c4-source="([^"]+)" data-c4-target="([^"]+)" data-c4-order="(\d+)"', svg
    )
    assert sorted((int(o), s, t) for s, t, o in steps) == [
        (1, "u", "web"),
        (2, "web", "api"),
    ]


@needs_node
def test_a_linked_box_keeps_its_link_inside_the_hook() -> None:
    workspace = parse_dsl(DSL)
    view = next(v for v in workspace.views if v.key == "Containers")
    svg = render_view(workspace, view, links={"api": "../elements/api.html"})
    assert re.search(
        r'<g class="c4-node" data-c4-id="api"><a href="../elements/api.html" '
        r'class="c4-link">',
        svg,
    )
