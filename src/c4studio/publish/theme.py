"""Theme packs: how a published site looks (PP-315).

A template decides what a site holds and how it is laid out; a theme
decides its colours, type and finish, so one template can be published in
a house style. A theme is a folder:

- ``theme.yaml`` (required): its ``name``, a ``description``, its
  ``mode`` (``light`` or ``dark``) and the ``fonts`` c4studio ships that it
  uses (``inter``);
- ``theme.css`` (required): **design tokens**, CSS custom properties such
  as ``--c4-accent`` and ``--c4-font``, and any rules of its own;
- any files ``theme.css`` refers to, such as a logo or a font of its own.

Chosen by ``c4 publish --theme``, then the workspace property
``c4studio.publish.theme``, then the template's ``theme``; none of them
means no theme, and the site is the one the template draws.

**Still self-contained.** A theme is copied into the site with the fonts
it names, and its CSS may refer only to files in its own folder and to
``data:`` URIs: ``@import`` and any address with a scheme or a host are
refused, after undoing CSS escapes, so ``\\75 rl(`` is read as ``url(``.
A theme is CSS, never script.
"""

from __future__ import annotations

import importlib.resources
import re
from dataclasses import dataclass
from importlib.resources.abc import Traversable
from pathlib import Path, PurePosixPath

from c4studio.models import Workspace
from c4studio.publish.yamlfile import Fields, TemplateError, load_yaml

#: The workspace property naming a theme, as ``--theme`` does.
THEME_PROPERTY = "c4studio.publish.theme"

THEME_FILE = "theme.yaml"
THEME_CSS = "theme.css"

#: A theme's ``mode``: what it is drawn for.
MODES = ("light", "dark")

#: The fonts c4studio ships, which a theme may name in ``fonts``.
FONTS = ("inter",)

#: Where a theme and the fonts it uses go in a site.
THEME_FOLDER = "assets/theme"
FONTS_FOLDER = "assets/fonts"

#: Files of a theme folder never copied into a site.
_NOT_COPIED = frozenset({THEME_FILE, THEME_CSS})


@dataclass(frozen=True)
class Theme:
    """A loaded and checked theme.

    Attributes:
        name: Its name, from ``theme.yaml``.
        description: One line on what it looks like.
        mode: ``light`` or ``dark``.
        fonts: The shipped fonts it uses.
        css: ``theme.css``.
        files: Every other file in its folder, by path within it, to copy
            beside ``theme.css``.
        origin: Where it came from: a bundled name or a folder.
    """

    name: str
    description: str
    mode: str
    fonts: tuple[str, ...]
    css: str
    files: tuple[tuple[str, bytes], ...] = ()
    origin: str = ""


def _bundled() -> Traversable:
    return importlib.resources.files("c4studio.publish") / "themes"


def _fonts() -> Traversable:
    return importlib.resources.files("c4studio.publish") / "fonts"


def bundled_theme_names() -> list[str]:
    """The names of the themes c4studio ships, sorted."""
    return sorted(
        entry.name
        for entry in _bundled().iterdir()
        if entry.is_dir() and entry.joinpath(THEME_FILE).is_file()
    )


def load_bundled_theme(name: str) -> Theme:
    """The bundled theme ``name``.

    Raises:
        TemplateError: There is none by that name.
    """
    if name not in bundled_theme_names():
        raise TemplateError(
            f'no theme named "{name}" (bundled: {", ".join(bundled_theme_names())})'
        )
    return load_theme(_bundled() / name, name)


def load_theme(folder: Traversable | Path, origin: str | None = None) -> Theme:
    """Load and check the theme in ``folder``.

    Raises:
        TemplateError: Something in it cannot be used as written, or its
            CSS reaches outside the folder.
    """
    origin = origin or str(folder)
    spec_file = folder.joinpath(THEME_FILE)
    if not spec_file.is_file():
        raise TemplateError(f"{origin}: no {THEME_FILE} in the theme folder")
    where = f"{origin}/{THEME_FILE}"
    fields = Fields(where)
    data = fields.mapping(
        load_yaml(spec_file.read_text(encoding="utf-8"), where),
        "",
        allowed=("name", "description", "mode", "fonts"),
        required=("name",),
    )
    name = fields.text(data["name"], "name")
    description = (
        fields.text(data["description"], "description") if "description" in data else ""
    )
    mode = fields.text(data.get("mode", "light"), "mode")
    if mode not in MODES:
        raise fields.error("mode", f'unknown mode "{mode}" (modes: {", ".join(MODES)})')
    fonts = fields.texts(data["fonts"], "fonts") if "fonts" in data else ()
    for font in fonts:
        if font not in FONTS:
            raise fields.error(
                "fonts", f'no font named "{font}" (fonts: {", ".join(FONTS)})'
            )

    css_file = folder.joinpath(THEME_CSS)
    if not css_file.is_file():
        raise TemplateError(f"{origin}: no {THEME_CSS} in the theme folder")
    css = css_file.read_text(encoding="utf-8")
    files = tuple(_files(folder))
    check_css(css, {path for path, _ in files}, f"{origin}/{THEME_CSS}")
    return Theme(
        name=name,
        description=description,
        mode=mode,
        fonts=tuple(dict.fromkeys(fonts)),
        css=css,
        files=files,
        origin=origin,
    )


def _files(folder: Traversable | Path, prefix: str = "") -> list[tuple[str, bytes]]:
    """Every file in a theme folder but its own two, by relative path."""
    found: list[tuple[str, bytes]] = []
    for entry in sorted(folder.iterdir(), key=lambda e: e.name):
        if entry.name.startswith((".", "_")):
            continue
        relative = f"{prefix}{entry.name}"
        if entry.is_dir():
            found.extend(_files(entry, f"{relative}/"))
        elif relative not in _NOT_COPIED:
            found.append((relative, entry.read_bytes()))
    return found


# --- keeping a site self-contained ---------------------------------------------

_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_ESCAPE = re.compile(r"\\([0-9a-fA-F]{1,6})\s?|\\(.)", re.DOTALL)
_URL = re.compile(r"url\(\s*(?:\"([^\"]*)\"|'([^']*)'|([^)\s]*))\s*\)", re.IGNORECASE)
_STRING = re.compile(r"\"([^\"]*)\"|'([^']*)'")
_SCHEME = re.compile(r"^\s*[a-zA-Z][a-zA-Z0-9+.-]*:")
#: A string that is an address: ``image-set("https://…")`` loads it.
_ADDRESS = re.compile(
    r"^\s*(?:[a-zA-Z][a-zA-Z0-9+.-]*://|//|(?:javascript|blob|file|https?|ftp|wss?):)",
    re.IGNORECASE,
)


def _unescape(css: str) -> str:
    """CSS with its escapes undone, so a hidden ``url(`` reads as one."""

    def replace(match: re.Match[str]) -> str:
        if match.group(1):
            point = int(match.group(1), 16)
            return chr(point) if 0 < point <= 0x10FFFF else "\ufffd"
        return match.group(2)

    return _ESCAPE.sub(replace, css)


def _outside(address: str) -> bool:
    """Whether ``address`` names something outside the theme's folder."""
    value = address.strip()
    if value.lower().startswith("data:"):
        return False
    if _SCHEME.match(value) or value.startswith(("/", "\\")):
        return True
    return ".." in PurePosixPath(value.split("#")[0].split("?")[0]).parts


def check_css(css: str, files: set[str], origin: str) -> None:
    """Refuse CSS that would reach outside the site.

    Args:
        css: The stylesheet.
        files: The paths it may refer to, relative to it.
        origin: Where it came from, for the error.

    Raises:
        TemplateError: It has an ``@import``, an address with a scheme
            (other than ``data:``) or a host, an absolute path or one that
            climbs out of the folder, or a ``url()`` naming a file the
            folder does not have.
    """
    text = _unescape(_COMMENT.sub("", css))
    if re.search(r"@import\b", text, re.IGNORECASE):
        raise TemplateError(f"{origin}: @import is not allowed; a theme is one file")
    for match in _URL.finditer(text):
        address = next(g for g in match.groups() if g is not None).strip()
        if _outside(address):
            raise TemplateError(
                f"{origin}: url({address}) reaches outside the theme folder; "
                "a published site must work with no network"
            )
        if address.lower().startswith("data:") or address.startswith("#"):
            continue
        path = str(PurePosixPath(address.split("#")[0].split("?")[0]))
        if path not in files:
            raise TemplateError(
                f"{origin}: url({address}): no such file in the theme folder"
            )
    for match in _STRING.finditer(text):
        value = match.group(1) if match.group(1) is not None else match.group(2)
        if _ADDRESS.match(value):
            raise TemplateError(
                f'{origin}: "{value}" is an address outside the theme folder; '
                "a published site must work with no network"
            )


# --- choosing one ------------------------------------------------------------


def resolve_theme(
    choice: str | None,
    workspace: Workspace,
    template_theme: str | None,
    source_dir: Path | None,
) -> Theme | None:
    """The theme a publish run uses, if any.

    Args:
        choice: ``--theme``, a bundled name or a folder; ``None`` falls
            back to the workspace's ``c4studio.publish.theme``, then to
            the template's ``theme``.
        workspace: The workspace being published.
        template_theme: The template's ``theme``, if it names one.
        source_dir: The folder of the workspace's file, which a relative
            folder is resolved against; ``None`` means the current one.

    Raises:
        TemplateError: The choice names no theme, or the theme cannot be
            used.
    """
    origin = "--theme"
    if choice is None:
        choice = workspace.properties.get(THEME_PROPERTY)
        origin = THEME_PROPERTY
    if choice is None:
        choice = template_theme
        origin = "the template's theme"
    if choice is None or not choice.strip():
        return None
    choice = choice.strip()
    folder = ((source_dir or Path.cwd()) / choice).expanduser()
    if "/" in choice or "\\" in choice or folder.is_dir():
        if not folder.is_dir():
            raise TemplateError(f"{origin}: no theme folder at {folder}")
        return load_theme(folder)
    if choice in bundled_theme_names():
        return load_bundled_theme(choice)
    raise TemplateError(
        f'{origin}: no theme named "{choice}" '
        f"(bundled: {', '.join(bundled_theme_names())}; a folder needs a path)"
    )


def copy_theme(name: str, destination: Path) -> list[Path]:
    """Write the bundled theme ``name`` into ``destination``, to edit.

    Raises:
        TemplateError: No such theme, or ``destination`` is a folder that
            is not empty: copying must not overwrite anyone's work.
    """
    load_bundled_theme(name)
    if destination.exists() and any(destination.iterdir()):
        raise TemplateError(f"{destination} is not empty; copy into a new folder")
    destination.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    source = _bundled() / name
    for relative, data in [
        (THEME_FILE, source.joinpath(THEME_FILE).read_bytes()),
        (THEME_CSS, source.joinpath(THEME_CSS).read_bytes()),
        *_files(source),
    ]:
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(data)
        written.append(target)
    return written


# --- writing it into a site ----------------------------------------------------


def theme_head(theme: Theme, root: str) -> str:
    """The tags a page needs for ``theme``, from a page ``root`` away from
    the site's top: the fonts, then the theme, last of the stylesheets so
    its tokens and rules win."""
    tags = [
        f'<link rel="stylesheet" href="{root}{FONTS_FOLDER}/{font}/fonts.css">\n'
        for font in theme.fonts
    ]
    tags.append(f'<link rel="stylesheet" href="{root}{THEME_FOLDER}/{THEME_CSS}">\n')
    if theme.mode == "dark":
        tags.append('<meta name="color-scheme" content="dark">\n')
    return "".join(tags)


def theme_files(theme: Theme, bridge: str) -> list[tuple[str, bytes]]:
    """Every file ``theme`` adds to a site, by path from its top.

    Args:
        theme: The theme.
        bridge: Rules that apply the theme's tokens to the layout's own
            stylesheet, written before the theme's CSS so the theme can
            override them.
    """
    css = f"/* Theme: {theme.name} */\n{bridge}\n{theme.css}"
    found: list[tuple[str, bytes]] = [
        (f"{THEME_FOLDER}/{THEME_CSS}", css.encode("utf-8"))
    ]
    found.extend((f"{THEME_FOLDER}/{path}", data) for path, data in theme.files)
    for font in theme.fonts:
        found.extend(
            (f"{FONTS_FOLDER}/{font}/{entry.name}", entry.read_bytes())
            for entry in sorted((_fonts() / font).iterdir(), key=lambda e: e.name)
            if entry.is_file() and entry.name != "README.md"
        )
    return found
