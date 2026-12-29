"""The bundled ``architecture-view`` template and the sample that fills it (PP-311).

``samples/structurizr/complete/insurance-claims/`` names the template in its
workspace properties and keeps every file the template reads beside it,
so publishing it exercises every section kind at once. The template must
also publish a workspace that has none of those files.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from c4studio.languages.structurizr.dsl import parse_dsl, parse_dsl_file
from c4studio.publish import publish
from c4studio.publish.template import bundled_names, load_bundled

SAMPLES = Path(__file__).resolve().parent.parent.parent / "samples" / "structurizr"
SAMPLE = SAMPLES / "complete/insurance-claims" / "workspace.dsl"


def test_the_template_is_bundled_with_its_tabs() -> None:
    assert "architecture-view" in bundled_names()
    template = load_bundled("architecture-view")
    assert template.name == "Architecture View"
    assert template.layout == "tabs"
    assert [s.title for s in template.sections] == [
        "Overview",
        "Capabilities",
        "Data flow",
        "Data lineage",
        "Context",
        "Containers",
        "Components",
        "Requirements",
        "Records",
        "Decisions",
        "Elements",
    ]
    assert all(s.optional for s in template.sections if s.source or s.glossary)


@pytest.fixture(scope="module")
def site(tmp_path_factory: pytest.TempPathFactory) -> tuple[Path, list[str]]:
    """The sample published as it asks to be, the renderer stubbed."""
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
        out = tmp_path_factory.mktemp("site")
        warnings: list[str] = []
        publish(
            parse_dsl_file(SAMPLE),
            out,
            source_dir=SAMPLE.parent,
            warn=warnings.append,
        )
    return out, warnings


def test_the_sample_publishes_without_a_warning(site: tuple[Path, list[str]]) -> None:
    _, warnings = site
    assert warnings == []


def test_every_tab_has_pages(site: tuple[Path, list[str]]) -> None:
    out, _ = site
    index = (out / "index.html").read_text()
    for tab in (
        "Overview",
        "Capabilities",
        "Data flow",
        "Data lineage",
        "Context",
        "Containers",
        "Components",
        "Requirements",
        "Decisions",
        "Elements",
    ):
        assert f">{tab}</a></li>" in index, tab
    assert len(list((out / "records/requirements").glob("req-*.html"))) == 4
    assert (out / "decisions/2.html").is_file()
    assert (out / "data-flow/data-flow/firstnotice.html").is_file()


def test_the_capability_map_reaches_four_levels(site: tuple[Path, list[str]]) -> None:
    out, _ = site
    index = (out / "capabilities/capabilities/index.html").read_text()
    assert "18 capabilities in 4 levels" in index
    claims = (out / "capabilities/capabilities/claims.html").read_text()
    assert ">Bureau checks</a>" in claims


def test_lineage_shows_where_customer_data_travels(
    site: tuple[Path, list[str]],
) -> None:
    out, _ = site
    page = (out / "data-lineage/data-lineage/customer.html").read_text()
    assert '<span class="status">PII</span>' in page
    assert "Read from a copy, not from the system of record" in page
    assert "not traced to it" in page


def test_a_record_links_both_ways(site: tuple[Path, list[str]]) -> None:
    out, _ = site
    record = (out / "records/requirements/req-010.html").read_text()
    assert '<a href="../../elements/warehouse.html">Data Warehouse</a>' in record
    warehouse = (out / "elements/warehouse.html").read_text()
    assert "<h2>Requirements</h2>" in warehouse
    assert "<h2>Capabilities</h2>" in warehouse
    assert "<h2>Data lineage</h2>" in warehouse


@pytest.mark.usefixtures("stubbed_render")
def test_the_template_publishes_a_workspace_with_none_of_its_files(
    tmp_path: Path,
) -> None:
    workspace = parse_dsl_file(SAMPLES / "start-here/internet-banking/workspace.dsl")
    warnings: list[str] = []
    out = tmp_path / "site"
    publish(
        workspace,
        out,
        template="architecture-view",
        source_dir=tmp_path,
        warn=warnings.append,
    )
    index = (out / "index.html").read_text()
    assert ">Capabilities</a>" not in index
    assert ">Requirements</a>" not in index
    # The model names no data, and both data sections are optional.
    assert ">Data flow</a>" not in index
    assert ">Data lineage</a>" not in index
    assert warnings == []


@pytest.mark.usefixtures("stubbed_render")
def test_a_site_without_an_overview_still_opens_at_index(tmp_path: Path) -> None:
    folder = tmp_path / "tpl"
    folder.mkdir()
    (folder / "template.yaml").write_text(
        "name: T\nlayout: tabs\nsections:\n  - {title: Elements, kind: catalogue}\n"
    )
    out = tmp_path / "site"
    publish(
        parse_dsl('workspace "W" { model { a = softwareSystem "A" } }'),
        out,
        template=str(folder),
    )
    index = (out / "index.html").read_text()
    assert 'content="0; url=elements/index.html"' in index
    assert '<a href="elements/index.html">' in index
