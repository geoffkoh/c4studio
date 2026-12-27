"""The ``capability-map`` section kind (PP-309).

``capabilities.yaml`` holds capabilities as nesting, one to four levels,
ids optional; elements claim them with the ``capability`` property, and a
claim rolls up to every capability above. Plan:
``docs/publish-templates-plan.md``.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.publish import TemplateError, publish
from c4studio.publish.capabilities import load_capabilities
from c4studio.publish.layouts import builtin_stylesheet

MAP = """\
capabilities:
  - name: Trading
    children:
      - name: Order execution
        id: trade.exec
        description: Routing and filling orders.
        children:
          - name: Smart order routing
            children:
              - name: Venue selection
              - name: Child order slicing
      - name: Allocation
  - name: Risk
"""

WORKSPACE = """
workspace "Fund" {
    model {
        oms = softwareSystem "OMS" {
            properties {
                "capability" "TRADE.EXEC"
            }
        }
        ems = softwareSystem "EMS" {
            properties {
                "capability" " venue selection , trade.exec, Nowhere"
            }
        }
        risk = softwareSystem "Risk Engine"
        oms -> ems "Sends orders"
    }
    views {
        systemLandscape "Landscape" {
            include *
        }
    }
}
"""

TEMPLATE = """\
name: Capabilities
layout: tabs
sections:
  - title: Elements
    kind: catalogue
  - title: Capability footprint
    kind: capability-map
    source: capabilities.yaml
"""


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _error(text: str, tmp_path: Path) -> str:
    with pytest.raises(TemplateError) as caught:
        load_capabilities(_write(tmp_path / "capabilities.yaml", text))
    return str(caught.value)


# --- the map ------------------------------------------------------------------


def test_levels_come_from_nesting(tmp_path: Path) -> None:
    found = load_capabilities(_write(tmp_path / "c.yaml", MAP))
    levels = {node.name: node.level for node in found.all()}
    assert levels == {
        "Trading": 1,
        "Order execution": 2,
        "Smart order routing": 3,
        "Venue selection": 4,
        "Child order slicing": 4,
        "Allocation": 2,
        "Risk": 1,
    }
    venue = found.find("Venue selection")
    assert venue is not None
    assert [a.name for a in venue.ancestors()] == [
        "Smart order routing",
        "Order execution",
        "Trading",
    ]


def test_a_fifth_level_is_an_error_naming_its_place(tmp_path: Path) -> None:
    deep = MAP.replace(
        "              - name: Venue selection\n",
        "              - name: Venue selection\n"
        "                children:\n"
        "                  - name: Too deep\n",
    )
    message = _error(deep, tmp_path)
    assert (
        "capabilities[0].children[0].children[0].children[0].children[0]: "
        "a level 5 capability; a map has at most 4 levels"
    ) in message


def test_found_by_id_or_name_ignoring_case_and_space(tmp_path: Path) -> None:
    found = load_capabilities(_write(tmp_path / "c.yaml", MAP))
    exec_ = found.find("  TRADE.EXEC ")
    assert exec_ is not None and exec_.name == "Order execution"
    assert found.find("order execution") is exec_
    assert found.find("nothing") is None


def test_same_name_without_ids_asks_for_an_id(tmp_path: Path) -> None:
    text = (
        "capabilities:\n"
        "  - name: Trading\n    children:\n      - name: Reporting\n"
        "  - name: Risk\n    children:\n      - name: reporting\n"
    )
    message = _error(text, tmp_path)
    assert "capabilities[0].children[0]" in message
    assert "capabilities[1].children[0]" in message
    assert "give one of them an id" in message


def test_same_name_with_ids_is_allowed_but_the_name_is_ambiguous(
    tmp_path: Path,
) -> None:
    text = (
        "capabilities:\n"
        "  - name: Trading\n    children:\n"
        "      - name: Reporting\n        id: trade.rep\n"
        "  - name: Risk\n    children:\n"
        "      - name: Reporting\n        id: risk.rep\n"
    )
    found = load_capabilities(_write(tmp_path / "c.yaml", text))
    assert found.find("Reporting") is None
    assert "reporting" in found.ambiguous
    risk = found.find("risk.rep")
    assert risk is not None and risk.parent is not None
    assert risk.parent.name == "Risk"


def test_a_name_equal_to_another_id_asks_for_an_id(tmp_path: Path) -> None:
    text = "capabilities:\n  - name: A\n    id: risk\n  - name: Risk\n"
    assert 'its name "Risk" is the id of capabilities[0]' in _error(text, tmp_path)


def test_ids_must_differ(tmp_path: Path) -> None:
    text = "capabilities:\n  - name: A\n    id: x\n  - name: B\n    id: X\n"
    assert 'capabilities[1].id: "X" is also the id of capabilities[0]' in _error(
        text, tmp_path
    )


def test_a_name_yaml_did_not_read_as_text_asks_for_quotes(tmp_path: Path) -> None:
    text = "capabilities:\n  - name: no\n"
    assert "capabilities[0].name: must be text, not false" in _error(text, tmp_path)


def test_unknown_key_and_empty_map_are_errors(tmp_path: Path) -> None:
    assert "capabilities[0].level: unknown key" in _error(
        "capabilities:\n  - name: A\n    level: 1\n", tmp_path
    )
    assert "must list at least one" in _error("capabilities: []\n", tmp_path)


def test_a_folder_is_not_a_map(tmp_path: Path) -> None:
    with pytest.raises(TemplateError, match="a capability map is a YAML file"):
        load_capabilities(tmp_path)


# --- publishing ---------------------------------------------------------------


@pytest.fixture()
def project(tmp_path: Path) -> Path:
    folder = tmp_path / "project"
    _write(folder / "capabilities.yaml", MAP)
    _write(folder / "tpl/template.yaml", TEMPLATE)
    return folder


def _publish(project: Path, out: Path, warnings: list[str] | None = None) -> None:
    publish(
        parse_dsl(WORKSPACE),
        out,
        template="tpl",
        source_dir=project,
        warn=None if warnings is None else warnings.append,
    )


def _box(page: str, name: str) -> str:
    """The class list of the box whose link reads ``name``."""
    found = re.search(
        r'<div class="([^"]+)"><div class="cap-head"><a href="[^"]+">'
        + re.escape(name)
        + "</a>",
        page,
    )
    assert found is not None, name
    return found.group(1)


@pytest.mark.usefixtures("stubbed_render")
def test_index_draws_two_levels_shaded_by_footprint(
    project: Path, tmp_path: Path
) -> None:
    out = tmp_path / "site"
    _publish(project, out)
    index = (out / "capabilities/capability-footprint/index.html").read_text()
    assert "7 capabilities in 4 levels; 3 gaps, 1 overlap" in index
    # Trading: OMS and EMS through children; Order execution: both directly.
    assert _box(index, "Trading") == "cap cap-l1 heat-4"
    assert _box(index, "Order execution") == "cap cap-l2 heat-4 overlap"
    assert _box(index, "Allocation") == "cap cap-l2 gap"
    assert _box(index, "Risk") == "cap cap-l1 gap"
    # Only two levels on the first page.
    assert "Smart order routing" not in index


@pytest.mark.usefixtures("stubbed_render")
def test_level_one_page_draws_levels_two_to_four(project: Path, tmp_path: Path) -> None:
    out = tmp_path / "site"
    _publish(project, out)
    page = (out / "capabilities/capability-footprint/trading.html").read_text()
    assert _box(page, "Order execution").startswith("cap cap-l2")
    assert _box(page, "Smart order routing") == "cap cap-l3 heat-2"
    labels = re.search(r'<ul class="cap-labels">(.*?)</ul>', page)
    assert labels is not None
    assert ">Venue selection</a>" in labels.group(1)
    assert 'class="gap">Child order slicing</a>' in labels.group(1)
    # Through a child: EMS claims Venue selection, both claim trade.exec.
    assert "<h2>Through a capability under it</h2>" in page
    assert "Venue selection</a></td>" in page


@pytest.mark.usefixtures("stubbed_render")
def test_capability_page_lists_claims_and_flags(project: Path, tmp_path: Path) -> None:
    out = tmp_path / "site"
    _publish(project, out)
    folder = out / "capabilities/capability-footprint"
    exec_ = (folder / "trade.exec.html").read_text()
    assert "Level 2 · trade.exec" in exec_
    assert "Routing and filling orders." in exec_
    assert "An overlap: 2 elements claim this capability directly." in exec_
    assert '<a href="../../elements/oms.html">OMS</a>' in exec_
    assert ">Capability footprint</a> › <a" in exec_

    risk = (folder / "risk.html").read_text()
    assert "A gap: no element claims" in risk


@pytest.mark.usefixtures("stubbed_render")
def test_side_list_holds_level_one_with_counts(project: Path, tmp_path: Path) -> None:
    out = tmp_path / "site"
    _publish(project, out)
    page = (out / "capabilities/capability-footprint/index.html").read_text()
    subnav = page.split('class="subnav"')[1].split("</nav>")[0]
    assert "Trading" in subnav and "2 elements" in subnav
    assert "Risk" in subnav and ">gap<" in subnav
    assert "Order execution" not in subnav


@pytest.mark.usefixtures("stubbed_render")
def test_element_page_lists_its_capabilities(project: Path, tmp_path: Path) -> None:
    out = tmp_path / "site"
    _publish(project, out)
    ems = (out / "elements/ems.html").read_text()
    section = ems.split("<h2>Capability footprint</h2>")[1].split("<h2>")[0]
    assert "Venue selection" in section and "Order execution" in section
    assert (
        "<h2>Capability footprint</h2>" not in (out / "elements/risk.html").read_text()
    )


@pytest.mark.usefixtures("stubbed_render")
def test_unknown_claim_is_a_warning(project: Path, tmp_path: Path) -> None:
    warnings: list[str] = []
    _publish(project, tmp_path / "site", warnings)
    assert len(warnings) == 1
    assert 'element "ems": capability "Nowhere" is not in' in warnings[0]


@pytest.mark.usefixtures("stubbed_render")
def test_ambiguous_claim_is_a_warning(tmp_path: Path) -> None:
    project = tmp_path / "project"
    _write(
        project / "capabilities.yaml",
        "capabilities:\n"
        "  - name: A\n    children:\n      - name: Rep\n        id: a.rep\n"
        "  - name: B\n    children:\n      - name: Rep\n        id: b.rep\n",
    )
    _write(project / "tpl/template.yaml", TEMPLATE)
    warnings: list[str] = []
    publish(
        parse_dsl(WORKSPACE.replace("TRADE.EXEC", "rep")),
        tmp_path / "site",
        template="tpl",
        source_dir=project,
        warn=warnings.append,
    )
    assert any('capability "rep" names more than one' in w for w in warnings)


@pytest.mark.usefixtures("stubbed_render")
def test_stylesheet_carries_map_rules_only_when_used(
    project: Path, tmp_path: Path
) -> None:
    out = tmp_path / "site"
    _publish(project, out)
    assert ".cap-map" in (out / "site.css").read_text()
    assert ".cap-map" not in builtin_stylesheet("tabs")
    assert ".cap-map" not in builtin_stylesheet("sidebar", ["views", "docs"])
    assert builtin_stylesheet("tabs", ["capability-map"] * 2).count(".cap-map {") == 1


@pytest.mark.usefixtures("stubbed_render")
def test_missing_map_is_an_error_unless_optional(tmp_path: Path) -> None:
    project = tmp_path / "project"
    _write(project / "tpl/template.yaml", TEMPLATE)
    with pytest.raises(TemplateError, match=r"sections\[1\]\.source: nothing at"):
        _publish(project, tmp_path / "site")
    _write(project / "tpl/template.yaml", TEMPLATE + "    optional: true\n")
    _publish(project, tmp_path / "site")
    assert not (tmp_path / "site/capabilities").exists()


@pytest.mark.usefixtures("stubbed_render")
def test_record_and_capability_both_reach_the_element_page(tmp_path: Path) -> None:
    project = tmp_path / "project"
    _write(project / "capabilities.yaml", MAP)
    _write(project / "reqs/r.md", "---\nid: R-1\ntitle: Fast\nelements: [oms]\n---\n")
    _write(
        project / "tpl/template.yaml",
        TEMPLATE + "  - title: Requirements\n    kind: records\n    source: reqs\n",
    )
    _publish(project, tmp_path / "site")
    oms = (tmp_path / "site/elements/oms.html").read_text()
    assert oms.index("<h2>Capability footprint</h2>") < oms.index(
        "<h2>Requirements</h2>"
    )
