"""Reading the YAML files a publish template uses (PP-307).

Every file the publish templates read is YAML: the template itself, and
later the capability map, the data glossary and record headers
(``docs/publish-templates-plan.md``, decision 8). They are read here, the
same way, so every mistake reads the same: the file, the place in it, and
what is wrong.

**Safe by construction.** ``yaml.safe_load`` only, so a file cannot make
Python objects. **Text is text.** YAML turns an unquoted ``no`` into
``False`` and ``1.10`` into a number; a name that silently became one is
worse than an error, so anything asked for as text that did not come out
as text is refused with a hint to quote it.
"""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

import yaml


class TemplateError(Exception):
    """A template, or a file it reads, that cannot be used as written.

    The message names the file and the place in it, such as
    ``template.yaml: sections[2].kind: unknown kind "data-flw"``.
    """


def load_yaml(text: str, origin: str) -> Any:
    """Parse ``text``, read from ``origin``, as YAML.

    Raises:
        TemplateError: It is not valid YAML; the message gives the line.
    """
    try:
        return yaml.safe_load(text)
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f", line {mark.line + 1}" if mark is not None else ""
        problem = getattr(exc, "problem", None) or str(exc)
        raise TemplateError(f"{origin}{where}: not valid YAML: {problem}") from None


def load_yaml_file(path: Path) -> Any:
    """Read and parse the YAML file at ``path``.

    Raises:
        TemplateError: It cannot be read, or is not valid YAML.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as exc:
        raise TemplateError(f"{path}: cannot be read: {exc.strerror}") from None
    return load_yaml(text, str(path))


class Fields:
    """Typed access to parsed YAML, naming the place of every mistake.

    Args:
        origin: The file, as it should appear in a message.
    """

    def __init__(self, origin: str) -> None:
        self.origin = origin

    def error(self, place: str, problem: str) -> TemplateError:
        """An error at ``place`` in this file."""
        where = f"{self.origin}: {place}" if place else self.origin
        return TemplateError(f"{where}: {problem}")

    def mapping(
        self,
        value: Any,
        place: str,
        *,
        allowed: Iterable[str],
        required: Iterable[str] = (),
    ) -> dict[str, Any]:
        """``value`` as a mapping with only ``allowed`` keys, and every
        ``required`` one."""
        if not isinstance(value, dict):
            raise self.error(place, f"must be a mapping, not {_kind(value)}")
        allowed = tuple(allowed)
        for key in value:
            if not isinstance(key, str) or key not in allowed:
                known = ", ".join(allowed)
                raise self.error(
                    _join(place, str(key)), f"unknown key (known keys: {known})"
                )
        for key in required:
            if key not in value:
                raise self.error(_join(place, key), "is required")
        return value

    def sequence(self, value: Any, place: str) -> list[Any]:
        """``value`` as a list."""
        if not isinstance(value, list):
            raise self.error(place, f"must be a list, not {_kind(value)}")
        return value

    def text(self, value: Any, place: str) -> str:
        """``value`` as non-empty text."""
        if not isinstance(value, str):
            hint = (
                "; put it in quotes"
                if isinstance(value, bool | int | float) or value is None
                else ""
            )
            raise self.error(place, f"must be text, not {_kind(value)}{hint}")
        if not value.strip():
            raise self.error(place, "must not be empty")
        return value.strip()

    def texts(self, value: Any, place: str) -> tuple[str, ...]:
        """``value`` as one text or a list of texts."""
        if isinstance(value, list):
            return tuple(
                self.text(item, f"{place}[{i}]") for i, item in enumerate(value)
            )
        return (self.text(value, place),)

    def boolean(self, value: Any, place: str) -> bool:
        """``value`` as ``true`` or ``false``."""
        if not isinstance(value, bool):
            raise self.error(place, f"must be true or false, not {_kind(value)}")
        return value


def _join(place: str, key: str) -> str:
    return f"{place}.{key}" if place else key


def _kind(value: Any) -> str:
    if value is None:
        return "nothing"
    if isinstance(value, bool):
        return f"{str(value).lower()} (a yes/no value)"
    if isinstance(value, int | float):
        return f"{value} (a number)"
    if isinstance(value, str):
        return "text"
    if isinstance(value, list):
        return "a list"
    if isinstance(value, dict):
        return "a mapping"
    return type(value).__name__
