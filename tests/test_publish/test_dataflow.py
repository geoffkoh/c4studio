"""The ``data-flow`` and ``data-lineage`` section kinds (PP-310).

Relationships name the data they carry (``data``), elements the data they
are the system of record for (``data.owns``), and an optional glossary
describes the concepts. Diagrams are views built in memory over a derived
workspace, drawn without a layout file. Plan:
``docs/publish-templates-plan.md``.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pytest

import c4studio.publish.sections.data_flow as data_flow_module
from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.lint_model import ModelIndex
from c4studio.models import View, Workspace
from c4studio.publish import TemplateError, publish
from c4studio.publish.dataflow import (
    VIEW_KEY_PREFIX,
    at_level,
    lift_to_outermost,
    load_glossary,
    read_data,
)
from c4studio.publish.template import load_template

WORKSPACE = """
workspace "Fund" {
    model {
        trader = person "Trader"
        oms = softwareSystem "OMS" {
            properties {
                "data.owns" "Order"
            }
            omsApi = container "API" "Order entry" "Python"
            book = container "Order Book" "Working orders" "PostgreSQL"
        }
        ems = softwareSystem "EMS" {
            router = container "Router" "Routing" "Java"
            emsApi = container "API" "Execution API" "Java"
        }
        risk = softwareSystem "Risk Engine" {
            properties {
                "data.owns" "Position, Exposure"
            }
        }
        lake = softwareSystem "Data Lake" {
            properties {
                "data.owns" "Exposure"
            }
        }
        trader -> omsApi "Enters orders" "HTTPS" {
            properties {
                "data" "Order"
            }
        }
        omsApi -> book "Stores" "SQL" {
            properties {
                "data" "Order"
            }
        }
        book -> router "Releases" "FIX" {
            properties {
                "data" "Order"
            }
        }
        router -> emsApi "Hands over" {
            properties {
                "data" "order,  Fill"
            }
        }
        emsApi -> risk "Reports fills" "Kafka" {
            properties {
                "data" "Fill"
            }
        }
        emsApi -> lake "Archives" "S3" {
            properties {
                "data" "Order, Fill"
            }
        }
        risk -> lake "Publishes" "S3" {
            properties {
                "data" "Position"
            }
        }
        trader -> oms "Watches"
    }
    views {
        systemLandscape "Landscape" {
            include *
        }
        dynamic * "OrderPath" "Order to fill" {
            trader -> omsApi "Enters an order"
            omsApi -> book "Stores it"
            properties {
                "c4studio.publish.dataFlow" "true"
            }
        }
        dynamic * "Other" "Not a data flow" {
            trader -> omsApi "Enters an order"
        }
    }
}
"""

GLOSSARY = """\
concepts:
  - name: Order
    description: A client's instruction to buy or sell.
    classification: Confidential
  - name: Client
    classification: PII
"""

TEMPLATE = """\
name: Data
layout: tabs
sections:
  - title: Data flow
    kind: data-flow
  - title: System data flow
    kind: data-flow
    level: system
  - title: Data lineage
    kind: data-lineage
    glossary: data-concepts.yaml
  - title: Elements
    kind: catalogue
"""


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _index() -> ModelIndex:
    return ModelIndex(parse_dsl(WORKSPACE))


# --- the template entry -------------------------------------------------------


@pytest.mark.parametrize(
    ("entry", "message"),
    [
        ("kind: data-flow\n    level: component", 'unknown level "component"'),
        ("kind: data-flow\n    glossary: g.yaml", "only a data-lineage section has"),
        ("kind: data-lineage\n    level: system", "only a data-flow section has level"),
        ("kind: overview\n    optional: true", "section has optional"),
    ],
)
def test_entry_keys_belong_to_their_kind(
    tmp_path: Path, entry: str, message: str
) -> None:
    _write(
        tmp_path / "template.yaml",
        f"name: T\nsections:\n  - title: D\n    {entry}\n",
    )
    with pytest.raises(TemplateError) as caught:
        load_template(tmp_path)
    assert message in str(caught.value)


def test_level_defaults_to_container(tmp_path: Path) -> None:
    _write(
        tmp_path / "template.yaml",
        "name: T\nsections:\n  - {title: D, kind: data-flow}\n",
    )
    assert load_template(tmp_path).sections[0].level == "container"


# --- reading the model --------------------------------------------------------


def test_concepts_match_ignoring_case_and_spaces() -> None:
    data = read_data(_index())
    assert list(data.concepts) == ["exposure", "fill", "order", "position"]
    assert data.concepts["order"].name == "Order"
    hand_over = next(f for f in data.flows if f.source_id == "router")
    assert hand_over.concepts == ("order", "fill")
    assert len(data.carrying("order")) == 5


def test_glossary_spelling_and_order_come_first(tmp_path: Path) -> None:
    glossary = load_glossary(
        _write(tmp_path / "g.yaml", GLOSSARY.replace("name: Order", "name: ORDER"))
    )
    data = read_data(_index(), glossary)
    assert list(data.concepts)[:2] == ["order", "client"]
    assert data.concepts["order"].name == "ORDER"
    assert data.concepts["order"].classification == "Confidential"
    assert data.concepts["order"].owners == ["oms"]
    assert data.concepts["exposure"].owners == ["risk", "lake"]


def test_relationships_without_data_are_left_out() -> None:
    data = read_data(_index())
    assert all(f.description != "Watches" for f in data.flows)


def test_at_level_lifts_to_the_nearest_drawn_kind() -> None:
    index = _index()
    assert at_level(index, "omsApi", "system") == "oms"
    assert at_level(index, "omsApi", "container") == "omsApi"
    assert at_level(index, "trader", "system") == "trader"
    assert at_level(index, "risk", "container") == "risk"


def test_lift_to_outermost_keeps_one_box_per_element() -> None:
    lifted = lift_to_outermost(_index(), ["oms", "book", "router"])
    assert lifted == {"oms": "oms", "book": "oms", "router": "router"}


def test_glossary_errors_name_their_place(tmp_path: Path) -> None:
    twice = "concepts:\n  - name: Order\n  - name: order\n"
    with pytest.raises(TemplateError, match=r'concepts\[1\]\.name: "order" is also'):
        load_glossary(_write(tmp_path / "a.yaml", twice))
    with pytest.raises(TemplateError, match=r"concepts\[0\]\.name: must be text"):
        load_glossary(_write(tmp_path / "b.yaml", "concepts:\n  - name: yes\n"))
    with pytest.raises(TemplateError, match="a glossary is a YAML file"):
        load_glossary(tmp_path)


# --- publishing ---------------------------------------------------------------


@pytest.fixture()
def drawn(
    monkeypatch: pytest.MonkeyPatch, stubbed_render: None
) -> list[dict[str, Any]]:
    """Every diagram the data sections asked for: the workspace it was
    drawn from, the view, and the layout file it was told to read."""
    asked: list[dict[str, Any]] = []

    def record(workspace: Workspace, view: View, **kwargs: Any) -> str:
        asked.append({"workspace": workspace, "view": view, **kwargs})
        return f"<svg data-view='{view.key}'></svg>"

    monkeypatch.setattr(data_flow_module, "render_view", record)
    return asked


@pytest.fixture()
def project(tmp_path: Path) -> Path:
    folder = tmp_path / "project"
    _write(folder / "workspace.dsl", WORKSPACE)
    _write(folder / "data-concepts.yaml", GLOSSARY)
    _write(folder / "tpl/template.yaml", TEMPLATE)
    return folder


def _publish(project: Path, out: Path, workspace: Workspace | None = None) -> list[str]:
    warnings: list[str] = []
    publish(
        workspace or parse_dsl(WORKSPACE),
        out,
        template="tpl",
        source_dir=project,
        layout_source=project / "workspace.dsl",
        warn=warnings.append,
    )
    return warnings


def _relationships(asked: dict[str, Any]) -> list[tuple[str, str, str, str]]:
    return [
        (r.source_id, r.destination_id, r.description, r.technology)
        for r in asked["workspace"].relationships
    ]


def test_container_flow_draws_data_labels_in_memory(
    drawn: list[dict[str, Any]], project: Path, tmp_path: Path
) -> None:
    _publish(project, tmp_path / "site")
    asked = next(a for a in drawn if a["view"].key.endswith("data-flow:data-flow"))
    assert asked["view"].key.startswith(VIEW_KEY_PREFIX)
    assert asked["layout_source"] is None
    assert _relationships(asked) == [
        ("trader", "omsApi", "Order", "HTTPS"),
        ("omsApi", "book", "Order", "SQL"),
        ("book", "router", "Order", "FIX"),
        ("router", "emsApi", "Order, Fill", ""),
        ("emsApi", "risk", "Fill", "Kafka"),
        ("emsApi", "lake", "Order, Fill", "S3"),
        ("risk", "lake", "Position", "S3"),
    ]
    # Two boxes named "API" are told apart by what holds them.
    names = {e: asked["workspace"].find_element(e).name for e in ("omsApi", "emsApi")}
    assert names == {"omsApi": "OMS: API", "emsApi": "EMS: API"}
    assert asked["workspace"].enterprise is None
    assert asked["links"]["router"] == "../../elements/router.html"


def test_system_flow_lifts_and_merges(
    drawn: list[dict[str, Any]], project: Path, tmp_path: Path
) -> None:
    _publish(project, tmp_path / "site")
    asked = next(a for a in drawn if a["view"].key.endswith("system-data-flow"))
    assert _relationships(asked) == [
        ("trader", "oms", "Order", "HTTPS"),
        ("oms", "ems", "Order", "FIX"),
        ("ems", "risk", "Fill", "Kafka"),
        ("ems", "lake", "Order, Fill", "S3"),
        ("risk", "lake", "Position", "S3"),
    ]


def test_the_real_workspace_is_left_alone(
    drawn: list[dict[str, Any]], project: Path, tmp_path: Path
) -> None:
    workspace = parse_dsl(WORKSPACE)
    before = [(r.source_id, r.description) for r in workspace.relationships]
    _publish(project, tmp_path / "site", workspace)
    assert [(r.source_id, r.description) for r in workspace.relationships] == before
    emsapi = workspace.find_element("emsApi")
    assert emsapi is not None and emsapi.name == "API"
    assert all(not v.key.startswith(VIEW_KEY_PREFIX) for v in workspace.views)


def test_marked_dynamic_views_get_a_page_with_their_layout(
    drawn: list[dict[str, Any]], project: Path, tmp_path: Path
) -> None:
    out = tmp_path / "site"
    _publish(project, out)
    page = (out / "data-flow/data-flow/orderpath.html").read_text()
    assert "<h1>Order to fill</h1>" in page
    asked = next(a for a in drawn if a["view"].key == "OrderPath")
    assert asked["layout_source"] == project / "workspace.dsl"
    assert not (out / "data-flow/data-flow/other.html").exists()


def test_flow_page_lists_every_flow(
    drawn: list[dict[str, Any]], project: Path, tmp_path: Path
) -> None:
    out = tmp_path / "site"
    _publish(project, out)
    page = (out / "data-flow/system-data-flow/index.html").read_text()
    assert "at system level" in page
    assert (
        '<td><a href="../../elements/ems.html">EMS</a></td>'
        '<td><a href="../../elements/lake.html">Data Lake</a></td>'
        "<td>Order, Fill</td><td>S3</td>"
    ) in page
    assert 'class="diagram natural"' in page


def test_no_data_is_a_warning_and_an_explaining_page(
    drawn: list[dict[str, Any]], project: Path, tmp_path: Path
) -> None:
    bare = parse_dsl(WORKSPACE.replace('"data"', '"notes"'))
    out = tmp_path / "site"
    warnings = _publish(project, out, bare)
    assert any('no relationship has a "data" property' in w for w in warnings)
    assert (
        "No relationship carries data yet"
        in (out / "data-flow/data-flow/index.html").read_text()
    )


def test_lineage_glossary_flags_what_is_off(
    drawn: list[dict[str, Any]], project: Path, tmp_path: Path
) -> None:
    out = tmp_path / "site"
    _publish(project, out)
    index = (out / "data-lineage/data-lineage/index.html").read_text()
    assert "5 data concepts" in index

    def row(name: str) -> str:
        return index.split(f">{name}</a></td>")[1].split("</tr>")[0]

    assert "Confidential" in row("Order") and "read from a copy" in row("Order")
    assert "no system of record" in row("Fill")
    assert "carried by nothing" in row("Client") and "PII" in row("Client")
    assert "2 systems of record" in row("Exposure")


def test_lineage_traces_each_step_from_the_system_of_record(
    drawn: list[dict[str, Any]], project: Path, tmp_path: Path
) -> None:
    out = tmp_path / "site"
    _publish(project, out)
    page = (out / "data-lineage/data-lineage/order.html").read_text()
    steps = page.split("<h2>Steps</h2>")[1].split("</table>")[0]
    stands = [cell.split("</td>")[0] for cell in steps.split("<td>")[5::5]]
    assert stands == [
        "into it",
        "inside it",
        "read from it",
        '<span class="flag">from a copy, 2 steps away</span>',
        '<span class="flag">from a copy, 3 steps away</span>',
    ]
    assert "Read from a copy, not from the system of record, by" in page
    asked = next(a for a in drawn if a["view"].key.endswith("order.html"))
    # The owner holds the containers that carry it, so they are drawn as it.
    assert ("trader", "oms", "Enters orders", "") in _relationships(asked)
    assert ("oms", "router", "Releases", "") in _relationships(asked)


def test_lineage_without_owner_says_so(
    drawn: list[dict[str, Any]], project: Path, tmp_path: Path
) -> None:
    out = tmp_path / "site"
    _publish(project, out)
    fill = (out / "data-lineage/data-lineage/fill.html").read_text()
    assert "No system of record: give the element that keeps it" in fill
    client = (out / "data-lineage/data-lineage/client.html").read_text()
    assert "No relationship carries it yet" in client


def test_element_pages_list_their_concepts(
    drawn: list[dict[str, Any]], project: Path, tmp_path: Path
) -> None:
    out = tmp_path / "site"
    _publish(project, out)
    lake = (out / "elements/lake.html").read_text()
    section = lake.split("<h2>Data lineage</h2>")[1].split("<h2>")[0]
    for concept in ("Exposure", "Order", "Fill", "Position"):
        assert f">{concept}</a>" in section


def test_missing_glossary_is_an_error_unless_optional(
    drawn: list[dict[str, Any]], project: Path, tmp_path: Path
) -> None:
    (project / "data-concepts.yaml").unlink()
    with pytest.raises(TemplateError, match=r"sections\[2\]\.glossary: nothing at"):
        _publish(project, tmp_path / "site")
    _write(
        project / "tpl/template.yaml",
        TEMPLATE.replace(
            "glossary: data-concepts.yaml",
            "glossary: data-concepts.yaml\n    optional: true",
        ),
    )
    _publish(project, tmp_path / "site")
    assert (tmp_path / "site/data-lineage/data-lineage/order.html").exists()


def test_stylesheet_carries_data_rules(
    drawn: list[dict[str, Any]], project: Path, tmp_path: Path
) -> None:
    out = tmp_path / "site"
    _publish(project, out)
    css = (out / "site.css").read_text()
    assert ".diagram.natural svg" in css and ".flag" in css
