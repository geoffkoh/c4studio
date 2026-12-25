"""The VS Code extension installs a backend that can do what it asks (PP-341).

Someone without ``c4`` on their machine gets the version pinned in
``resolve.ts``. It sat at 0.2.0 for seven releases while the extension
came to need commands 0.2.0 does not have, and the preview said the
workspace had no views.
"""

from __future__ import annotations

import re
import tomllib
from pathlib import Path

import pytest
from click import Command, Group

from c4studio.cli.main import cli

ROOT = Path(__file__).parent.parent
SOURCES = ROOT / "editors" / "vscode" / "src"


def test_the_pinned_backend_is_this_release() -> None:
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    pin = re.search(
        r'DEFAULT_BACKEND_SPEC = "c4studio==([^"]+)"',
        (SOURCES / "resolve.ts").read_text(encoding="utf-8"),
    )
    assert pin is not None
    assert pin.group(1) == project["project"]["version"]


def _calls() -> list[tuple[str, str]]:
    """Each ``c4`` command the extension runs, with each option it passes."""
    found: list[tuple[str, str]] = []
    for path in sorted(SOURCES.glob("*.ts")):
        text = path.read_text(encoding="utf-8")
        for match in re.finditer(r"\.\.\.command\.slice\(1\),([^\]]+)\]", text):
            words = re.findall(r'"([^"]+)"', match.group(1))
            found += [(words[0], word) for word in words[1:] if word.startswith("--")]
            found.append((words[0], ""))
    return found


@pytest.mark.parametrize(("command", "option"), _calls())
def test_the_cli_has_what_the_extension_runs(command: str, option: str) -> None:
    assert isinstance(cli, Group)
    known: Command | None = cli.commands.get(command)
    assert known is not None, f"c4 has no command {command}"
    if option:
        assert option in {
            opt
            for param in known.params
            for opt in (*param.opts, *param.secondary_opts)
        }


def test_the_calls_are_found() -> None:
    """The pattern above matching nothing would make those tests pass."""
    assert {command for command, _ in _calls()} >= {
        "check",
        "list-perspectives",
        "list-views",
        "render",
        "webapp",
    }
