"""Documentation and decision records for CALM architectures.

Folders named by ``c4studio.calm.docs`` and ``c4studio.calm.adrs``, and
CALM's own ``adrs`` list, read as DSL's ``!docs`` and ``!adrs`` are.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from c4studio.languages.calm import calm_watched_files, load_calm
from c4studio.languages.structurizr.dsl import parse_dsl_file
from c4studio.markdown import render
from c4studio.models import Workspace
from c4studio.publish import publish

KAFKA = """# 1. Use Kafka

Date: 2026-01-02

## Status

Superseded by [2. Use NATS](0002-use-nats.md)
"""
NATS = "# 2. Use NATS\n\nDate: 2026-02-03\n\n## Status\n\nAccepted\n"


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _architecture(
    folder: Path, metadata: Any = None, adrs: list[str] | None = None
) -> Path:
    document: dict[str, Any] = {
        "nodes": [
            {
                "unique-id": "shop",
                "node-type": "system",
                "name": "Shop",
                "description": "Sells",
            }
        ],
        "relationships": [],
    }
    if metadata is not None:
        document["metadata"] = metadata
    if adrs is not None:
        document["adrs"] = adrs
    return _write(folder / "shop.json", json.dumps(document, indent=2))


def _warnings(workspace: Workspace, code: str) -> list[str]:
    return [d.message for d in workspace.diagnostics if d.code == code]


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    """A project with two decision records and two documents."""
    _write(tmp_path / "adrs" / "0001-use-kafka.md", KAFKA)
    _write(tmp_path / "adrs" / "0002-use-nats.md", NATS)
    _write(tmp_path / "docs" / "01-context.md", "# Context\n\nWhy.\n")
    _write(tmp_path / "docs" / "02-quality.md", "# Quality\n\nHow well.\n")
    return tmp_path


def test_folders_read_exactly_as_the_dsl_directives_do(folder: Path) -> None:
    calm = load_calm(
        _architecture(
            folder, {"c4studio.calm.docs": "docs", "c4studio.calm.adrs": "adrs"}
        )
    )
    dsl = parse_dsl_file(
        _write(
            folder / "w.dsl",
            "workspace {\n  !docs docs\n  !adrs adrs\n  model {\n  }\n}\n",
        )
    )
    assert calm.documentation == dsl.documentation
    assert [s.title for s in calm.documentation.sections] == ["Context", "Quality"]
    assert calm.diagnostics == []


def test_nothing_is_read_unless_it_is_named(folder: Path) -> None:
    documentation = load_calm(_architecture(folder)).documentation
    assert documentation.sections == []
    assert documentation.decisions == []


def test_several_folders_are_one_sequence(folder: Path) -> None:
    _write(folder / "more" / "01-security.md", "# Security\n")
    sections = load_calm(
        _architecture(folder, {"c4studio.calm.docs": ["docs", "more"]})
    ).documentation.sections
    assert [(s.order, s.title) for s in sections] == [
        (1, "Context"),
        (2, "Quality"),
        (3, "Security"),
    ]


def test_metadata_may_be_a_list(folder: Path) -> None:
    path = _architecture(folder, [{"owner": "x"}, {"c4studio.calm.docs": "docs"}])
    assert len(load_calm(path).documentation.sections) == 2


def test_the_adrs_list_reads_local_files(folder: Path) -> None:
    decisions = load_calm(
        _architecture(folder, adrs=["adrs/0001-use-kafka.md", "adrs/0002-use-nats.md"])
    ).documentation.decisions
    assert [(d.id, d.title, d.date) for d in decisions] == [
        ("1", "Use Kafka", "2026-01-02"),
        ("2", "Use NATS", "2026-02-03"),
    ]
    assert "(#2)" in decisions[0].content


def test_a_file_in_both_the_folder_and_the_list_is_one_decision(folder: Path) -> None:
    decisions = load_calm(
        _architecture(
            folder,
            {"c4studio.calm.adrs": "adrs"},
            [
                "adrs/0001-use-kafka.md",
                "https://example.com/adrs/0002-use-nats.md",
            ],
        )
    ).documentation.decisions
    assert [d.id for d in decisions] == ["1", "2"]


@pytest.mark.parametrize(
    ("reference", "decision_id", "title"),
    [
        ("https://e.com/adrs/0009-run-out-of-process.md", "9", "Run out of process"),
        ("https://e.com/wiki/Use+Kafka", "1", "Use Kafka"),
        ("https://e.com/adr/12", "12", "e.com/adr/12"),
        ("https://e.com/view.action?pageId=7", "1", "e.com/view.action?pageId=7"),
        ("ADR-7 in the wiki", "1", "ADR-7 in the wiki"),
    ],
)
def test_a_record_kept_elsewhere_is_named_and_linked(
    tmp_path: Path, reference: str, decision_id: str, title: str
) -> None:
    workspace = load_calm(_architecture(tmp_path, adrs=[reference]))
    (decision,) = workspace.documentation.decisions
    assert (decision.id, decision.title) == (decision_id, title)
    assert workspace.diagnostics == []


@pytest.mark.parametrize(
    "path", ["a_b/_draft_/x", "*bold*/(x)", 'x"><script>alert(1)</script>', "a b[c]"]
)
def test_an_address_cannot_break_out_of_its_link(tmp_path: Path, path: str) -> None:
    workspace = load_calm(_architecture(tmp_path, adrs=[f"https://e.com/{path}"]))
    content = workspace.documentation.decisions[0].content
    # The Studio's renderer passes HTML through, so none may be in the text.
    assert "<" not in content
    page = render(content)
    assert page.count("<a href=") == 1
    assert "<em>" not in page
    assert page.endswith('">Open the decision record</a></p>')


def test_other_schemes_are_never_links(tmp_path: Path) -> None:
    workspace = load_calm(_architecture(tmp_path, adrs=["javascript:alert(1)"]))
    assert "<a " not in render(workspace.documentation.decisions[0].content)


def test_repeated_numbers_get_ids_of_their_own(folder: Path) -> None:
    decisions = load_calm(
        _architecture(
            folder,
            {"c4studio.calm.adrs": "adrs"},
            ["https://a.example/0001-a.md", "https://b.example/0001-b.md"],
        )
    ).documentation.decisions
    assert [d.id for d in decisions] == ["1", "2", "1-2", "1-3"]


def test_madr_records(tmp_path: Path) -> None:
    _write(
        tmp_path / "adrs" / "0003-use-x.md",
        "---\nstatus: proposed\ndate: 2026-03-04\n---\n# Use X\n",
    )
    metadata = {"c4studio.calm.adrs": "adrs", "c4studio.calm.adrsFormat": "madr"}
    (decision,) = load_calm(_architecture(tmp_path, metadata)).documentation.decisions
    assert (decision.id, decision.status, decision.date) == (
        "3",
        "proposed",
        "2026-03-04",
    )


@pytest.mark.parametrize(
    ("metadata", "adrs", "code", "said"),
    [
        ({"c4studio.calm.docs": "gone"}, None, "calm:docs", "folder not found"),
        ({"c4studio.calm.docs": "empty"}, None, "calm:docs", "no Markdown files"),
        ({"c4studio.calm.docs": 3}, None, "calm:docs", "must be the path"),
        ({"c4studio.calm.adrs": "https://e.com/a"}, None, "calm:adrs", "not fetched"),
        ({"c4studio.calm.adrsFormat": "word"}, None, "calm:adrs", "must be one of"),
        (None, ["gone.md"], "calm:adrs", "adrs[0]: decision record not found"),
        (
            {"c4studio.calm.adrsFormat": "madr"},
            ["note.md"],
            "calm:adrs",
            "adrs[0]: 'note.md' is not named as madr",
        ),
    ],
)
def test_a_problem_is_a_warning_at_its_line(
    tmp_path: Path, metadata: Any, adrs: list[str] | None, code: str, said: str
) -> None:
    (tmp_path / "empty").mkdir()
    _write(tmp_path / "note.md", "# Note\n")
    path = _architecture(tmp_path, metadata, adrs)
    workspace = load_calm(path)
    (message,) = _warnings(workspace, code)
    assert said in message
    (found,) = [d for d in workspace.diagnostics if d.code == code]
    assert found.line is not None
    line = path.read_text(encoding="utf-8").splitlines()[found.line - 1]
    assert "c4studio.calm" in line or ".md" in line


def test_only_markdown_is_ever_read(tmp_path: Path) -> None:
    _write(tmp_path / "secret.txt", "password")
    workspace = load_calm(_architecture(tmp_path, adrs=["secret.txt"]))
    assert "password" not in workspace.documentation.decisions[0].content


def test_the_files_are_watched(folder: Path) -> None:
    path = _architecture(
        folder,
        {"c4studio.calm.docs": "docs", "c4studio.calm.adrs": "adrs"},
        ["gone.md"],
    )
    # A missing file too: creating it is what fixes the warning.
    assert [p.name for p in calm_watched_files(path)] == [
        "shop.json",
        "01-context.md",
        "02-quality.md",
        "gone.md",
        "0001-use-kafka.md",
        "0002-use-nats.md",
    ]


def test_publish_gives_each_a_page(
    folder: Path, tmp_path: Path, stubbed_render: None
) -> None:
    path = _architecture(
        folder,
        {"c4studio.calm.docs": "docs", "c4studio.calm.adrs": "adrs"},
        ["https://example.com/adrs/0009-one-login.md"],
    )
    out = tmp_path / "site"
    publish(load_calm(path), out)
    assert "Why." in (out / "docs" / "01-context.html").read_text(encoding="utf-8")
    kafka = (out / "decisions" / "1.html").read_text(encoding="utf-8")
    assert 'href="../decisions/2.html"' in kafka
    linked = (out / "decisions" / "9.html").read_text(encoding="utf-8")
    assert 'href="https://example.com/adrs/0009-one-login.md"' in linked
