"""The Studio's configuration file (PP-302).

``c4 webapp`` can start from a TOML file instead of a row of flags::

    [webapp]
    path = "~/architecture"      # what to serve when no PATH is given
    assistant = true
    port = 8091

The file is found in this order: ``--config FILE``, the ``C4STUDIO_CONFIG``
environment variable, then ``config.toml`` in the user's config folder
(``$XDG_CONFIG_HOME/c4studio``, by default ``~/.config/c4studio``).

It is deliberately **never** read from the workspace folder or the current
directory. Two settings, ``assistant`` and ``dynamic_perspectives``, make
this machine reach the network; a file that travelled with a cloned
repository must not be able to switch them on.

A command-line flag always wins over the file. Every mistake — an unknown
key, a wrong type, a credential — is a :class:`ConfigError` naming its
place, because a setting that is silently ignored is worse than none.
"""

from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

ENV_VAR = "C4STUDIO_CONFIG"
"""Environment variable naming a configuration file."""

TEMPLATE = """\
# c4studio configuration. Every setting is optional; a command-line flag
# always wins over this file. Delete what you do not need.

[webapp]
# What `c4 webapp` serves when it is given no PATH: a folder or one file.
# Relative to this file; `~` is your home folder.
# path = "~/architecture"

# The assistant sends your workspace to Anthropic. Needs ANTHROPIC_API_KEY
# in the environment: never put the key in this file.
# assistant = false

# Read a perspective's url for its live value.
# dynamic_perspectives = false

# Serve read-only, as Viewer.
# viewer = false

# host = "127.0.0.1"
# port = 8090

# Open a browser window when the server starts.
# browser = true
"""


class ConfigError(ValueError):
    """A configuration file that cannot be used, with the reason and place."""


@dataclass(frozen=True)
class WebappConfig:
    """The ``[webapp]`` table. ``None`` means "not set in the file".

    Attributes:
        path: What to serve when ``c4 webapp`` is given no PATH, already
            resolved against the file's folder.
        assistant: Enable the assistant.
        dynamic_perspectives: Follow perspective urls.
        viewer: Serve read-only.
        host: Interface to listen on.
        port: Port to listen on.
        browser: Open a browser window on start.
    """

    path: Path | None = None
    assistant: bool | None = None
    dynamic_perspectives: bool | None = None
    viewer: bool | None = None
    host: str | None = None
    port: int | None = None
    browser: bool | None = None


@dataclass(frozen=True)
class Config:
    """A loaded configuration file.

    Attributes:
        source: The file it came from, or ``None`` when there was none.
        webapp: The ``[webapp]`` settings.
    """

    source: Path | None = None
    webapp: WebappConfig = WebappConfig()


_TYPES: dict[str, type] = {
    "path": str,
    "assistant": bool,
    "dynamic_perspectives": bool,
    "viewer": bool,
    "host": str,
    "port": int,
    "browser": bool,
}

# Keys that look like a credential. A key in a file is a key in a backup, a
# dotfiles repo, a screenshot; the assistant reads it from the environment.
_SECRET_WORDS = ("key", "token", "secret", "password")


def user_config_path() -> Path:
    """Return where the user's own configuration file lives.

    Returns:
        ``$XDG_CONFIG_HOME/c4studio/config.toml``, or
        ``~/.config/c4studio/config.toml`` when that variable is unset.
    """
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base).expanduser() / "c4studio" / "config.toml"


def find_config(explicit: Path | None = None) -> Path | None:
    """Return the configuration file to use, if any.

    Args:
        explicit: A file named with ``--config``. It must exist.

    Returns:
        The explicit file, else the one ``C4STUDIO_CONFIG`` names (which must
        exist), else the user's file when it exists, else ``None``.

    Raises:
        ConfigError: When a file named explicitly or by the environment
            does not exist.
    """
    if explicit is not None:
        if not explicit.is_file():
            raise ConfigError(f"{explicit}: no such configuration file")
        return explicit
    named = os.environ.get(ENV_VAR)
    if named:
        path = Path(named).expanduser()
        if not path.is_file():
            raise ConfigError(f"{path} (from {ENV_VAR}): no such configuration file")
        return path
    user = user_config_path()
    return user if user.is_file() else None


def load_config(path: Path | None) -> Config:
    """Read and check a configuration file.

    Args:
        path: The file, or ``None`` for an empty configuration.

    Returns:
        The configuration, with ``webapp.path`` resolved against the file's
        folder.

    Raises:
        ConfigError: On invalid TOML, an unknown table or key, a value of
            the wrong type, or anything that looks like a credential.
    """
    if path is None:
        return Config()
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{path}: not valid TOML: {exc}") from exc
    except OSError as exc:
        raise ConfigError(f"{path}: cannot be read: {exc}") from exc

    for table in data:
        if table != "webapp":
            raise ConfigError(f"{path}: unknown table [{table}]; expected [webapp]")
    raw = data.get("webapp", {})
    if not isinstance(raw, dict):
        raise ConfigError(f"{path}: webapp must be a table")
    return Config(source=path, webapp=_webapp(path, raw))


def _webapp(path: Path, raw: dict[str, Any]) -> WebappConfig:
    values: dict[str, Any] = {}
    for key, value in raw.items():
        place = f"{path}: webapp.{key}"
        if any(word in key.lower() for word in _SECRET_WORDS):
            raise ConfigError(
                f"{place}: credentials do not belong in a configuration file. "
                "Set ANTHROPIC_API_KEY in the environment instead."
            )
        expected = _TYPES.get(key)
        if expected is None:
            known = ", ".join(sorted(_TYPES))
            raise ConfigError(f"{place}: unknown setting; expected one of {known}")
        # bool is an int in Python; `port = true` is still a mistake.
        if type(value) is not expected:
            raise ConfigError(
                f"{place}: expected {_TYPE_NAMES[expected]}, got {_describe(value)}"
            )
        values[key] = value

    port = values.get("port")
    if port is not None and not 0 < port < 65536:
        raise ConfigError(f"{path}: webapp.port: {port} is not a port number")
    target = values.pop("path", None)
    resolved = None
    if target is not None:
        resolved = Path(target).expanduser()
        if not resolved.is_absolute():
            resolved = path.parent / resolved
    return WebappConfig(path=resolved, **values)


_TYPE_NAMES = {str: "a string", bool: "true or false", int: "a whole number"}


def _describe(value: object) -> str:
    if isinstance(value, bool):
        return "true or false"
    if isinstance(value, int):
        return "a whole number"
    if isinstance(value, str):
        return "a string"
    return type(value).__name__
