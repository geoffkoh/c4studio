"""The ``portal`` layout, the ``dashboard`` kind, capability highlight
diagrams and the bundled ``architecture-portal`` template (PP-316)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from c4studio.languages.structurizr.dsl import parse_dsl, parse_dsl_file
from c4studio.lint.model import ModelIndex
from c4studio.publish import publish
from c4studio.publish.highlight import (
    CONTEXT_OPACITY,
    CONTEXT_TAG,
    MAX_BOXES,
    highlight_view,
)
from c4studio.publish.layouts import (
    PORTAL_STYLESHEET,
    TABS_STYLESHEET,
    builtin_frame,
    builtin_stylesheet,
)
from c4studio.publish.sections import (
    Tally,
    nouns,
    status_headline,
    status_text,
    status_tone,
    status_word,
    tallies,
)
from c4studio.publish.sections.dashboard import STYLESHEET as DASHBOARD
from c4studio.publish.template import load_bundled, load_template
from c4studio.publish.yamlfile import TemplateError

ROOT = Path(__file__).resolve().parent.parent.parent
SAMPLE = ROOT / "samples" / "structurizr" / "complete/insurance-claims"

DSL = """
workspace "Shop" "Everything a customer buys" {
    model {
        u = person "Customer"
        s = softwareSystem "Shop" {
            web = container "Web" "" "React"
            api = container "API" "" "Kotlin" {
                orders = component "Orders"
                stock = component "Stock"
            }
            db = container "Database"
        }
        pay = softwareSystem "Payments" {
            gateway = container "Gateway"
        }
        mail = softwareSystem "Mail"
        u -> web "Shops with"
        web -> orders "Places orders with"
        orders -> db "Stores orders in"
        orders -> gateway "Takes payment through"
        stock -> mail "Warns of low stock through"
    }
    views {
        systemLandscape "Landscape" {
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


def _template(folder: Path, body: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "template.yaml").write_text(body, encoding="utf-8")
    return folder


# --- the layout ---------------------------------------------------------------------


@pytest.fixture()
def portal(tmp_path: Path, stubbed_render: None) -> Path:
    template = _template(
        tmp_path / "t",
        "name: P\nlayout: portal\nsections:\n"
        "  - title: Overview\n    kind: dashboard\n"
        "  - title: Views\n    kind: views\n"
        "  - title: Elements\n    kind: catalogue\n",
    )
    out = tmp_path / "site"
    publish(parse_dsl(DSL), out, template=load_template(template))
    return out


def test_the_portal_has_an_app_bar_with_a_place_for_search(portal: Path) -> None:
    page = (portal / "views" / "containers.html").read_text(encoding="utf-8")
    assert '<body class="portal">' in page
    assert '<a class="portal-brand" href="../index.html">' in page
    assert "<span>Shop</span>" in page
    # The viewer's search goes here; without script it is an empty slot.
    assert '<span class="c4v-app-search"></span>' in page
    assert '<a href="../views/landscape.html" class="current"' in page


def test_the_side_list_is_the_tab_s_pages(portal: Path) -> None:
    page = (portal / "views" / "containers.html").read_text(encoding="utf-8")
    side = page[page.index('<nav class="subnav"') :]
    side = side[: side.index("</nav>")]
    assert side.count("<li>") == 3
    assert 'href="../views/containers.html" class="current"' in side


def test_breadcrumbs_say_where_a_page_sits(portal: Path) -> None:
    index = (portal / "index.html").read_text(encoding="utf-8")
    assert 'class="crumbs"' not in index  # the front page needs none
    first = (portal / "views" / "landscape.html").read_text(encoding="utf-8")
    assert (
        '<ol><li><a href="../index.html">Home</a></li>'
        '<li aria-current="page">Views</li></ol>'
    ) in first
    later = (portal / "views" / "components.html").read_text(encoding="utf-8")
    assert (
        '<li><a href="../views/landscape.html">Views</a></li>'
        '<li aria-current="page">Components</li>'
    ) in later


def test_every_page_has_the_footer(portal: Path) -> None:
    for page in portal.rglob("*.html"):
        assert '<footer class="site-footer">' in page.read_text(encoding="utf-8")


def test_the_page_sits_in_a_card_after_the_breadcrumbs(portal: Path) -> None:
    page = (portal / "views" / "components.html").read_text(encoding="utf-8")
    assert page.index('class="crumbs"') < page.index('<div class="page">')


def test_the_stylesheet_builds_on_the_tabs_one() -> None:
    sheet = builtin_stylesheet("portal")
    assert TABS_STYLESHEET in sheet and sheet.endswith(PORTAL_STYLESHEET)
    # Its defaults give way to any theme's tokens.
    assert PORTAL_STYLESHEET.lstrip().startswith(":where(:root)")
    assert "portal" not in builtin_stylesheet("tabs")


def test_the_dashboard_rules_come_only_with_a_dashboard() -> None:
    assert DASHBOARD in builtin_stylesheet("portal", ["dashboard"])
    assert DASHBOARD not in builtin_stylesheet("portal", ["overview"])


def test_only_the_portal_frame_places_breadcrumbs_and_footer() -> None:
    assert "$breadcrumbs" in builtin_frame("portal")
    assert "$footer" in builtin_frame("portal")
    for layout in ("sidebar", "tabs"):
        assert "$breadcrumbs" not in builtin_frame(layout)
        assert "$footer" not in builtin_frame(layout)


def test_any_frame_may_place_breadcrumbs_and_footer(
    tmp_path: Path, stubbed_render: None
) -> None:
    template = _template(
        tmp_path / "t",
        "name: T\nlayout: tabs\nsections:\n  - title: Views\n    kind: views\n",
    )
    (template / "page.html").write_text(
        "<html><body>$nav$breadcrumbs<main>$content</main>$footer</body></html>",
        encoding="utf-8",
    )
    out = tmp_path / "site"
    publish(parse_dsl(DSL), out, template=load_template(template))
    page = (out / "views" / "containers.html").read_text(encoding="utf-8")
    assert 'class="crumbs"' in page and 'class="site-footer"' in page


# --- the dashboard -----------------------------------------------------------------


def test_a_site_has_one_front_page(tmp_path: Path) -> None:
    for kinds in (("overview", "dashboard"), ("dashboard", "dashboard")):
        folder = _template(
            tmp_path / "-".join(kinds),
            "name: T\nsections:\n"
            + "".join(
                f"  - title: {k}{i}\n    kind: {k}\n" for i, k in enumerate(kinds)
            ),
        )
        with pytest.raises(TemplateError, match=r"sections\[1\]\.kind: a site has one"):
            load_template(folder)


def test_two_overviews_are_still_allowed(tmp_path: Path) -> None:
    folder = _template(
        tmp_path / "t",
        "name: T\nsections:\n  - {title: A, kind: overview}\n"
        "  - {title: B, kind: overview}\n",
    )
    assert len(load_template(folder).sections) == 2


def test_the_dashboard_counts_the_model(portal: Path) -> None:
    index = (portal / "index.html").read_text(encoding="utf-8")
    assert "<h1>Shop</h1>" in index
    assert "Everything a customer buys" in index
    stats = index[index.index('<div class="dash-stats">') :]
    stats = (
        stats[: stats.index('<div class="dash-grid">')]
        if "dash-grid" in stats
        else stats
    )
    # 1 person, 3 systems, 4 containers, 2 components.
    assert (
        '<span class="stat-value">10</span><span class="stat-label">Elements</span>'
        in stats
    )
    assert "1 person · 3 systems · 4 containers · 2 components" in stats
    assert (
        '<span class="stat-value">3</span><span class="stat-label">Views</span>'
        in stats
    )
    assert (
        '<span class="stat-value">5</span><span class="stat-label">Relationships</span>'
        in stats
    )
    assert 'href="elements/index.html"' in stats


def test_with_nothing_to_report_the_dashboard_has_no_cards(portal: Path) -> None:
    index = (portal / "index.html").read_text(encoding="utf-8")
    assert '<div class="dash-grid">' not in index


def test_key_views_open_with_the_widest_picture(portal: Path) -> None:
    index = (portal / "index.html").read_text(encoding="utf-8")
    cards = re.findall(r'<a class="view-card" href="([^"]+)"', index)
    assert cards == [
        "views/landscape.html",
        "views/containers.html",
        "views/components.html",
    ]
    assert '<span class="view-type">System landscape</span>' in index


@pytest.mark.parametrize(
    ("status", "tone"),
    [
        ("Accepted", "good"),
        ("Implemented", "good"),
        ("Met", "good"),
        ("Partially met", "warn"),
        ("Not met", "bad"),
        ("Proposed", "warn"),
        ("In progress", "warn"),
        ("Superseded by ADR-7", "bad"),
        ("Rejected", "bad"),
        ("Parked", ""),
    ],
)
def test_a_status_has_a_tone(status: str, tone: str) -> None:
    assert status_tone(status) == tone


def test_the_headline_counts_what_is_settled() -> None:
    counted = (
        Tally("Accepted", 2, "good"),
        Tally("Proposed", 1, "warn"),
        Tally("Implemented", 3, "good"),
    )
    assert status_headline(counted) == "5 of 6 accepted or implemented"
    assert status_headline((Tally("Draft", 2, "warn"),)) == ""


def test_a_status_reads_as_text() -> None:
    linked = "Superseded by [3. Post as events](0003-post-as-events.md)\n\nmore"
    assert status_text(linked) == "Superseded by 3. Post as events"
    assert status_word(linked) == "Superseded"
    assert status_word("Accepted") == "Accepted"
    assert status_text("") == status_word("  ") == ""


def test_statuses_are_counted_by_what_they_are() -> None:
    counted = tallies(
        ["Accepted", "Superseded by [2](0002.md)", "Superseded by [4](0004.md)", ""]
    )
    assert counted == (
        Tally("Accepted", 1, "good"),
        Tally("Superseded", 2, "bad"),
        Tally("No status", 1, ""),
    )


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        ("Requirements", ("requirement", "requirements")),
        ("Policies", ("policy", "policies")),
        ("Risks", ("risk", "risks")),
        ("Business rules", ("record", "records")),
        ("Process", ("record", "records")),
    ],
)
def test_a_records_section_names_what_it_holds(
    title: str, expected: tuple[str, str]
) -> None:
    assert nouns(title, ("record", "records")) == expected


# --- capability highlight diagrams ---------------------------------------------------


def test_a_highlight_draws_the_realisers_and_one_step_of_context() -> None:
    workspace = parse_dsl(DSL)
    index = ModelIndex(workspace)
    found = highlight_view(workspace, index, "k", "Ordering", ["orders"])
    assert found is not None
    assert found.realisers == ("orders",)
    # Web and Database are containers of the same system; the Gateway
    # lives in another system, so it is drawn as that system.
    assert set(found.context) == {"web", "db", "pay"}
    assert set(found.view.included_ids) == {"orders", "web", "db", "pay"}
    lines = {
        (r.source_id, r.destination_id) for r in found.workspace.model.relationships
    }
    assert lines == {("web", "orders"), ("orders", "db"), ("orders", "pay")}


def test_an_end_inside_a_realiser_is_drawn_as_it() -> None:
    workspace = parse_dsl(DSL)
    found = highlight_view(workspace, ModelIndex(workspace), "k", "Shop", ["s"])
    assert found is not None
    assert found.realisers == ("s",)
    lines = {
        (r.source_id, r.destination_id) for r in found.workspace.model.relationships
    }
    assert lines == {("u", "s"), ("s", "pay"), ("s", "mail")}


def test_a_realiser_inside_another_is_drawn_once() -> None:
    workspace = parse_dsl(DSL)
    found = highlight_view(
        workspace, ModelIndex(workspace), "k", "API", ["api", "stock"]
    )
    assert found is not None
    assert found.realisers == ("api",)


def test_the_context_is_faded_in_the_copy_only() -> None:
    workspace = parse_dsl(DSL)
    styles_before = list(workspace.views.configuration.styles.element_styles)
    found = highlight_view(
        workspace, ModelIndex(workspace), "k", "Ordering", ["orders"]
    )
    assert found is not None
    faded = found.workspace.model.find_element("db")
    assert faded is not None and CONTEXT_TAG in faded.tags
    lit = found.workspace.model.find_element("orders")
    assert lit is not None and CONTEXT_TAG not in lit.tags
    style = found.workspace.views.configuration.styles.element_styles[-1]
    assert (style.tag, style.opacity) == (CONTEXT_TAG, CONTEXT_OPACITY)
    # The real workspace is left alone.
    real = workspace.model.find_element("db")
    assert real is not None and CONTEXT_TAG not in real.tags
    assert workspace.views.configuration.styles.element_styles == styles_before
    assert all(CONTEXT_TAG not in r.tags for r in workspace.model.relationships)
    assert found.view.key.startswith("c4studio:publish:")


def _estate(systems: int) -> str:
    """A model of ``systems`` systems, each with a front and a back
    container, the first few in a group."""
    body = []
    for i in range(systems):
        system = (
            f's{i} = softwareSystem "S{i}" {{\n'
            f'    f{i} = container "F{i}"\n'
            f'    b{i} = container "B{i}"\n'
            "}"
        )
        body.append(f'group "Estate" {{\n{system}\n}}' if i < 2 else system)
    body.append('o = softwareSystem "Outside"')
    body.append('f0 -> f1 "Calls"')
    body.append('b0 -> o "Reports to"')
    model = "\n".join(body)
    return f"workspace {{\nmodel {{\n{model}\n}}\nviews {{\n}}\n}}"


def test_a_capability_across_the_estate_is_drawn_as_its_systems() -> None:
    workspace = parse_dsl(_estate(MAX_BOXES + 1))
    claimed = [f"f{i}" for i in range(MAX_BOXES + 1)]
    found = highlight_view(workspace, ModelIndex(workspace), "k", "All", claimed)
    assert found is not None
    assert found.realisers == tuple(f"s{i}" for i in range(MAX_BOXES + 1))
    lines = {
        (r.source_id, r.destination_id) for r in found.workspace.model.relationships
    }
    # S0 is drawn for its front container: the back one's line to Outside
    # is not the capability's, so it is not drawn.
    assert lines == {("s0", "s1")}
    assert found.context == ()


def test_a_few_realisers_are_drawn_as_themselves() -> None:
    workspace = parse_dsl(_estate(MAX_BOXES))
    claimed = [f"f{i}" for i in range(MAX_BOXES)]
    found = highlight_view(workspace, ModelIndex(workspace), "k", "Most", claimed)
    assert found is not None
    assert found.realisers == tuple(claimed)


def test_a_highlight_draws_no_groups() -> None:
    workspace = parse_dsl(_estate(MAX_BOXES + 1))
    found = highlight_view(workspace, ModelIndex(workspace), "k", "All", ["f0", "f2"])
    assert found is not None
    for each in ("s0", "f0"):
        box = found.workspace.model.find_element(each)
        assert box is not None and not box.group
    real = workspace.model.find_element("s0")
    assert real is not None and real.group == "Estate"


def test_nothing_known_draws_nothing() -> None:
    workspace = parse_dsl(DSL)
    assert highlight_view(workspace, ModelIndex(workspace), "k", "X", ["nope"]) is None
    assert highlight_view(workspace, ModelIndex(workspace), "k", "X", []) is None


# --- the bundled template ------------------------------------------------------------


def test_the_portal_template_is_interactive_and_themed() -> None:
    template = load_bundled("architecture-portal")
    assert template.layout == "portal"
    assert template.interactive
    assert template.theme == "corporate"
    assert template.kinds()[0] == "dashboard"
    assert all(s.optional for s in template.sections if s.source or s.glossary)


@pytest.fixture(scope="module")
def sample_site(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, list[str]]:
    """The sample published with ``architecture-portal``, the renderer
    stubbed."""
    import importlib
    import pkgutil
    import sys

    import c4studio.publish
    from tests.conftest import stub_render_view

    with pytest.MonkeyPatch.context() as patch:
        for info in pkgutil.walk_packages(
            c4studio.publish.__path__, prefix="c4studio.publish."
        ):
            importlib.import_module(info.name)
        for name, module in list(sys.modules.items()):
            if name.startswith("c4studio.publish") and hasattr(module, "render_view"):
                patch.setattr(module, "render_view", stub_render_view)
        out = tmp_path_factory.mktemp("portal")
        warnings: list[str] = []
        publish(
            parse_dsl_file(SAMPLE / "workspace.dsl"),
            out,
            template="architecture-portal",
            source_dir=SAMPLE,
            warn=warnings.append,
        )
    return out, warnings


def test_the_sample_publishes_with_the_portal(
    sample_site: tuple[Path, list[str]],
) -> None:
    out, warnings = sample_site
    assert warnings == []
    assert (out / "model.js").is_file()
    assert (out / "assets" / "viewer.js").is_file()
    assert (out / "assets" / "theme" / "theme.css").is_file()


def test_the_dashboard_reports_every_section(
    sample_site: tuple[Path, list[str]],
) -> None:
    out, _ = sample_site
    index = (out / "index.html").read_text(encoding="utf-8")
    cards = re.findall(
        r'<section class="dash-card"><h2><a href="([^"]+)">([^<]+)', index
    )
    assert [title for _, title in cards] == [
        "Capabilities",
        "Requirements",
        "Decisions",
    ]
    assert "14 of 18 realised · 1 overlap" in index
    assert "2 of 4 accepted" in index
    # Each level-1 capability is a row, linked to its page.
    assert re.search(
        r'<ul class="meters"><li><a href="capabilities/[^"]+">Policy</a>', index
    )


def test_a_capability_page_draws_where_it_lives(
    sample_site: tuple[Path, list[str]],
) -> None:
    out, _ = sample_site
    page = (
        out / "capabilities" / "capabilities" / "first-notice-of-loss.html"
    ).read_text(encoding="utf-8")
    assert "<h2>In the architecture</h2>" in page
    assert (
        'data-c4-capability="capabilities/capabilities/first-notice-of-loss.html"'
        in page
    )
    assert "c4studio:publish:capability:capabilities/capabilities/" in page
    # A gap has nothing to draw.
    gaps = [
        p
        for p in (out / "capabilities" / "capabilities").glob("*.html")
        if "A gap: no element claims" in p.read_text(encoding="utf-8")
    ]
    assert gaps
    for gap in gaps:
        assert "In the architecture" not in gap.read_text(encoding="utf-8")


def test_the_portal_site_reaches_nothing_outside_its_folder(
    sample_site: tuple[Path, list[str]],
) -> None:
    out, _ = sample_site
    site = out.resolve()
    for page in out.rglob("*.html"):
        text = page.read_text(encoding="utf-8")
        for ref in re.findall(r'<(?:script|link)\b[^>]*(?:src|href)="([^"]+)"', text):
            target = (page.parent / ref).resolve()
            assert target.is_relative_to(site) and target.is_file(), (page, ref)
        for ref in re.findall(r'<a\b[^>]*href="([^"#]+)', text):
            if re.match(r"[a-z]+:", ref):
                continue  # a link the model wrote, such as a URL property
            target = (page.parent / ref).resolve()
            assert target.is_relative_to(site) and target.is_file(), (page, ref)


# --- data sections with nothing to show ----------------------------------------------


def test_an_optional_data_flow_with_no_data_is_left_out(
    tmp_path: Path, stubbed_render: None
) -> None:
    template = _template(
        tmp_path / "t",
        "name: T\nlayout: portal\nsections:\n  - title: Overview\n    kind: dashboard\n"
        "  - title: Data flow\n    kind: data-flow\n    optional: true\n"
        "  - title: Data lineage\n    kind: data-lineage\n    optional: true\n",
    )
    out = tmp_path / "site"
    warnings: list[str] = []
    publish(parse_dsl(DSL), out, template=load_template(template), warn=warnings.append)
    assert warnings == []
    assert not (out / "data-flow").exists()
    assert not (out / "data-lineage").exists()
    assert ">Data flow</a>" not in (out / "index.html").read_text(encoding="utf-8")
