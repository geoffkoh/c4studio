"""The Meridian Bank sample and the ``architecture-portal`` template (PP-317).

``samples/structurizr/complete/meridian-bank/`` is a retail bank's estate written
to show the portal off: a four-level capability map with descriptions,
gaps and overlaps, data concepts, requirements at every status, ADRs
with one superseded, and docs. Its workspace names the template, so
publishing it as it asks fills every tab of the portal.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest

from c4studio.languages.structurizr.dsl import parse_dsl_file
from c4studio.lint.model import ModelIndex
from c4studio.publish import publish
from c4studio.publish.capabilities import claims, load_capabilities
from c4studio.publish.highlight import MAX_BOXES, highlight_view

SAMPLE = (
    Path(__file__).resolve().parent.parent.parent
    / "samples"
    / "structurizr"
    / "complete/meridian-bank"
    / "workspace.dsl"
)
CAPABILITIES = "capabilities/capabilities"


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


def test_the_sample_asks_for_the_portal() -> None:
    workspace = parse_dsl_file(SAMPLE)
    assert workspace.properties["c4studio.publish.template"] == "architecture-portal"
    assert workspace.diagnostics == []


def test_the_sample_publishes_without_a_warning(site: tuple[Path, list[str]]) -> None:
    _, warnings = site
    assert warnings == []


def test_every_tab_has_pages(site: tuple[Path, list[str]]) -> None:
    out, _ = site
    index = (out / "index.html").read_text()
    assert '<body class="portal">' in index
    for tab in (
        "Overview",
        "Capabilities",
        "Context",
        "Containers",
        "Components",
        "Flows",
        "Deployment",
        "Data flow",
        "Data lineage",
        "Requirements",
        "Decisions",
        "Documentation",
        "Elements",
    ):
        assert f">{tab}</a>" in index, tab
    assert len(list((out / "records/requirements").glob("req-*.html"))) == 8
    assert len(list((out / "decisions").glob("*.html"))) == 6
    assert (out / "data-flow/data-flow/instantpayment.html").is_file()
    assert (out / "data-lineage/data-lineage/customer.html").is_file()


def test_the_dashboard_reports_every_section(site: tuple[Path, list[str]]) -> None:
    out, _ = site
    index = (out / "index.html").read_text()
    assert "51 of 55 realised · 3 overlaps" in index
    assert "4 of 8 implemented or accepted" in index
    assert "4 of 6 accepted" in index


def test_the_capability_map_has_four_levels_gaps_and_overlaps(
    site: tuple[Path, list[str]],
) -> None:
    out, _ = site
    index = (out / CAPABILITIES / "index.html").read_text()
    assert "55 capabilities in 4 levels; 4 gaps, 3 overlaps" in index
    for gap in ("bulk-payments", "collections", "conduct-reporting"):
        assert "A gap:" in (out / CAPABILITIES / f"{gap}.html").read_text(), gap
    page = (out / CAPABILITIES / "pay.validate.html").read_text()
    assert "Level 3 · pay.validate" in page
    assert "An overlap: 2 elements claim this capability directly." in page


def test_every_realised_capability_draws_where_it_lives(
    site: tuple[Path, list[str]],
) -> None:
    out, _ = site
    pages = [p for p in (out / CAPABILITIES).glob("*.html") if p.name != "index.html"]
    assert len(pages) == 55
    for page in pages:
        text = page.read_text()
        path = f"{CAPABILITIES}/{page.name}"
        drawn = f'data-c4-capability="{path}"' in text
        assert drawn != ("A gap:" in text), page.name


def test_a_level_one_capability_is_drawn_as_systems(
    site: tuple[Path, list[str]],
) -> None:
    out, _ = site
    page = (out / CAPABILITIES / "payments.html").read_text()
    stub = re.search(r"data-stub='([^']*)'", page.split("In the architecture")[1])
    assert stub is not None
    asked = json.loads(stub.group(1))
    assert asked["view"] == f"c4studio:publish:capability:{CAPABILITIES}/payments.html"
    workspace = parse_dsl_file(SAMPLE)
    index = ModelIndex(workspace)
    capabilities = load_capabilities(SAMPLE.parent / "capabilities.yaml")
    payments = capabilities.find("Payments")
    assert payments is not None
    under = {id(node) for node in payments.walk()}
    claimed = [
        e.id
        for e in index.elements
        for ref in claims(e.properties.get("capability", ""))
        if id(capabilities.find(ref)) in under
    ]
    # More claimants than a diagram draws as themselves, so each is drawn
    # as its software system.
    assert len(set(claimed)) > MAX_BOXES
    found = highlight_view(workspace, index, "k", "Payments", claimed)
    assert found is not None
    assert all(index.by_id[r].kind == "softwareSystem" for r in found.realisers)


def test_a_superseded_decision_reads_as_text(site: tuple[Path, list[str]]) -> None:
    out, _ = site
    page = (out / "decisions/2.html").read_text()
    assert (
        '<span class="status tone-bad">Superseded by 3. Post to the ledger as events'
        in page
    )
    # The ADR's link to the decision superseding it reaches its page.
    assert '<a href="../decisions/3.html">3. Post to the ledger as events</a>' in page
    assert "0003-" not in page
    index = (out / "index.html").read_text()
    assert "Superseded<b>1</b>" in index


def test_a_requirement_links_both_ways(site: tuple[Path, list[str]]) -> None:
    out, _ = site
    record = (out / "records/requirements/req-001.html").read_text()
    assert 'href="../../elements/mobile.html"' in record
    mobile = (out / "elements/mobile.html").read_text()
    assert "<h2>Requirements</h2>" in mobile
    assert "<h2>Capabilities</h2>" in mobile


def test_the_site_reaches_nothing_outside_its_folder(
    site: tuple[Path, list[str]],
) -> None:
    out, _ = site
    root = out.resolve()
    for page in out.rglob("*.html"):
        text = page.read_text(encoding="utf-8")
        refs = re.findall(r'<(?:script|link)\b[^>]*(?:src|href)="([^"]+)"', text)
        refs += [
            ref
            for ref in re.findall(r'<a\b[^>]*href="([^"#]+)', text)
            if not re.match(r"[a-z]+:", ref)
        ]
        for ref in refs:
            target = (page.parent / ref).resolve()
            assert target.is_relative_to(root) and target.is_file(), (page, ref)
