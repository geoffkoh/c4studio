"""``c4 export --format calm`` from the command line (PP-291)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

from click.testing import CliRunner

from c4studio.cli.main import cli

ROOT = Path(__file__).parent.parent.parent
CALM = ROOT / "samples" / "calm" / "finos" / "calm-architecture" / "calm-3.json"
DSL = ROOT / "samples" / "structurizr" / "start-here/internet-banking/workspace.dsl"


def test_dsl_exports_as_calm(tmp_path: Path) -> None:
    out = tmp_path / "out" / "arch.json"
    result = CliRunner().invoke(
        cli, ["export", str(DSL), "--format", "calm", "-o", str(out)]
    )
    assert result.exit_code == 0, result.output
    document = json.loads(out.read_text())
    assert document["$schema"].startswith("https://calm.finos.org/release/1.4/")
    assert any(n["node-type"] == "actor" for n in document["nodes"])


def test_a_calm_file_is_written_back_as_it_is(tmp_path: Path) -> None:
    source = tmp_path / "calm-3.json"
    shutil.copy(CALM, source)
    result = CliRunner().invoke(cli, ["export", str(source), "-f", "calm"])
    assert result.exit_code == 0, result.output
    assert result.output == source.read_text()


def test_warnings_go_to_stderr(tmp_path: Path) -> None:
    source = tmp_path / "w.dsl"
    source.write_text(
        """workspace {
            model {
                s = softwareSystem "S"
                a = deploymentEnvironment "A" { deploymentNode "One" }
                b = deploymentEnvironment "B" { deploymentNode "Two" }
            }
        }"""
    )
    result = CliRunner().invoke(cli, ["export", str(source), "-f", "calm"])
    assert result.exit_code == 0, result.output
    assert "[calm-export:environment]" in result.stderr
    json.loads(result.stdout)

    picked = CliRunner().invoke(
        cli, ["export", str(source), "-f", "calm", "--environment", "B"]
    )
    assert picked.exit_code == 0
    assert "Two" in picked.stdout and "One" not in picked.stdout

    unknown = CliRunner().invoke(
        cli, ["export", str(source), "-f", "calm", "--environment", "C"]
    )
    assert unknown.exit_code == 1
    assert "'C'" in unknown.output


def test_environment_needs_calm() -> None:
    result = CliRunner().invoke(cli, ["export", str(DSL), "--environment", "Live"])
    assert result.exit_code == 2
    assert "--format calm" in result.output


def test_structurizr_stays_the_default() -> None:
    result = CliRunner().invoke(cli, ["export", str(DSL)])
    assert result.exit_code == 0
    assert "model" in json.loads(result.stdout)["workspace"]
