"""Publish templates (PP-307).

A template chooses the site's sections, their order and titles, and its
layout (``sidebar`` or ``tabs``), and may replace the page frame and the
stylesheet. It is declarative: every mistake in one is a
``TemplateError`` naming the file and the place, raised before anything
is written. Plan: ``docs/publish-templates-plan.md``.

Sites are published with the renderer stubbed (``conftest.stubbed_render``),
so these tests need no Node; the stub writes down each diagram's box
links, which is how the links are checked.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner

from c4studio.cli.main import cli
from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.publish import TemplateError, publish
from c4studio.publish.template import (
    bundled_names,
    copy_template,
    load_bundled,
    load_template,
    resolve_template,
)

WORKSPACE = """
workspace "Shop" "Sells things" {
    model {
        u = person "User" "Buys"
        pay = softwareSystem "Payments" "Takes money"
        s = softwareSystem "Shop" "Sells" {
            web = container "Web" "UI" "React"
            api = container "API" "Logic" "Python" {
                ctl = component "Controller" "Routes" "FastAPI"
            }
            web -> api "Calls"
            api -> pay "Charges"
        }
        u -> web "Uses"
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
    }
}
"""


def _template(folder: Path, spec: str, **files: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "template.yaml").write_text(spec, encoding="utf-8")
    for name, text in files.items():
        (folder / name.replace("_", ".")).write_text(text, encoding="utf-8")
    return folder


def _error(folder: Path) -> str:
    with pytest.raises(TemplateError) as caught:
        load_template(folder)
    return str(caught.value)


def _stubs(html: str) -> list[dict[str, Any]]:
    """What each diagram on a page asked the renderer for."""
    return [json.loads(m) for m in re.findall(r"data-stub='([^']*)'", html)]


class TestTheBundledTemplates:
    def test_default_is_the_site_publish_has_always_written(self) -> None:
        template = load_bundled("default")
        assert "default" in bundled_names()
        assert template.layout == "sidebar"
        assert [(s.title, s.kind) for s in template.sections] == [
            ("Start", "overview"),
            ("Start", "catalogue"),
            ("Views", "views"),
            ("Documentation", "docs"),
            ("Decisions", "decisions"),
        ]

    def test_an_unknown_name_lists_the_bundled_ones(self) -> None:
        with pytest.raises(
            TemplateError,
            match=r'"nope".*bundled: architecture-portal, architecture-view, default',
        ):
            load_bundled("nope")


class TestMistakesNameTheirPlace:
    def test_no_template_file(self, tmp_path: Path) -> None:
        assert "no template.yaml" in _error(tmp_path)

    def test_not_yaml_says_which_line(self, tmp_path: Path) -> None:
        _template(tmp_path, "name: X\nsections: [\n  - a: b\n")
        assert re.search(r"template\.yaml, line \d+: not valid YAML", _error(tmp_path))

    def test_an_unknown_key(self, tmp_path: Path) -> None:
        _template(
            tmp_path, "name: X\ncolour: red\nsections: [{title: A, kind: docs}]\n"
        )
        assert "template.yaml: colour: unknown key" in _error(tmp_path)

    def test_a_missing_key(self, tmp_path: Path) -> None:
        _template(tmp_path, "sections: [{title: A, kind: docs}]\n")
        assert "template.yaml: name: is required" in _error(tmp_path)

    def test_an_unknown_kind_lists_the_kinds(self, tmp_path: Path) -> None:
        _template(
            tmp_path,
            "name: X\nsections:\n  - {title: A, kind: docs}\n  - {title: B, kind: data-flw}\n",
        )
        message = _error(tmp_path)
        assert 'sections[1].kind: unknown kind "data-flw"' in message
        assert "overview, dashboard, catalogue, views, docs, decisions" in message

    def test_a_title_yaml_did_not_read_as_text_says_to_quote_it(
        self, tmp_path: Path
    ) -> None:
        _template(tmp_path, "name: X\nsections: [{title: no, kind: docs}]\n")
        message = _error(tmp_path)
        assert "sections[0].title: must be text, not false" in message
        assert "put it in quotes" in message

    def test_only_a_views_section_selects(self, tmp_path: Path) -> None:
        _template(
            tmp_path,
            "name: X\nsections: [{title: A, kind: docs, select: {type: container}}]\n",
        )
        assert "sections[0].select: only a views section selects" in _error(tmp_path)

    def test_an_unknown_view_type(self, tmp_path: Path) -> None:
        _template(
            tmp_path,
            "name: X\nsections:\n"
            "  - {title: A, kind: views, select: {type: [container, boxes]}}\n",
        )
        assert 'sections[0].select.type[1]: unknown view type "boxes"' in _error(
            tmp_path
        )

    def test_an_unknown_layout(self, tmp_path: Path) -> None:
        _template(
            tmp_path, "name: X\nlayout: grid\nsections: [{title: A, kind: docs}]\n"
        )
        assert (
            'layout: unknown layout "grid" (layouts: sidebar, tabs, portal)'
            in _error(tmp_path)
        )

    def test_no_sections(self, tmp_path: Path) -> None:
        _template(tmp_path, "name: X\nsections: []\n")
        assert "sections: must list at least one section" in _error(tmp_path)

    @pytest.mark.parametrize(
        ("frame", "problem"),
        [
            ("<html>$title $colour $content</html>", "unknown placeholder $colour"),
            ("<html>$title</html>", "has no $content"),
            ("<html>$content costs $5</html>", "a stray $"),
        ],
    )
    def test_a_frame_with_a_placeholder_c4studio_does_not_fill(
        self, tmp_path: Path, frame: str, problem: str
    ) -> None:
        _template(
            tmp_path, "name: X\nsections: [{title: A, kind: docs}]\n", page_html=frame
        )
        assert problem in _error(tmp_path)


class TestChoosingATemplate:
    def test_nothing_chosen_is_default(self) -> None:
        assert resolve_template(None, parse_dsl(WORKSPACE), None).origin == "default"

    def test_a_folder_relative_to_the_workspace(self, tmp_path: Path) -> None:
        _template(
            tmp_path / "site-template",
            "name: Mine\nsections: [{title: A, kind: docs}]\n",
        )
        chosen = resolve_template("site-template", parse_dsl(WORKSPACE), tmp_path)
        assert chosen.name == "Mine"

    def test_the_workspace_property(self, tmp_path: Path) -> None:
        _template(
            tmp_path / "t", "name: From property\nsections: [{title: A, kind: docs}]\n"
        )
        workspace = parse_dsl(
            WORKSPACE.replace(
                "model {",
                'properties {\n "c4studio.publish.template" "./t"\n }\n model {',
                1,
            )
        )
        assert resolve_template(None, workspace, tmp_path).name == "From property"

    def test_the_option_beats_the_property(self, tmp_path: Path) -> None:
        workspace = parse_dsl(
            WORKSPACE.replace(
                "model {",
                'properties {\n "c4studio.publish.template" "./t"\n }\n model {',
                1,
            )
        )
        assert resolve_template("default", workspace, tmp_path).origin == "default"

    def test_a_missing_folder(self, tmp_path: Path) -> None:
        with pytest.raises(TemplateError, match="no template folder at"):
            resolve_template("./absent", parse_dsl(WORKSPACE), tmp_path)

    def test_an_unknown_name(self, tmp_path: Path) -> None:
        with pytest.raises(TemplateError, match=r'no template named "fancy"'):
            resolve_template("fancy", parse_dsl(WORKSPACE), tmp_path)


@pytest.mark.usefixtures("stubbed_render")
class TestCopying:
    def test_a_copy_has_every_file_and_publishes_the_same_site(
        self, tmp_path: Path
    ) -> None:
        written = copy_template("default", tmp_path / "mine")
        assert sorted(p.name for p in written) == [
            "page.html",
            "site.css",
            "template.yaml",
        ]
        workspace = parse_dsl(WORKSPACE)
        publish(workspace, tmp_path / "a")
        publish(workspace, tmp_path / "b", template=str(tmp_path / "mine"))
        a = {
            p.relative_to(tmp_path / "a"): p.read_bytes()
            for p in (tmp_path / "a").rglob("*.*")
        }
        b = {
            p.relative_to(tmp_path / "b"): p.read_bytes()
            for p in (tmp_path / "b").rglob("*.*")
        }
        assert a == b

    def test_it_will_not_copy_over_anything(self, tmp_path: Path) -> None:
        (tmp_path / "taken").mkdir()
        (tmp_path / "taken" / "notes.txt").write_text("mine")
        with pytest.raises(TemplateError, match="is not empty"):
            copy_template("default", tmp_path / "taken")


@pytest.mark.usefixtures("stubbed_render")
class TestWhatASitePublishes:
    def _publish(self, tmp_path: Path, spec: str, **files: str) -> Path:
        folder = _template(tmp_path / "template", spec, **files)
        out = tmp_path / "site"
        publish(parse_dsl(WORKSPACE), out, template=str(folder))
        return out

    def test_a_views_section_takes_only_what_it_selects(self, tmp_path: Path) -> None:
        out = self._publish(
            tmp_path,
            "name: X\nsections:\n"
            "  - {title: Overview, kind: overview}\n"
            "  - {title: Containers, kind: views, select: {type: container}}\n"
            "  - {title: Elements, kind: catalogue}\n",
        )
        assert sorted(p.name for p in (out / "views").iterdir()) == ["containers.html"]
        # A box opens a view only if the site has it: the Shop system's
        # context view is not published, so it opens the element's page.
        index = (out / "index.html").read_text(encoding="utf-8")
        assert "views/context.html" not in index
        shop = (out / "elements" / "s.html").read_text(encoding="utf-8")
        assert "views/context.html" not in shop

    def test_keys_select_by_pattern(self, tmp_path: Path) -> None:
        out = self._publish(
            tmp_path,
            "name: X\nsections:\n"
            "  - {title: C, kind: views, select: {key: ['Con*']}}\n",
        )
        assert sorted(p.name for p in (out / "views").iterdir()) == [
            "containers.html",
            "context.html",
        ]

    def test_without_a_catalogue_nothing_links_to_an_element_page(
        self, tmp_path: Path
    ) -> None:
        out = self._publish(
            tmp_path,
            "name: X\nsections:\n"
            "  - {title: Overview, kind: overview}\n"
            "  - {title: Views, kind: views}\n",
        )
        assert not (out / "elements").exists()
        for page in out.rglob("*.html"):
            text = page.read_text(encoding="utf-8")
            assert "elements/" not in text, page
            for stub in _stubs(text):
                assert all("elements/" not in href for href in stub["links"].values())

    def test_a_view_two_sections_select_is_written_once(self, tmp_path: Path) -> None:
        folder = _template(
            tmp_path / "template",
            "name: X\nsections:\n"
            "  - {title: Systems, kind: views, select: {type: [systemContext, container]}}\n"
            "  - {title: Containers, kind: views, select: {type: container}}\n",
        )
        written = publish(parse_dsl(WORKSPACE), tmp_path / "site", template=str(folder))
        paths = [p.name for p in written]
        assert paths.count("containers.html") == 1

    def test_the_templates_stylesheet_and_frame(self, tmp_path: Path) -> None:
        out = self._publish(
            tmp_path,
            "name: X\nsections: [{title: Overview, kind: overview}]\n",
            site_css="body { color: hotpink; }\n",
            page_html="<!DOCTYPE html><title>$title</title><link href='$stylesheet'>"
            "<div class='mine'>$nav$subnav$content</div>",
        )
        assert (out / "site.css").read_text() == "body { color: hotpink; }\n"
        index = (out / "index.html").read_text(encoding="utf-8")
        assert index.startswith(
            "<!DOCTYPE html><title>Shop</title><link href='site.css'>"
        )
        assert "<div class='mine'><nav>" in index


@pytest.mark.usefixtures("stubbed_render")
class TestTheTabsLayout:
    SPEC = (
        "name: X\nlayout: tabs\nsections:\n"
        "  - {title: Overview, kind: overview}\n"
        "  - {title: Context, kind: views, select: {type: [systemLandscape, systemContext]}}\n"
        "  - {title: Components, kind: views, select: {type: component}}\n"
        "  - {title: Elements, kind: catalogue}\n"
    )

    @pytest.fixture()
    def out(self, tmp_path: Path) -> Path:
        folder = _template(tmp_path / "template", self.SPEC)
        publish(parse_dsl(WORKSPACE), tmp_path / "site", template=str(folder))
        return tmp_path / "site"

    def test_a_tab_per_title_in_order_each_opening_its_first_page(
        self, out: Path
    ) -> None:
        page = (out / "views" / "landscape.html").read_text(encoding="utf-8")
        tabs = re.findall(
            r'<li><a href="([^"]+)"[^>]*>([^<]+)</a></li>', page.split("</header>")[0]
        )
        assert tabs == [
            ("../index.html", "Overview"),
            ("../views/landscape.html", "Context"),
            ("../views/components.html", "Components"),
            ("../elements/index.html", "Elements"),
        ]

    def test_the_current_tab_is_marked(self, out: Path) -> None:
        page = (out / "views" / "context.html").read_text(encoding="utf-8")
        assert re.search(r'class="current" aria-current="page">Context<', page)
        element = (out / "elements" / "api.html").read_text(encoding="utf-8")
        assert re.search(r'class="current" aria-current="page">Elements<', element)

    def test_a_tab_with_several_pages_lists_them_down_the_side(self, out: Path) -> None:
        page = (out / "views" / "context.html").read_text(encoding="utf-8")
        assert '<nav class="subnav" aria-label="Context">' in page
        assert page.count('href="../views/landscape.html"') == 2  # the tab and the list

    def test_a_tab_with_one_page_has_no_side_list(self, out: Path) -> None:
        page = (out / "views" / "components.html").read_text(encoding="utf-8")
        assert "subnav" not in page

    def test_the_stylesheet_has_the_tab_rules(self, out: Path) -> None:
        assert "nav.tabs" in (out / "site.css").read_text(encoding="utf-8")


class TestTheCommand:
    def test_list_templates_needs_no_workspace(self) -> None:
        result = CliRunner().invoke(cli, ["publish", "--list-templates"])
        assert result.exit_code == 0, result.output
        assert result.output.splitlines() == [
            "architecture-portal\tportal\tArchitecture Portal",
            "architecture-view\ttabs\tArchitecture View",
            "default\tsidebar\tDefault",
        ]

    def test_copy_template(self, tmp_path: Path) -> None:
        result = CliRunner().invoke(
            cli, ["publish", "--copy-template", "default", str(tmp_path / "mine")]
        )
        assert result.exit_code == 0, result.output
        assert (tmp_path / "mine" / "template.yaml").is_file()

    def test_a_bad_template_is_a_message_and_nothing_is_written(
        self, tmp_path: Path
    ) -> None:
        source = tmp_path / "shop.dsl"
        source.write_text(WORKSPACE, encoding="utf-8")
        _template(tmp_path / "broken", "name: X\nsections: [{title: A, kind: nope}]\n")
        result = CliRunner().invoke(
            cli,
            [
                "publish",
                str(source),
                "-o",
                str(tmp_path / "site"),
                "--template",
                "broken",
            ],
        )
        assert result.exit_code != 0
        assert 'sections[0].kind: unknown kind "nope"' in result.output
        assert "Traceback" not in result.output
        assert not (tmp_path / "site").exists()
