"""``c4 check`` on FINOS CALM and other JSON (PP-287)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from click.testing import CliRunner

from c4studio.cli.main import cli

SAMPLE = (
    Path(__file__).parents[2]
    / "samples"
    / "calm"
    / "finos"
    / "calm-architecture"
    / "calm-3.json"
)
FIXTURES = Path(__file__).parent.parent / "fixtures"

BROKEN = json.dumps(
    {
        "nodes": [
            {"unique-id": "a", "node-type": "service", "name": "A", "description": "A"}
        ],
        "relationships": [
            {
                "unique-id": "r",
                "relationship-type": {
                    "connects": {
                        "source": {"node": "a"},
                        "destination": {"node": "b"},
                    }
                },
            }
        ],
    },
    indent=2,
)


def test_a_clean_calm_sample(tmp_path: Path) -> None:
    result = CliRunner().invoke(cli, ["check", str(SAMPLE)])
    assert result.exit_code == 0, result.output
    assert "no problems found" in result.output


def test_calm_problems_have_lines_and_fail(tmp_path: Path) -> None:
    source = tmp_path / "arch.json"
    source.write_text(BROKEN)
    result = CliRunner().invoke(cli, ["check", str(source), "--json"])
    assert result.exit_code == 1
    [finding] = json.loads(result.stdout)
    assert finding["code"] == "calm:unknown-node"
    [line] = [
        n for n, text in enumerate(BROKEN.splitlines(), 1) if '"node": "b"' in text
    ]
    assert finding["line"] == line
    assert finding["message"].startswith(
        "relationships[0].relationship-type.connects.destination.node"
    )


def test_calm_from_stdin_with_a_json_path(tmp_path: Path) -> None:
    result = CliRunner().invoke(
        cli,
        ["check", "-", "--path", str(tmp_path / "arch.json"), "--json"],
        input=BROKEN,
    )
    assert result.exit_code == 1
    [finding] = json.loads(result.stdout)
    assert finding["path"] == str(tmp_path / "arch.json")


def test_invalid_json_from_stdin(tmp_path: Path) -> None:
    result = CliRunner().invoke(
        cli,
        ["check", "-", "--path", str(tmp_path / "x.json"), "--json"],
        input="{\n  oops\n}",
    )
    assert result.exit_code == 1
    [finding] = json.loads(result.stdout)
    assert (finding["code"], finding["line"]) == ("invalid-json", 2)


def test_structurizr_json_still_checks(tmp_path: Path) -> None:
    source = Path(shutil.copy(FIXTURES / "example.json", tmp_path / "example.json"))
    result = CliRunner().invoke(cli, ["check", str(source)])
    assert result.exit_code == 0, result.output


def test_other_json_is_refused_with_what_it_is(tmp_path: Path) -> None:
    source = tmp_path / "c4studio.lint.json"
    source.write_text('{"ignore": []}')
    result = CliRunner().invoke(cli, ["check", str(source)])
    assert result.exit_code == 2
    assert "lint configuration" in result.output


def test_a_mapping_that_cannot_be_used_is_reported(tmp_path: Path) -> None:
    """``c4 check`` projects a CALM file, so a broken mapping fails it (PP-292)."""
    arch = tmp_path / "arch.json"
    arch.write_text(
        json.dumps(
            {
                "metadata": {"c4studio.calm.mappingFile": "gone.json"},
                "nodes": [
                    {
                        "unique-id": "a",
                        "node-type": "actor",
                        "name": "A",
                        "description": "a",
                    }
                ],
                "relationships": [],
            },
            indent=2,
        )
    )
    result = CliRunner().invoke(cli, ["check", str(arch)])
    assert result.exit_code == 1
    assert "does not exist" in result.output
