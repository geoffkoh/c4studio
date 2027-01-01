"""Starter workspaces shipped with the package, in each language.

The templates are **valid DSL or FINOS CALM exactly as they sit on disk** — no
placeholder syntax to substitute before they mean anything. That is
deliberate: it lets the test suite parse every shipped template directly
and assert it renders, which is the only thing that stops a starter
workspace shipping broken. A template that must be rendered through a
substitution pass first can only be checked after it, and the check is
easy to skip.

Naming the workspace is therefore a literal replacement of
:data:`DEFAULT_NAME`, not a template language.
"""

from __future__ import annotations

import importlib.resources
import json
from dataclasses import dataclass

# The workspace name every template carries, and the exact string `--name`
# replaces. Quoted at the replacement site so a stray occurrence in prose
# cannot be hit by accident.
DEFAULT_NAME = "My Workspace"

#: What a new file is called after its name, by the language's name as
#: ``c4 new --format`` takes it. A template ships in every one of them.
SUFFIXES = {"dsl": ".dsl", "calm": ".architecture.json"}

DEFAULT_FORMAT = "dsl"


@dataclass(frozen=True)
class Template:
    """One starter workspace.

    Attributes:
        name: The identifier passed to ``c4 new --template``.
        summary: One line, from the template's first comment, or from a
            CALM architecture's description.
        content: The file itself.
        format: Its language, a key of :data:`SUFFIXES`.
    """

    name: str
    summary: str
    content: str
    format: str = DEFAULT_FORMAT


class TemplateError(LookupError):
    """Raised when a template or a format does not exist."""


def _summarise(content: str) -> str:
    """The one-line description of a template."""
    if content.startswith("{"):  # JSON has no comments
        return str(json.loads(content)["metadata"]["description"])
    for line in content.splitlines():
        stripped = line.strip()
        if stripped.startswith("//"):
            return stripped.lstrip("/").strip()
        if stripped:
            break
    return ""


def _directory() -> importlib.resources.abc.Traversable:
    return importlib.resources.files("c4studio") / "templates"


def format_of(filename: str) -> str:
    """The format a new file called ``filename`` is written in."""
    return "calm" if filename.lower().endswith(".json") else DEFAULT_FORMAT


def _suffix(format: str) -> str:
    try:
        return SUFFIXES[format]
    except KeyError as exc:
        raise TemplateError(
            f"Unknown format {format!r}. Available: {', '.join(SUFFIXES)}"
        ) from exc


def list_templates(format: str = DEFAULT_FORMAT) -> list[Template]:
    """Every template shipped in ``format``, ordered simplest first.

    The order is explicit rather than alphabetical: someone running
    ``c4 new`` for the first time should meet ``minimal`` before
    ``full-c4``.
    """
    order = ["minimal", "system-context", "full-c4", "deployment"]
    suffix = _suffix(format)
    found = {
        entry.name[: -len(suffix)]
        for entry in _directory().iterdir()
        if entry.name.endswith(suffix)
    }
    # Anything added to the directory but not to `order` still appears,
    # rather than silently not shipping.
    names = [name for name in order if name in found] + sorted(found - set(order))
    return [get_template(name, format) for name in names]


def get_template(name: str, format: str = DEFAULT_FORMAT) -> Template:
    """Load one template by name.

    Raises:
        TemplateError: If no template of that name is shipped in ``format``.
    """
    entry = _directory() / f"{name}{_suffix(format)}"
    try:
        content = entry.read_text(encoding="utf-8")
    except (FileNotFoundError, OSError) as exc:
        available = ", ".join(template.name for template in list_templates(format))
        raise TemplateError(
            f"Unknown template {name!r}. Available: {available}"
        ) from exc
    return Template(name, _summarise(content), content, format)


def render(
    name: str, workspace_name: str | None = None, format: str = DEFAULT_FORMAT
) -> str:
    """Return a template's text, optionally renamed.

    Args:
        name: Template identifier.
        workspace_name: Replaces :data:`DEFAULT_NAME`. ``None`` leaves the
            template exactly as shipped.
        format: The language to write it in.
    """
    content = get_template(name, format).content
    if workspace_name is None or workspace_name == DEFAULT_NAME:
        return content
    # Quoted, and only the first: the name appears once, in the workspace
    # declaration, and prose in the comments must not be rewritten.
    quoted = (
        json.dumps(workspace_name, ensure_ascii=False)
        if format == "calm"
        else f'"{workspace_name}"'
    )
    return content.replace(f'"{DEFAULT_NAME}"', quoted, 1)
