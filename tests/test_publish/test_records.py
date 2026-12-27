"""The ``records`` section kind (PP-308).

Requirements and other records kept in the project folder, as Markdown
files with a YAML header or as a CSV, published as an index and a page
each, and linked both ways with the elements they name. Plan:
``docs/publish-templates-plan.md``.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from click.testing import CliRunner

from c4studio.cli.main import cli
from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.publish import TemplateError, publish
from c4studio.publish.records import load_records, split_header
from c4studio.publish.template import load_template

WORKSPACE = """
workspace "Shop" "Sells things" {
    model {
        u = person "User"
        s = softwareSystem "Shop" {
            api = container "API" "Logic" "Python"
        }
        u -> api "Uses"
    }
    views {
        container s "Containers" {
            include *
        }
    }
}
"""


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _record(folder: Path, name: str, header: str, body: str = "") -> Path:
    return _write(folder / name, f"---\n{header}\n---\n{body}")


def _template(folder: Path, sections: str, layout: str = "tabs") -> Path:
    _write(
        folder / "template.yaml",
        f"name: Records\nlayout: {layout}\nsections:\n{sections}",
    )
    return folder


RECORDS_TEMPLATE = """\
  - title: Elements
    kind: catalogue
  - title: Requirements
    kind: records
    source: requirements
"""


def _error(source: Path) -> str:
    with pytest.raises(TemplateError) as caught:
        load_records(source)
    return str(caught.value)


# --- Markdown records ---------------------------------------------------------


def test_markdown_record_reads_header_and_body(tmp_path: Path) -> None:
    _record(
        tmp_path,
        "req-012.md",
        "id: REQ-012\ntitle: Fast checks\nstatus: Accepted\n"
        "elements: [api, s]\nowner: Risk\nreviewed: 2026-12-01\n"
        "tags: [latency, risk]",
        "\nAnswer within *5 ms*.\n",
    )
    [record] = load_records(tmp_path)
    assert record.id == "REQ-012"
    assert record.title == "Fast checks"
    assert record.status == "Accepted"
    assert record.elements == ("api", "s")
    assert record.body == "Answer within *5 ms*."
    assert record.properties == (
        ("owner", "Risk"),
        ("reviewed", "2026-12-01"),
        ("tags", "latency, risk"),
    )


def test_markdown_defaults_id_to_file_name_and_title_to_id(tmp_path: Path) -> None:
    _record(tmp_path, "NFR-1.md", "status: Draft")
    [record] = load_records(tmp_path)
    assert (record.id, record.title, record.status) == ("NFR-1", "NFR-1", "Draft")


def test_markdown_elements_may_be_comma_separated_text(tmp_path: Path) -> None:
    _record(tmp_path, "a.md", "elements: api, s")
    assert load_records(tmp_path)[0].elements == ("api", "s")


def test_markdown_description_leads_the_body(tmp_path: Path) -> None:
    _record(tmp_path, "a.md", "description: Short.", "More.")
    assert load_records(tmp_path)[0].body == "Short.\n\nMore."


def test_markdown_sorted_by_id_numbers_by_value_and_read_recursively(
    tmp_path: Path,
) -> None:
    _record(tmp_path, "b.md", "id: REQ-10")
    _record(tmp_path, "nested/c.md", "id: REQ-2")
    _record(tmp_path, "a.md", "id: REQ-1")
    _record(tmp_path, ".drafts/x.md", "id: REQ-99")
    _write(tmp_path / "notes.txt", "not a record")
    assert [r.id for r in load_records(tmp_path)] == ["REQ-1", "REQ-2", "REQ-10"]


def test_markdown_empty_header_is_allowed(tmp_path: Path) -> None:
    _write(tmp_path / "x.md", "---\n---\nBody")
    [record] = load_records(tmp_path)
    assert (record.id, record.body) == ("x", "Body")


def test_markdown_without_header_is_an_error(tmp_path: Path) -> None:
    _write(tmp_path / "README.md", "# Requirements\n")
    message = _error(tmp_path)
    assert "README.md: no YAML header" in message


def test_markdown_unclosed_header_is_an_error(tmp_path: Path) -> None:
    _write(tmp_path / "a.md", "---\nid: A\nbody")
    assert "never closed" in _error(tmp_path)


def test_markdown_number_id_asks_for_quotes(tmp_path: Path) -> None:
    _record(tmp_path, "a.md", "id: 12")
    message = _error(tmp_path)
    assert "a.md: id: must be text, not 12 (a number); put it in quotes" in message


def test_markdown_header_must_be_a_mapping(tmp_path: Path) -> None:
    _record(tmp_path, "a.md", "- just\n- a list")
    assert "header: must be a mapping" in _error(tmp_path)


def test_markdown_invalid_yaml_names_the_file(tmp_path: Path) -> None:
    _record(tmp_path, "a.md", "id: [unclosed")
    assert "a.md" in _error(tmp_path) and "not valid YAML" in _error(tmp_path)


def test_duplicate_ids_are_an_error_naming_both(tmp_path: Path) -> None:
    _record(tmp_path, "a.md", "id: REQ-1")
    _record(tmp_path, "b.md", "id: req-1")
    message = _error(tmp_path)
    assert "a.md" in message and "b.md" in message and "each record" in message


def test_split_header_accepts_dots_closing_and_bom() -> None:
    header, body = split_header("﻿---\nid: A\n...\nText", "x")
    assert header == "id: A\n" and body == "Text"


# --- CSV records --------------------------------------------------------------


def test_csv_records_keep_row_order_and_extra_columns(tmp_path: Path) -> None:
    source = _write(
        tmp_path / "reqs.csv",
        "﻿ID,Title,Status,Elements,Description,Priority\n"
        "REQ-10,Ten,Open,api; s,First *one*,High\n"
        ",,,,,\n"
        "REQ-2,Two,,,,\n",
    )
    first, second = load_records(source)
    assert (first.id, first.title, first.status) == ("REQ-10", "Ten", "Open")
    assert first.elements == ("api", "s")
    assert first.body == "First *one*"
    assert first.properties == (("Priority", "High"),)
    assert first.origin.endswith("reqs.csv, row 2")
    assert (second.id, second.title, second.properties) == ("REQ-2", "Two", ())


def test_csv_needs_an_id_column(tmp_path: Path) -> None:
    source = _write(tmp_path / "r.csv", "title\nx\n")
    assert "no id column" in _error(source)


def test_csv_empty_id_names_the_row(tmp_path: Path) -> None:
    source = _write(tmp_path / "r.csv", "id,title\nA,a\n,b\n")
    assert "r.csv, row 3: the id is empty" in _error(source)


def test_csv_too_many_cells_names_the_row(tmp_path: Path) -> None:
    source = _write(tmp_path / "r.csv", "id\nA,extra\n")
    assert "row 2: 2 cells under 1 columns" in _error(source)


def test_csv_column_twice_is_an_error(tmp_path: Path) -> None:
    source = _write(tmp_path / "r.csv", "id,Title,title\n")
    assert 'column "title" appears twice' in _error(source)


def test_csv_empty_file_is_an_error(tmp_path: Path) -> None:
    source = _write(tmp_path / "r.csv", "")
    assert "empty" in _error(source)


def test_source_must_be_folder_or_csv(tmp_path: Path) -> None:
    source = _write(tmp_path / "r.xlsx", "x")
    assert "folder of Markdown files or a .csv file" in _error(source)


# --- the template entry -------------------------------------------------------


def test_records_section_needs_a_source(tmp_path: Path) -> None:
    _template(tmp_path, "  - title: R\n    kind: records\n")
    with pytest.raises(TemplateError, match=r"sections\[0\]\.source: a records"):
        load_template(tmp_path)


def test_only_sourced_kinds_take_source_or_optional(tmp_path: Path) -> None:
    _template(tmp_path, "  - title: V\n    kind: views\n    optional: true\n")
    with pytest.raises(
        TemplateError,
        match=r"sections\[0\]\.optional: only a records, capability-map, data-flow or "
        r"data-lineage section",
    ):
        load_template(tmp_path)


def test_optional_must_be_true_or_false(tmp_path: Path) -> None:
    _template(
        tmp_path,
        "  - title: R\n    kind: records\n    source: r\n    optional: maybe\n",
    )
    with pytest.raises(TemplateError, match=r"optional: must be true or false"):
        load_template(tmp_path)


# --- publishing ---------------------------------------------------------------


@pytest.fixture()
def project(tmp_path: Path) -> Path:
    folder = tmp_path / "project"
    _record(
        folder / "requirements",
        "r1.md",
        "id: REQ-1\ntitle: Fast <checks>\nstatus: Accepted\nelements: [api, ghost]\n"
        "owner: Risk",
        "Within **5 ms**.",
    )
    _record(folder / "requirements", "r2.md", "id: REQ-2\ntitle: Audit")
    _template(folder / "tpl", RECORDS_TEMPLATE)
    return folder


def _publish(
    project: Path, out: Path, template: str = "tpl", warnings: list[str] | None = None
) -> list[Path]:
    return publish(
        parse_dsl(WORKSPACE),
        out,
        template=template,
        source_dir=project,
        warn=None if warnings is None else warnings.append,
    )


@pytest.mark.usefixtures("stubbed_render")
def test_publish_writes_index_and_a_page_per_record(
    project: Path, tmp_path: Path
) -> None:
    out = tmp_path / "site"
    warnings: list[str] = []
    _publish(project, out, warnings=warnings)

    index = (out / "records/requirements/index.html").read_text()
    assert "<h1>Requirements</h1>" in index
    assert "2 records" in index
    assert '<a href="../../records/requirements/req-1.html">REQ-1</a>' in index
    assert "Fast &lt;checks&gt;" in index
    assert '<a href="../../elements/api.html">API</a>, ghost' in index

    page = (out / "records/requirements/req-1.html").read_text()
    assert "<title>REQ-1 Fast &lt;checks&gt;</title>" in page
    assert '<span class="status tone-good">Accepted</span>' in page
    assert '<th scope="row">owner</th><td>Risk</td>' in page
    assert "<strong>5 ms</strong>" in page
    # The tab lists the index first, then each record with its id and status.
    assert 'class="subnav"' in page
    assert "REQ-1 · Accepted" in page

    assert len(warnings) == 1
    assert 'r1.md: elements: no element with id "ghost"' in warnings[0]


@pytest.mark.usefixtures("stubbed_render")
def test_element_page_lists_records_under_the_section_title(
    project: Path, tmp_path: Path
) -> None:
    out = tmp_path / "site"
    _publish(project, out)
    api = (out / "elements/api.html").read_text()
    assert "<h2>Requirements</h2>" in api
    assert '<a href="../records/requirements/req-1.html">Fast &lt;checks&gt;</a>' in api
    assert "Audit" not in api.split("<main")[-1]


@pytest.mark.usefixtures("stubbed_render")
def test_tab_opens_on_the_records_index(project: Path, tmp_path: Path) -> None:
    out = tmp_path / "site"
    _publish(project, out)
    page = (out / "elements/index.html").read_text()
    assert '<a href="../records/requirements/index.html">Requirements</a>' in page


@pytest.mark.usefixtures("stubbed_render")
def test_without_catalogue_elements_are_named_not_linked(
    project: Path, tmp_path: Path
) -> None:
    _template(
        project / "plain",
        "  - title: Requirements\n    kind: records\n    source: requirements\n",
    )
    out = tmp_path / "site"
    _publish(project, out, template="plain")
    index = (out / "records/requirements/index.html").read_text()
    assert "<td>API, ghost</td>" in index
    assert not (out / "elements").exists()


@pytest.mark.usefixtures("stubbed_render")
def test_missing_source_stops_before_anything_is_written(tmp_path: Path) -> None:
    project = tmp_path / "project"
    _template(project / "tpl", RECORDS_TEMPLATE)
    out = tmp_path / "site"
    with pytest.raises(TemplateError) as caught:
        _publish(project, out)
    assert "sections[1].source: nothing at" in str(caught.value)
    assert "optional: true" in str(caught.value)
    assert not out.exists()


@pytest.mark.usefixtures("stubbed_render")
def test_bad_record_stops_before_clean_removes_the_old_site(tmp_path: Path) -> None:
    project = tmp_path / "project"
    _template(project / "tpl", RECORDS_TEMPLATE)
    _write(project / "requirements/bad.md", "no header")
    out = tmp_path / "site"
    _write(out / "keep.html", "old")
    with pytest.raises(TemplateError):
        publish(
            parse_dsl(WORKSPACE),
            out,
            template="tpl",
            source_dir=project,
            clean=True,
        )
    assert (out / "keep.html").exists()


@pytest.mark.usefixtures("stubbed_render")
def test_optional_missing_source_leaves_the_tab_out(tmp_path: Path) -> None:
    project = tmp_path / "project"
    _template(
        project / "tpl",
        RECORDS_TEMPLATE + "    optional: true\n",
    )
    out = tmp_path / "site"
    _publish(project, out)
    assert not (out / "records").exists()
    assert "Requirements" not in (out / "elements/index.html").read_text()


@pytest.mark.usefixtures("stubbed_render")
def test_csv_source_publishes_the_same_pages(tmp_path: Path) -> None:
    project = tmp_path / "project"
    _write(
        project / "reqs.csv",
        "id,title,status,elements,description\nREQ-1,Fast,Open,api,Quick.\n",
    )
    _template(
        project / "tpl",
        "  - title: Elements\n    kind: catalogue\n"
        "  - title: Requirements\n    kind: records\n    source: reqs.csv\n",
        layout="sidebar",
    )
    out = tmp_path / "site"
    _publish(project, out)
    page = (out / "records/requirements/req-1.html").read_text()
    assert "<p>Quick.</p>" in page
    assert '<a href="../../elements/api.html">API</a>' in page


@pytest.mark.usefixtures("stubbed_render")
def test_cli_prints_record_warnings(project: Path, tmp_path: Path) -> None:
    dsl = _write(project / "workspace.dsl", WORKSPACE)
    result = CliRunner().invoke(
        cli,
        ["publish", str(dsl), "-o", str(tmp_path / "site"), "--template", "tpl"],
    )
    assert result.exit_code == 0, result.output
    assert "warning: " in result.stderr
    assert 'no element with id "ghost"' in result.stderr


@pytest.mark.usefixtures("stubbed_render")
def test_cli_reports_a_bad_record_as_an_error(tmp_path: Path) -> None:
    project = tmp_path / "project"
    dsl = _write(project / "workspace.dsl", WORKSPACE)
    _template(project / "tpl", RECORDS_TEMPLATE)
    _write(project / "requirements/a.md", "---\nid: 7\n---\n")
    result = CliRunner().invoke(
        cli,
        ["publish", str(dsl), "-o", str(tmp_path / "site"), "--template", "tpl"],
    )
    assert result.exit_code == 1
    assert "id: must be text" in result.output
