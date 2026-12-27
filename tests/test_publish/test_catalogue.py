"""Clickable diagrams and the element catalogue on the published site (PP-304).

A published diagram was a picture. Each box now links to the view that
zooms into it, as the Structurizr viewer opens one, or to its element's
page, which says what it is, what it uses, what uses it and where it is
drawn. The site stays self-contained: links are plain SVG ``<a>``, with no
script.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.lint_model import ModelIndex
from c4studio.models import View
from c4studio.publish import Page, publish
from c4studio.publish.sections.catalogue import lifted
from c4studio.publish.sections.views import box_links
from c4studio.publish.site import element_page_map, view_pages, zoom_views
from c4studio.render import RenderError, node_executable, render_view

WORKSPACE = """
workspace "Shop" "Sells things" {
    model {
        u = person "User" "Buys"
        pay = softwareSystem "Payments" "Takes money"
        s = softwareSystem "Shop" "Sells" {
            web = container "Web" "UI" "React"
            api = container "API" "Logic" "Python" {
                ctl = component "Controller" "Routes" "FastAPI"
                repo = component "Repository" "Stores" "SQLAlchemy"
                ctl -> repo "Reads"
                ctl -> pay "Charges" "HTTPS"
            }
            web -> ctl "Calls" "JSON"
        }
        u -> web "Uses"
        live = deploymentEnvironment "Live" {
            server = deploymentNode "Server" {
                containerInstance api
            }
        }
    }
    views {
        systemLandscape "Landscape" {
            include *
        }
        systemContext s "Context" {
            include *
        }
        container s "Containers" {
            include *
        }
        component api "Components" {
            include *
        }
        deployment s "Live" "Deploy" {
            include *
        }
    }
}
"""


def _node_available() -> bool:
    try:
        node_executable()
    except RenderError:
        return False
    return True


needs_node = pytest.mark.skipif(not _node_available(), reason="no node")


@pytest.fixture(scope="module")
def workspace():  # type: ignore[no-untyped-def]
    return parse_dsl(WORKSPACE)


@pytest.fixture(scope="module")
def index(workspace) -> ModelIndex:  # type: ignore[no-untyped-def]
    return ModelIndex(workspace)


@pytest.fixture(scope="module")
def views(workspace) -> list[tuple[View, Page]]:  # type: ignore[no-untyped-def]
    return view_pages(workspace)


def _page_of(views: list[tuple[View, Page]], key: str) -> Page:
    return next(page for view, page in views if view.key == key)


class TestElementPages:
    def test_every_element_but_an_instance_has_one(self, index: ModelIndex) -> None:
        pages = element_page_map(index)
        assert set(pages) == {"u", "pay", "s", "web", "api", "ctl", "repo", "server"}
        assert pages["api"].path == "elements/api.html"
        assert pages["api"].subtitle == "Container"

    def test_ids_a_filename_cannot_tell_apart_get_a_suffix(self) -> None:
        workspace = parse_dsl(
            'workspace { model {\n a = person "Lower"\n A = person "Upper"\n'
            ' index = person "Index"\n } }'
        )
        pages = element_page_map(ModelIndex(workspace))
        assert pages["a"].path == "elements/a.html"
        assert pages["A"].path == "elements/a-2.html"
        # The catalogue itself is elements/index.html.
        assert pages["index"].path == "elements/index-2.html"


class TestZoom:
    def test_a_system_opens_its_container_view_before_its_context(
        self, views: list[tuple[View, Page]]
    ) -> None:
        zoom = zoom_views(views)
        assert [p.title for p in zoom["s"]] == ["Containers", "Context"]

    def test_a_container_opens_its_component_view(
        self, views: list[tuple[View, Page]]
    ) -> None:
        assert [p.title for p in zoom_views(views)["api"]] == ["Components"]


class TestBoxLinks:
    def test_a_box_goes_to_the_view_that_zooms_into_it(
        self, index: ModelIndex, views: list[tuple[View, Page]]
    ) -> None:
        here = _page_of(views, "Landscape").path
        links = box_links(
            ["s", "u"], here, index, element_page_map(index), zoom_views(views)
        )
        assert links["s"] == "../views/containers.html"
        # Nothing zooms into a person: its page instead.
        assert links["u"] == "../elements/u.html"

    def test_never_to_the_page_it_is_on(
        self, index: ModelIndex, views: list[tuple[View, Page]]
    ) -> None:
        """The system is the boundary of its own container view; clicking it
        there opens the next view that zooms in, not the same page."""
        here = _page_of(views, "Containers").path
        links = box_links(
            ["s"], here, index, element_page_map(index), zoom_views(views)
        )
        assert links["s"] == "../views/context.html"

    def test_an_instance_stands_for_its_element(
        self, index: ModelIndex, views: list[tuple[View, Page]]
    ) -> None:
        instance = next(e.id for e in index.elements if e.instance_of == "api")
        here = _page_of(views, "Deploy").path
        links = box_links(
            [instance], here, index, element_page_map(index), zoom_views(views)
        )
        assert links[instance] == "../views/components.html"

    def test_a_group_box_has_no_link(
        self, index: ModelIndex, views: list[tuple[View, Page]]
    ) -> None:
        links = box_links(
            ["__group____Team"], "views/x.html", index, {}, zoom_views(views)
        )
        assert links == {}


class TestLifted:
    def test_a_container_uses_what_its_components_use(self, index: ModelIndex) -> None:
        out = [(r.destination_id, near) for r, near in lifted(index, "api", "out")]
        assert out == [("pay", "ctl")]

    def test_calls_inside_it_are_not_listed(self, index: ModelIndex) -> None:
        """Controller → Repository happens inside the API."""
        out = {r.destination_id for r, _ in lifted(index, "api", "out")}
        assert "repo" not in out

    def test_incoming_is_lifted_the_same_way(self, index: ModelIndex) -> None:
        into = [(r.source_id, near) for r, near in lifted(index, "api", "in")]
        assert into == [("web", "ctl")]

    def test_a_system_counts_everything_inside_it(self, index: ModelIndex) -> None:
        out = {r.destination_id for r, _ in lifted(index, "s", "out")}
        into = {r.source_id for r, _ in lifted(index, "s", "in")}
        assert out == {"pay"}
        assert into == {"u"}


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory, workspace) -> Path:  # type: ignore[no-untyped-def]
    out = tmp_path_factory.mktemp("site")
    publish(workspace, out)
    return out


def _read(site: Path, relative: str) -> str:
    return (site / relative).read_text(encoding="utf-8")


@needs_node
class TestSite:
    def test_boxes_are_links(self, site: Path) -> None:
        page = _read(site, "views/landscape.html")
        assert '<a href="../views/containers.html" class="c4-link">' in page
        assert '<a href="../elements/u.html" class="c4-link">' in page

    def test_every_link_resolves(self, site: Path) -> None:
        for page in site.rglob("*.html"):
            for href in re.findall(r'href="([^"#]+)', page.read_text(encoding="utf-8")):
                assert (page.parent / href).resolve().exists(), (page, href)

    def test_still_no_script(self, site: Path) -> None:
        for page in site.rglob("*.html"):
            assert "<script" not in page.read_text(encoding="utf-8"), page

    def test_the_catalogue_lists_elements_by_kind(self, site: Path) -> None:
        page = _read(site, "elements/index.html")
        assert page.index("<h2>Person</h2>") < page.index("<h2>Software System</h2>")
        assert 'href="../elements/api.html"' in page
        index = _read(site, "index.html")
        assert 'href="elements/index.html"' in index

    def test_an_element_page_says_what_it_is_and_what_it_touches(
        self, site: Path
    ) -> None:
        page = _read(site, "elements/api.html")
        assert "Container in" in page and 'href="../elements/s.html"' in page
        assert "Python" in page
        assert "<h2>Zoom in</h2>" in page and "../views/components.html" in page
        assert "<h2>Contains</h2>" in page and 'href="../elements/ctl.html"' in page
        uses = page[page.index("<h2>Uses</h2>") :]
        assert "Charges" in uses and "<th>Via</th>" in uses
        assert "<h2>Used by</h2>" in page and "Calls" in page
        assert "<h2>Deployed</h2>" in page and 'href="../elements/server.html"' in page
        drawn = page[page.index("<h2>Drawn in</h2>") :]
        assert "Containers" in drawn and "Deploy" in drawn

    def test_a_view_page_lists_what_it_draws(self, site: Path) -> None:
        page = _read(site, "views/components.html")
        listed = page[page.index("<h2>In this view</h2>") :]
        assert "../elements/ctl.html" in listed


@needs_node
def test_only_a_boundary_s_label_is_a_link(workspace) -> None:  # type: ignore[no-untyped-def]
    """A click on empty space inside a boundary is too easy to make."""
    view = next(v for v in workspace.views if v.key == "Containers")
    svg = render_view(workspace, view, links={"s": "x.html", "web": "w.html"})
    boundary = re.search(r'<a href="x.html" class="c4-link">(.*?)</a>', svg)
    assert boundary is not None
    assert boundary.group(1).count("<text") == 1
    assert "<rect" not in boundary.group(1)
    box = re.search(r'<a href="w.html" class="c4-link">(.*?)</a>', svg)
    assert box is not None and "<rect" in box.group(1)


@needs_node
def test_without_links_nothing_changes(workspace) -> None:  # type: ignore[no-untyped-def]
    view = next(v for v in workspace.views if v.key == "Containers")
    assert "c4-link" not in render_view(workspace, view)
