"""The ``calm validate`` bridge (PP-294).

A fake ``calm`` replays what the real CLI (1.75.0, recorded in
``tests/fixtures/calm/recorded/validate-pattern/``) printed, so CI needs
no Node. One test runs the real CLI when it is installed.
"""

from __future__ import annotations

import json
import os
import shutil
import stat
import sys
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner

from c4studio.cli.main import cli
from c4studio.diagnostics import Severity
from c4studio.languages.calm import validate as validate_module
from c4studio.languages.calm.validate import (
    CALM_ENV,
    CalmCliError,
    find_calm,
    report_diagnostics,
    run_validate,
    validate_against_pattern,
)

ROOT = Path(__file__).parents[3]
SAMPLE = ROOT / "samples" / "calm" / "finos" / "getting-started"
FIXTURES = ROOT / "tests" / "fixtures" / "calm"
RECORDED = FIXTURES / "recorded" / "validate-pattern"

FAKE = """#!{python}
import json, os, sys, time
args = sys.argv[1:]
if args == ["--version"]:
    print(os.environ.get("FAKE_CALM_VERSION", "1.75.0"))
    sys.exit(0)
with open(os.environ["FAKE_CALM_ARGS"], "w") as out:
    json.dump({{"args": args, "cwd": os.getcwd()}}, out)
time.sleep(float(os.environ.get("FAKE_CALM_SLEEP", "0")))
sys.stdout.write(open(os.environ["FAKE_CALM_REPORT"]).read())
sys.exit(int(os.environ.get("FAKE_CALM_EXIT", "1")))
"""


def install_fake(folder: Path) -> Path:
    """Write the fake ``calm`` into ``folder`` and return what to run.

    On Windows a script cannot be run by its shebang, so the fake is a
    ``calm.cmd`` that hands its arguments to Python, which is also what
    ``npm install -g`` puts on the ``PATH`` there (PP-334).
    """
    folder.mkdir(exist_ok=True)
    if sys.platform == "win32":
        (folder / "calm.py").write_text(
            FAKE.format(python=sys.executable), encoding="utf-8"
        )
        command = folder / "calm.cmd"
        command.write_text(
            f'@"{sys.executable}" "%~dp0calm.py" %*\r\n', encoding="utf-8"
        )
        return command
    script = folder / "calm"
    script.write_text(FAKE.format(python=sys.executable), encoding="utf-8")
    script.chmod(script.stat().st_mode | stat.S_IEXEC)
    return script


@pytest.fixture()
def fake_calm(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A ``calm`` that replays the recorded report; returns its argv log."""
    script = install_fake(tmp_path / "bin")
    log = tmp_path / "args.json"
    monkeypatch.setenv(CALM_ENV, str(script))
    monkeypatch.setenv("FAKE_CALM_ARGS", str(log))
    monkeypatch.setenv(
        "FAKE_CALM_REPORT", str(RECORDED / "conference-signup-broken.json")
    )
    return log


@pytest.fixture()
def broken(tmp_path: Path) -> Path:
    """The getting-started sample, with its architecture broken."""
    folder = tmp_path / "sample"
    shutil.copytree(SAMPLE, folder)
    target = folder / "broken.arch.json"
    shutil.copy(FIXTURES / "conference-signup-broken.arch.json", target)
    return target


# -- reading a report ---------------------------------------------------------


def test_findings_keep_the_clis_positions(broken: Path) -> None:
    report = json.loads((RECORDED / "conference-signup-broken.json").read_text())
    found = report_diagnostics(report, broken, broken.read_text())
    expected = len(report["jsonSchemaValidationOutputs"]) + len(
        report["spectralSchemaValidationOutputs"]
    )
    assert len(found) == expected
    first = found[0]
    item = report["jsonSchemaValidationOutputs"][0]
    assert first.code == "calm:json-schema"
    assert first.severity is Severity.ERROR
    assert first.message == f"/nodes/conference-website/name: {item['message']}"
    # The CLI's characters are 0-based; a Diagnostic's columns are 1-based.
    assert (first.line, first.column) == (
        item["line_start"],
        item["character_start"] + 1,
    )
    assert first.line is not None
    assert "Conference Site" in broken.read_text().splitlines()[first.line - 1]
    placeholders = [
        d for d in found if d.code.endswith("placeholder-properties-string")
    ]
    assert placeholders and all(d.severity is Severity.WARNING for d in placeholders)


def test_a_finding_without_a_line_is_placed_by_its_path() -> None:
    """The CLI gives control findings no line; the locator finds one.

    Here the requirement has no ``control-id`` at all, so the nearest place
    is the requirement that should hold it.
    """
    arch = SAMPLE / "conference-signup-with-flow.arch.json"
    report = json.loads((RECORDED / "conference-signup.json").read_text())
    found = report_diagnostics(report, arch, arch.read_text())
    (control,) = [d for d in found if d.code == "calm:control-requirement-validation"]
    assert control.line is not None
    lines = arch.read_text().splitlines()
    assert lines[control.line - 1].strip() == "{"
    assert "requirement-url" in lines[control.line]


# -- running the CLI ----------------------------------------------------------


def test_the_cli_is_run_from_the_architectures_folder(
    fake_calm: Path, broken: Path
) -> None:
    report = run_validate(broken, "conference-signup.pattern.json")
    assert report["hasErrors"] is True
    called = json.loads(fake_calm.read_text())
    args = called["args"]
    assert args[:1] == ["validate"]
    assert args[args.index("-a") + 1] == str(broken.resolve())
    assert args[args.index("-f") + 1] == "json"
    # A relative pattern is the caller's, resolved before the folder changes.
    assert Path(args[args.index("-p") + 1]).is_absolute()
    assert args[args.index("-u") + 1] == "url-to-local-file-mapping.json"
    assert Path(called["cwd"]).resolve() == broken.parent.resolve()


def test_a_url_pattern_is_passed_as_given(fake_calm: Path, broken: Path) -> None:
    url = "https://calm.finos.org/getting-started/conference-signup.pattern.json"
    run_validate(broken, url)
    args = json.loads(fake_calm.read_text())["args"]
    assert args[args.index("-p") + 1] == url


def test_exit_code_zero_and_one_are_both_results(
    fake_calm: Path, broken: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_CALM_EXIT", "0")
    assert run_validate(broken, "p.json")["hasErrors"] is True


def test_output_that_is_not_a_report(
    fake_calm: Path, broken: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    garbage = tmp_path / "garbage.txt"
    garbage.write_text("Error: pattern not found\n")
    monkeypatch.setenv("FAKE_CALM_REPORT", str(garbage))
    with pytest.raises(CalmCliError, match="printed no report"):
        run_validate(broken, "p.json")


def test_a_timeout(
    fake_calm: Path, broken: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(validate_module, "TIMEOUT_SECONDS", 1)
    monkeypatch.setenv("FAKE_CALM_SLEEP", "3")
    with pytest.raises(CalmCliError, match="did not finish"):
        run_validate(broken, "p.json")


def test_a_different_program_called_calm(
    fake_calm: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("FAKE_CALM_VERSION", "calm: a meditation timer")
    with pytest.raises(CalmCliError, match="is not the FINOS CALM CLI"):
        find_calm()


def test_no_cli_at_all(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv(CALM_ENV, raising=False)
    monkeypatch.setenv("PATH", str(tmp_path))
    with pytest.raises(CalmCliError, match="not installed"):
        find_calm()


def test_found_on_path(
    fake_calm: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(CALM_ENV)
    monkeypatch.setenv("PATH", str(tmp_path / "bin"))
    name = "calm.cmd" if sys.platform == "win32" else "calm"
    expected = str(tmp_path / "bin" / name)
    # Windows spells the extension as PATHEXT does (`calm.CMD`).
    assert os.path.normcase(find_calm()) == os.path.normcase(expected)


def test_validate_against_pattern(fake_calm: Path, broken: Path) -> None:
    found = validate_against_pattern(broken, "conference-signup.pattern.json")
    assert any(d.code == "calm:json-schema" for d in found)
    assert all(d.path == broken for d in found)


# -- c4 lint --calm-pattern ---------------------------------------------------


def test_lint_adds_the_clis_findings(fake_calm: Path, broken: Path) -> None:
    result = CliRunner().invoke(
        cli,
        [
            "lint",
            str(broken),
            "--calm-pattern",
            "conference-signup.pattern.json",
            "--json",
        ],
    )
    assert result.exit_code == 1, result.output
    codes = {f["code"] for f in json.loads(result.stdout)}
    assert "calm:json-schema" in codes
    assert "calm:architecture-has-no-empty-string-properties" in codes


def test_lint_without_the_cli_says_how_to_install_it(
    broken: Path, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv(CALM_ENV, raising=False)
    monkeypatch.setenv("PATH", str(tmp_path))
    result = CliRunner().invoke(cli, ["lint", str(broken), "--calm-pattern", "p.json"])
    assert result.exit_code == 1
    assert "npm install -g @finos/calm-cli" in result.output


def test_lint_refuses_a_pattern_for_dsl() -> None:
    dsl = ROOT / "samples" / "structurizr" / "start-here/internet-banking/workspace.dsl"
    result = CliRunner().invoke(cli, ["lint", str(dsl), "--calm-pattern", "p.json"])
    assert result.exit_code == 2
    assert "only to a FINOS CALM architecture" in result.output


# -- the real CLI -------------------------------------------------------------


@pytest.mark.skipif(
    shutil.which("calm") is None, reason="the FINOS CALM CLI is not installed"
)
def test_the_real_cli_agrees_with_the_recording(broken: Path) -> None:
    report = run_validate(broken, str(broken.parent / "conference-signup.pattern.json"))
    recorded = json.loads((RECORDED / "conference-signup-broken.json").read_text())

    def summary(data: Any) -> list[tuple[str, str]]:
        items = [
            *data["jsonSchemaValidationOutputs"],
            *data["spectralSchemaValidationOutputs"],
        ]
        return sorted((i["code"], i["path"]) for i in items)

    assert summary(report) == summary(recorded)
