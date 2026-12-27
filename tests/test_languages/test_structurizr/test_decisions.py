"""``!decisions`` and the decision importers (PP-330).

``!decisions`` is Structurizr's newer name for ``!adrs``; both take the
importer ``structurizr-import`` offers (``adrtools``, ``madr``,
``log4brains``) and an ``exclude`` block. The readers follow upstream's
``MadrDecisionImporter`` and ``Log4brainsDecisionImporter``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from c4studio.languages.structurizr.dsl import parse_dsl_file
from c4studio.models import Decision
from c4studio.models.elements import SoftwareSystem


def _write(folder: Path, files: dict[str, str]) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (folder / name).write_text(text, encoding="utf-8")


def _decisions(tmp_path: Path, directive: str) -> tuple[list[Decision], list[str]]:
    workspace = tmp_path / "workspace.dsl"
    workspace.write_text(
        "workspace {\n"
        f"    {directive}\n"
        "    model {\n"
        '        s = softwareSystem "S"\n'
        "    }\n"
        "}\n",
        encoding="utf-8",
    )
    ws = parse_dsl_file(workspace)
    return ws.documentation.decisions, [d.code for d in ws.diagnostics]


ADR_TOOLS = {
    "0001-record-decisions.md": "# 1. Record decisions\n\nDate: 2026-01-02\n\n"
    "## Status\n\nAccepted\n",
    "0002-use-postgres.md": "# 2. Use Postgres\n\nDate: 2026-02-03\n\n"
    "## Status\n\nSuperseded by [3. Use events](0003-use-events.md)\n",
    "0003-use-events.md": "# 3. Use events\n\n## Status\n\nAccepted\n",
}


@pytest.mark.parametrize("directive", ["!adrs adrs", "!decisions adrs"])
def test_decisions_is_adrs_under_its_newer_name(tmp_path: Path, directive: str) -> None:
    _write(tmp_path / "adrs", ADR_TOOLS)
    decisions, codes = _decisions(tmp_path, directive)
    assert [(d.id, d.title, d.status) for d in decisions] == [
        ("1", "Record decisions", "Accepted"),
        ("2", "Use Postgres", "Superseded by [3. Use events](0003-use-events.md)"),
        ("3", "Use events", "Accepted"),
    ]
    assert "(#3)" in decisions[1].content
    assert codes == []


def test_adrtools_named_explicitly_and_by_class(tmp_path: Path) -> None:
    _write(tmp_path / "adrs", ADR_TOOLS)
    by_name, _ = _decisions(tmp_path, "!decisions adrs adrtools")
    by_class, _ = _decisions(
        tmp_path,
        "!decisions adrs com.structurizr.importer.documentation.AdrToolsDecisionImporter",
    )
    assert [d.title for d in by_name] == [d.title for d in by_class]
    assert len(by_name) == 3


def test_madr(tmp_path: Path) -> None:
    _write(
        tmp_path / "decisions",
        {
            "0001-use-markdown.md": "---\nstatus: proposed\ndate: 2026-03-04\n---\n"
            "# Use Markdown\n\nSee [the next one](0002-use-madr.md).\n",
            "0002-use-madr.md": "# Use MADR\n\nNo front matter.\n",
            "README.md": "# Not a decision\n",
        },
    )
    decisions, codes = _decisions(tmp_path, "!decisions decisions madr")
    assert codes == []
    first, second = decisions
    assert (first.id, first.title, first.status, first.date) == (
        "1",
        "Use Markdown",
        "proposed",
        "2026-03-04",
    )
    # Front matter is stripped; another record's file becomes a link and `#2`.
    assert first.content.startswith("# Use Markdown")
    assert "[the next one](#2)" in first.content
    assert [(link.id, link.description) for link in first.links] == [("2", "Links to")]
    # No front matter: accepted, and no date rather than the file's mtime.
    assert (second.id, second.status, second.date) == ("2", "accepted", "")


def test_log4brains(tmp_path: Path) -> None:
    _write(
        tmp_path / "decisions",
        {
            "20260105-use-log4brains.md": "# Use log4brains\n\n"
            "- Status: superseded by [20260210-use-madr](20260210-use-madr.md)\n"
            "- Date: 2026-01-06\n\nBody.\n\n## Links\n\n"
            "- Relates to [use-madr](20260210-use-madr.md)\n",
            "20260210-use-madr.md": "# Use MADR\n\n- Status: accepted\n",
            "template.md": "# Template\n",
        },
    )
    decisions, codes = _decisions(tmp_path, "!decisions decisions log4brains")
    assert codes == []
    first, second = decisions
    assert (first.id, first.title, first.status, first.date) == (
        "1",
        "Use log4brains",
        "superseded",
        "2026-01-06",
    )
    assert [(link.id, link.description) for link in first.links] == [
        ("2", "superseded by"),
        ("2", "Relates to"),
    ]
    # No `- Date:` line: the date in the file name.
    assert (second.id, second.status, second.date) == ("2", "accepted", "2026-02-10")


def test_exclude_by_name_and_by_pattern(tmp_path: Path) -> None:
    _write(tmp_path / "adrs", ADR_TOOLS)
    decisions, codes = _decisions(
        tmp_path,
        "!decisions adrs {\n        exclude 0001-record-decisions.md\n"
        "        exclude 0003-.*\n    }",
    )
    assert [d.title for d in decisions] == ["Use Postgres"]
    assert codes == []


def test_exclude_on_docs(tmp_path: Path) -> None:
    _write(tmp_path / "docs", {"01-intro.md": "# Intro\n", "02-draft.md": "# Draft\n"})
    workspace = tmp_path / "workspace.dsl"
    workspace.write_text(
        "workspace {\n    !docs docs {\n        exclude .*draft.*\n    }\n"
        '    model {\n        s = softwareSystem "S"\n    }\n}\n',
        encoding="utf-8",
    )
    ws = parse_dsl_file(workspace)
    assert [s.title for s in ws.documentation.sections] == ["Intro"]
    assert ws.find_element("s") is not None


def test_a_java_importer_is_not_run(tmp_path: Path) -> None:
    _write(tmp_path / "adrs", ADR_TOOLS)
    decisions, codes = _decisions(tmp_path, "!decisions adrs com.example.MyImporter")
    assert decisions == []
    assert codes == ["unsupported-importer"]


def test_decisions_on_a_software_system(tmp_path: Path) -> None:
    _write(tmp_path / "adrs", ADR_TOOLS)
    workspace = tmp_path / "workspace.dsl"
    workspace.write_text(
        'workspace {\n    model {\n        s = softwareSystem "S" {\n'
        "            !decisions adrs\n        }\n    }\n}\n",
        encoding="utf-8",
    )
    ws = parse_dsl_file(workspace)
    system = ws.find_element("s")
    assert isinstance(system, SoftwareSystem)
    assert len(system.documentation.decisions) == 3
    assert ws.documentation.decisions == []
