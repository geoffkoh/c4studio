"""``c4 webapp`` started from a configuration file (PP-302)."""

from __future__ import annotations

from dataclasses import fields
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner, Result

from c4studio import config as config_module
from c4studio.cli.main import cli
from c4studio.config import (
    TEMPLATE,
    ConfigError,
    WebappConfig,
    find_config,
    load_config,
    user_config_path,
)

MODEL = 'workspace {\n  model {\n    u = person "User"\n  }\n}\n'


@pytest.fixture(autouse=True)
def isolated(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Point the user config folder at an empty temporary one.

    Without this a developer's own ``~/.config/c4studio/config.toml`` would
    change what these tests see.
    """
    home = tmp_path / "xdg"
    monkeypatch.setenv("XDG_CONFIG_HOME", str(home))
    monkeypatch.delenv(config_module.ENV_VAR, raising=False)
    return home


@pytest.fixture
def started(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Capture what ``run_server`` is called with, instead of serving."""
    calls: list[dict[str, Any]] = []
    monkeypatch.setattr(
        "c4studio.webapp.server.run_server", lambda **kwargs: calls.append(kwargs)
    )
    monkeypatch.setattr("webbrowser.open", lambda *_: None)
    return calls


@pytest.fixture
def model(tmp_path: Path) -> Path:
    path = tmp_path / "models" / "shop.dsl"
    path.parent.mkdir()
    path.write_text(MODEL, encoding="utf-8")
    return path


def _write(path: Path, text: str) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def _run(*args: str) -> Result:
    return CliRunner().invoke(cli, ["webapp", *args])


# ---- the file ----


def test_user_config_path_follows_xdg(isolated: Path) -> None:
    assert user_config_path() == isolated / "c4studio" / "config.toml"


def test_no_file_is_an_empty_config() -> None:
    assert find_config() is None
    assert load_config(None).webapp == WebappConfig()


def test_the_template_loads_and_sets_nothing(tmp_path: Path) -> None:
    config = load_config(_write(tmp_path / "c.toml", TEMPLATE))
    assert config.webapp == WebappConfig()


def test_every_setting_is_read(tmp_path: Path) -> None:
    path = _write(
        tmp_path / "conf" / "c.toml",
        "[webapp]\n"
        'path = "../models"\n'
        "assistant = true\n"
        "dynamic_perspectives = true\n"
        "viewer = true\n"
        'host = "0.0.0.0"\n'
        "port = 9000\n"
        "browser = false\n",
    )
    webapp = load_config(path).webapp
    assert webapp == WebappConfig(
        path=tmp_path / "conf" / ".." / "models",
        assistant=True,
        dynamic_perspectives=True,
        viewer=True,
        host="0.0.0.0",
        port=9000,
        browser=False,
    )
    # Every field is covered, so a new one cannot be left out of the file.
    assert all(getattr(webapp, f.name) is not None for f in fields(WebappConfig))


def test_home_in_path_is_expanded(tmp_path: Path) -> None:
    path = _write(tmp_path / "c.toml", '[webapp]\npath = "~/arch"\n')
    assert load_config(path).webapp.path == Path.home() / "arch"


@pytest.mark.parametrize(
    ("text", "message"),
    [
        ("[webapp]\nassistent = true\n", "webapp.assistent: unknown setting"),
        ("[studio]\nport = 1\n", "unknown table [studio]"),
        ('[webapp]\nport = "8090"\n', "expected a whole number, got a string"),
        ("[webapp]\nport = true\n", "expected a whole number, got true or false"),
        ('[webapp]\nassistant = "yes"\n', "expected true or false, got a string"),
        ("[webapp]\nport = 70000\n", "70000 is not a port number"),
        ("[webapp\n", "not valid TOML"),
        ('[webapp]\nanthropic_api_key = "sk-x"\n', "credentials do not belong"),
        ('[webapp]\napi_token = "x"\n', "credentials do not belong"),
    ],
)
def test_mistakes_are_named(tmp_path: Path, text: str, message: str) -> None:
    path = _write(tmp_path / "c.toml", text)
    with pytest.raises(ConfigError, match=message.replace("[", r"\[")):
        load_config(path)


def test_a_credential_is_never_echoed(tmp_path: Path) -> None:
    path = _write(tmp_path / "c.toml", '[webapp]\nanthropic_api_key = "sk-secret"\n')
    with pytest.raises(ConfigError) as caught:
        load_config(path)
    assert "sk-secret" not in str(caught.value)


def test_find_order(
    tmp_path: Path, isolated: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = _write(isolated / "c4studio" / "config.toml", "")
    assert find_config() == user
    named = _write(tmp_path / "named.toml", "")
    monkeypatch.setenv(config_module.ENV_VAR, str(named))
    assert find_config() == named
    explicit = _write(tmp_path / "explicit.toml", "")
    assert find_config(explicit) == explicit


def test_a_named_file_must_exist(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(ConfigError, match="no such configuration file"):
        find_config(tmp_path / "missing.toml")
    monkeypatch.setenv(config_module.ENV_VAR, str(tmp_path / "missing.toml"))
    with pytest.raises(ConfigError, match="from C4STUDIO_CONFIG"):
        find_config()


def test_the_workspace_folder_is_never_searched(
    model: Path, started: list[dict[str, Any]], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A file that came with a cloned model must not switch on the network."""
    for place in (model.parent, model.parent.parent):
        _write(place / "config.toml", "[webapp]\nassistant = true\n")
        _write(place / "c4studio.toml", "[webapp]\nassistant = true\n")
    monkeypatch.chdir(model.parent)
    result = _run(str(model), "--no-browser")
    assert result.exit_code == 0, result.output
    assert started[0]["assistant"] is False


# ---- c4 webapp ----


def test_defaults_without_a_file(model: Path, started: list[dict[str, Any]]) -> None:
    result = _run(str(model), "--no-browser")
    assert result.exit_code == 0, result.output
    assert started == [
        {
            "root": model.parent,
            "initial": model,
            "host": "127.0.0.1",
            "port": 8090,
            "read_only": False,
            "assistant": False,
            "dynamic_perspectives": False,
        }
    ]
    assert "Using configuration" not in result.output


def test_the_user_file_turns_features_on(
    model: Path, started: list[dict[str, Any]], isolated: Path
) -> None:
    path = _write(
        isolated / "c4studio" / "config.toml",
        "[webapp]\nassistant = true\nport = 9100\nbrowser = false\n",
    )
    result = _run(str(model))
    assert result.exit_code == 0, result.output
    assert started[0]["assistant"] is True
    assert started[0]["port"] == 9100
    assert f"Using configuration {path} (assistant on)" in result.output


def test_flags_win_over_the_file(
    model: Path, started: list[dict[str, Any]], tmp_path: Path
) -> None:
    path = _write(
        tmp_path / "c.toml",
        "[webapp]\nassistant = true\nviewer = true\nport = 9100\n",
    )
    result = _run(
        str(model), "--config", str(path), "--no-assistant", "--studio",
        "--port", "9200", "--no-browser",
    )  # fmt: skip
    assert result.exit_code == 0, result.output
    assert started[0]["assistant"] is False
    assert started[0]["read_only"] is False
    assert started[0]["port"] == 9200


def test_path_from_the_file(
    model: Path, started: list[dict[str, Any]], tmp_path: Path
) -> None:
    path = _write(tmp_path / "c.toml", '[webapp]\npath = "models"\nbrowser = false\n')
    result = _run("--config", str(path))
    assert result.exit_code == 0, result.output
    assert started[0]["root"] == tmp_path / "models"
    assert started[0]["initial"] is None


def test_a_path_on_the_command_line_wins(
    model: Path, started: list[dict[str, Any]], tmp_path: Path
) -> None:
    path = _write(tmp_path / "c.toml", '[webapp]\npath = "elsewhere"\n')
    result = _run(str(model), "--config", str(path), "--no-browser")
    assert result.exit_code == 0, result.output
    assert started[0]["initial"] == model


def test_no_path_anywhere_is_a_usage_error(started: list[dict[str, Any]]) -> None:
    result = _run("--no-browser")
    assert result.exit_code == 2
    assert "no configuration file names one" in result.output
    assert started == []


def test_a_missing_path_in_the_file_is_named(
    started: list[dict[str, Any]], tmp_path: Path
) -> None:
    path = _write(tmp_path / "c.toml", '[webapp]\npath = "gone"\n')
    result = _run("--config", str(path))
    assert result.exit_code == 1
    assert "webapp.path" in result.output and "does not exist" in result.output


def test_a_bad_file_stops_the_server(
    model: Path, started: list[dict[str, Any]], isolated: Path
) -> None:
    _write(isolated / "c4studio" / "config.toml", "[webapp]\nasistant = true\n")
    result = _run(str(model), "--no-browser")
    assert result.exit_code == 1
    assert "webapp.asistant: unknown setting" in result.output
    assert started == []


def test_no_config_ignores_every_file(
    model: Path, started: list[dict[str, Any]], isolated: Path
) -> None:
    _write(isolated / "c4studio" / "config.toml", "[webapp]\nassistant = true\n")
    result = _run(str(model), "--no-browser", "--no-config")
    assert result.exit_code == 0, result.output
    assert started[0]["assistant"] is False


def test_config_and_no_config_conflict(model: Path, tmp_path: Path) -> None:
    path = _write(tmp_path / "c.toml", "")
    result = _run(str(model), "--config", str(path), "--no-config")
    assert result.exit_code == 2


# ---- c4 config ----


def test_config_init_path_and_show(isolated: Path) -> None:
    runner = CliRunner()
    target = isolated / "c4studio" / "config.toml"

    shown = runner.invoke(cli, ["config", "path"])
    assert shown.output.strip() == f"{target}: does not exist"
    assert "No configuration file" in runner.invoke(cli, ["config", "show"]).output

    created = runner.invoke(cli, ["config", "init"])
    assert created.exit_code == 0, created.output
    assert target.read_text(encoding="utf-8") == TEMPLATE
    assert runner.invoke(cli, ["config", "init"]).exit_code == 1
    assert runner.invoke(cli, ["config", "init", "--force"]).exit_code == 0

    target.write_text("[webapp]\nassistant = true\nport = 9000\n", encoding="utf-8")
    shown = runner.invoke(cli, ["config", "show"])
    assert shown.exit_code == 0
    assert shown.output.splitlines() == [
        str(target),
        "  webapp.assistant = true",
        "  webapp.port = 9000",
    ]


def test_config_show_reports_mistakes(tmp_path: Path) -> None:
    path = _write(tmp_path / "c.toml", "[webapp]\nport = 0\n")
    result = CliRunner().invoke(cli, ["config", "show", "--config", str(path)])
    assert result.exit_code == 1
    assert "not a port number" in result.output


def test_viewer_says_the_assistant_is_unavailable(
    model: Path, started: list[dict[str, Any]], tmp_path: Path
) -> None:
    path = _write(tmp_path / "c.toml", "[webapp]\nassistant = true\nviewer = true\n")
    result = _run(str(model), "--config", str(path), "--no-browser")
    assert result.exit_code == 0, result.output
    assert "not available in Viewer mode" in result.output
