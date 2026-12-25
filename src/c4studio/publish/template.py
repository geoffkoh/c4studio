"""Publish templates: what a site is made of, and how it looks (PP-307).

A template is a folder:

- ``template.yaml`` (required): its name, its layout (``sidebar``,
  ``tabs`` or ``portal``) and its sections, each a ``kind`` c4studio
  provides under a ``title`` that names its navigation group, or in the
  ``tabs`` and ``portal`` layouts its tab; whether it is ``interactive``
  (PP-313), which adds c4studio's own diagram viewer; and the ``theme``
  it is published in by default (PP-315, ``publish/theme.py``);
- ``page.html`` (optional): the page frame, with the placeholders in
  ``FRAME_PLACEHOLDERS``;
- ``site.css`` (optional): replaces the built-in stylesheet.

Declarative on purpose (plan decision 1): a template picks from kinds
c4studio implements and runs nothing, so one from a cloned repository is
as safe to publish with as the built-in ones, and escaping stays here.

Chosen by ``c4 publish --template``, then the workspace property
``c4studio.publish.template``, then ``default``. A choice is a path when
it contains a path separator or names an existing folder (relative to the
workspace's folder), and otherwise the name of a bundled template.
"""

from __future__ import annotations

import fnmatch
import importlib.resources
import re
from dataclasses import dataclass, field, replace
from importlib.resources.abc import Traversable
from pathlib import Path
from string import Template as StringTemplate

from c4studio.graph.react_flow import is_supported
from c4studio.models import View, Workspace
from c4studio.models.enums import ViewType
from c4studio.publish.yamlfile import Fields, TemplateError, load_yaml

#: The workspace property naming a template, as ``--template`` does.
TEMPLATE_PROPERTY = "c4studio.publish.template"

#: The page layouts a template can use.
LAYOUTS = ("sidebar", "tabs", "portal")

#: The section kinds a template can use, in the plan's order.
KINDS = (
    "overview",
    "dashboard",
    "catalogue",
    "views",
    "docs",
    "decisions",
    "records",
    "capability-map",
    "data-flow",
    "data-lineage",
)

#: The kinds that read a file or folder named by ``source``.
SOURCED_KINDS = ("records", "capability-map")

#: The keys a section of each kind may have besides ``title`` and ``kind``.
KIND_KEYS: dict[str, tuple[str, ...]] = {
    "views": ("select",),
    "records": ("source", "optional"),
    "capability-map": ("source", "optional"),
    "data-flow": ("level", "optional"),
    "data-lineage": ("glossary", "optional"),
}

#: The levels a ``data-flow`` section draws at.
DATA_FLOW_LEVELS = ("system", "container")

#: The placeholders a ``page.html`` may use. ``head`` and ``scripts`` are
#: empty unless the template is ``interactive`` or has a theme (PP-313,
#: PP-315): ``head`` goes last in ``<head>``, ``scripts`` last in
#: ``<body>``. ``breadcrumbs`` and ``footer`` (PP-316) are filled in every
#: layout; only the ``portal`` frame places them.
FRAME_PLACEHOLDERS = (
    "title",
    "stylesheet",
    "head",
    "nav",
    "subnav",
    "breadcrumbs",
    "content",
    "footer",
    "scripts",
)

#: The kinds that write the site's front page, ``index.html``.
FRONT_PAGE_KINDS = ("overview", "dashboard")

#: The file names in a template folder.
TEMPLATE_FILE = "template.yaml"
FRAME_FILE = "page.html"
STYLESHEET_FILE = "site.css"

#: View types as ``select.type`` may spell them, without case or
#: punctuation: ``systemContext``, ``SystemContext`` and
#: ``system-context`` are one type.
_TYPES = {
    re.sub(r"[^a-z]", "", t.value.lower()): t
    for t in ViewType
    if t not in (ViewType.CUSTOM, ViewType.IMAGE)
}


@dataclass(frozen=True)
class SectionSpec:
    """One section of a template.

    Attributes:
        title: Its navigation group, or in the ``tabs`` layout its tab.
            Sections with the same title share one.
        kind: Which section kind writes it.
        types: For ``views``, the view types it takes; empty means any.
        keys: For ``views``, the view keys it takes, as shell-style
            patterns (``ems*``); empty means any.
        source: For a kind that reads the project folder, the file or
            folder it reads, relative to the workspace's folder.
        optional: Leave the section out when ``source`` is missing, or
            for ``data-lineage`` do without the glossary, rather than
            refuse to publish. A ``data-flow`` or ``data-lineage``
            section is also left out when the model names no data.
        level: For ``data-flow``, ``system`` or ``container``.
        glossary: For ``data-lineage``, the data concepts file, relative
            to the workspace's folder.
        where: The template file and the entry, for messages
            (``template.yaml: sections[3]``).
    """

    title: str
    kind: str
    types: tuple[ViewType, ...] = ()
    keys: tuple[str, ...] = ()
    source: str | None = None
    optional: bool = False
    level: str = "container"
    glossary: str | None = None
    where: str = field(default="", compare=False)

    def source_path(self, source_dir: Path | None) -> Path | None:
        """``source`` resolved against the workspace's folder, or ``None``
        when the section reads nothing."""
        return _resolve(self.source, source_dir)

    def glossary_path(self, source_dir: Path | None) -> Path | None:
        """``glossary`` resolved against the workspace's folder, or
        ``None`` when the section has none."""
        return _resolve(self.glossary, source_dir)

    def selects(self, view: View) -> bool:
        """Whether this ``views`` section takes ``view``."""
        if self.types and view.type not in self.types:
            return False
        return not self.keys or any(
            fnmatch.fnmatchcase(view.key, pattern) for pattern in self.keys
        )


def _either(words: list[str]) -> str:
    """``a``, ``a or b``, ``a, b or c``."""
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} or {words[-1]}"


def _resolve(relative: str | None, source_dir: Path | None) -> Path | None:
    if relative is None:
        return None
    return ((source_dir or Path.cwd()) / relative).expanduser()


@dataclass(frozen=True)
class Template:
    """A loaded and checked template.

    Attributes:
        name: Its name, from ``template.yaml``.
        layout: ``sidebar``, ``tabs`` or ``portal``.
        sections: Its sections, in navigation order.
        frame: ``page.html``, if the template has one.
        stylesheet: ``site.css``, if the template has one.
        origin: Where it came from: a bundled name or a folder.
        interactive: Whether its diagrams can be zoomed and clicked
            (PP-313): the site then carries c4studio's viewer and the
            model it reads, ``model.js``. A template never brings script
            of its own.
        theme: The theme it is published in unless ``--theme`` or the
            workspace names another (PP-315): a bundled name or a folder.
    """

    name: str
    layout: str
    sections: tuple[SectionSpec, ...]
    frame: str | None = None
    stylesheet: str | None = None
    origin: str = ""
    interactive: bool = False
    theme: str | None = None

    def views(self, workspace: Workspace) -> list[View]:
        """Every view some section of this template publishes, in the
        workspace's order."""
        specs = [s for s in self.sections if s.kind == "views"]
        return [
            view
            for view in workspace.views
            if is_supported(view) and any(spec.selects(view) for spec in specs)
        ]

    def kinds(self) -> tuple[str, ...]:
        """Its section kinds, each once, in order."""
        return tuple(dict.fromkeys(section.kind for section in self.sections))

    def has(self, kind: str) -> bool:
        """Whether some section is of ``kind``."""
        return any(section.kind == kind for section in self.sections)


def _bundled() -> Traversable:
    return importlib.resources.files("c4studio.publish") / "templates"


def bundled_names() -> list[str]:
    """The names of the templates c4studio ships, sorted."""
    return sorted(
        entry.name
        for entry in _bundled().iterdir()
        if entry.is_dir() and entry.joinpath(TEMPLATE_FILE).is_file()
    )


def load_bundled(name: str) -> Template:
    """The bundled template ``name``.

    Raises:
        TemplateError: There is none by that name.
    """
    if name not in bundled_names():
        raise TemplateError(
            f'no template named "{name}" (bundled: {", ".join(bundled_names())})'
        )
    return load_template(_bundled() / name, name)


def load_template(folder: Traversable | Path, origin: str | None = None) -> Template:
    """Load and check the template in ``folder``.

    Raises:
        TemplateError: Something in it cannot be used as written.
    """
    origin = origin or str(folder)
    spec_file = folder.joinpath(TEMPLATE_FILE)
    if not spec_file.is_file():
        raise TemplateError(f"{origin}: no {TEMPLATE_FILE} in the template folder")
    where = f"{origin}/{TEMPLATE_FILE}"
    fields = Fields(where)
    data = fields.mapping(
        load_yaml(spec_file.read_text(encoding="utf-8"), where),
        "",
        allowed=("name", "layout", "sections", "interactive", "theme"),
        required=("name", "sections"),
    )
    name = fields.text(data["name"], "name")
    layout = fields.text(data.get("layout", "sidebar"), "layout")
    if layout not in LAYOUTS:
        raise fields.error(
            "layout", f'unknown layout "{layout}" (layouts: {", ".join(LAYOUTS)})'
        )
    entries = fields.sequence(data["sections"], "sections")
    if not entries:
        raise fields.error("sections", "must list at least one section")
    sections = tuple(
        _section(fields, entry, f"sections[{i}]") for i, entry in enumerate(entries)
    )
    front = [i for i, s in enumerate(sections) if s.kind in FRONT_PAGE_KINDS]
    if len(front) > 1 and any(sections[i].kind == "dashboard" for i in front):
        raise fields.error(
            f"sections[{front[1]}].kind",
            "a site has one front page: one overview or one dashboard section",
        )
    interactive = (
        fields.boolean(data["interactive"], "interactive")
        if "interactive" in data
        else False
    )

    frame = _optional_text(folder, FRAME_FILE)
    if frame is not None:
        _check_frame(frame, f"{origin}/{FRAME_FILE}", interactive=interactive)
    return Template(
        name=name,
        layout=layout,
        sections=sections,
        frame=frame,
        stylesheet=_optional_text(folder, STYLESHEET_FILE),
        origin=origin,
        interactive=interactive,
        theme=fields.text(data["theme"], "theme") if "theme" in data else None,
    )


def _section(fields: Fields, entry: object, place: str) -> SectionSpec:
    every_key = tuple(dict.fromkeys(k for keys in KIND_KEYS.values() for k in keys))
    data = fields.mapping(
        entry, place, allowed=("title", "kind", *every_key), required=("title", "kind")
    )
    title = fields.text(data["title"], f"{place}.title")
    kind = fields.text(data["kind"], f"{place}.kind")
    if kind not in KINDS:
        raise fields.error(
            f"{place}.kind", f'unknown kind "{kind}" (kinds: {", ".join(KINDS)})'
        )
    for key in every_key:
        if key in data and key not in KIND_KEYS.get(kind, ()):
            takers = [k for k, keys in KIND_KEYS.items() if key in keys]
            raise fields.error(
                f"{place}.{key}",
                "only a views section selects"
                if key == "select"
                else f"only a {_either(takers)} section has {key}",
            )
    where = f"{fields.origin}: {place}"
    spec = SectionSpec(title=title, kind=kind, where=where)
    if kind in SOURCED_KINDS:
        if "source" not in data:
            raise fields.error(f"{place}.source", f"a {kind} section needs a source")
        spec = replace(spec, source=fields.text(data["source"], f"{place}.source"))
    if "optional" in data:
        spec = replace(
            spec, optional=fields.boolean(data["optional"], f"{place}.optional")
        )
    if "level" in data:
        level = fields.text(data["level"], f"{place}.level")
        if level not in DATA_FLOW_LEVELS:
            raise fields.error(
                f"{place}.level",
                f'unknown level "{level}" (levels: {", ".join(DATA_FLOW_LEVELS)})',
            )
        spec = replace(spec, level=level)
    if "glossary" in data:
        spec = replace(
            spec, glossary=fields.text(data["glossary"], f"{place}.glossary")
        )
    if "select" not in data:
        return spec
    select = fields.mapping(data["select"], f"{place}.select", allowed=("type", "key"))
    types: list[ViewType] = []
    if "type" in select:
        listed = isinstance(select["type"], list)
        for i, raw in enumerate(fields.texts(select["type"], f"{place}.select.type")):
            found = _TYPES.get(re.sub(r"[^a-z]", "", raw.lower()))
            if found is None:
                known = ", ".join(t.value for t in _TYPES.values())
                at = f"{place}.select.type" + (f"[{i}]" if listed else "")
                raise fields.error(at, f'unknown view type "{raw}" (types: {known})')
            types.append(found)
    keys = fields.texts(select["key"], f"{place}.select.key") if "key" in select else ()
    return replace(spec, types=tuple(types), keys=keys)


def _optional_text(folder: Traversable | Path, name: str) -> str | None:
    entry = folder.joinpath(name)
    return entry.read_text(encoding="utf-8") if entry.is_file() else None


def _check_frame(frame: str, origin: str, *, interactive: bool = False) -> None:
    """Refuse a frame that names a placeholder c4studio does not fill,
    that leaves out the page's content, or, for an interactive template,
    that has nowhere to put the viewer."""
    template = StringTemplate(frame)
    if not template.is_valid():
        raise TemplateError(
            f"{origin}: a stray $ (write $$ for a dollar sign, "
            f"placeholders: ${', $'.join(FRAME_PLACEHOLDERS)})"
        )
    for name in template.get_identifiers():
        if name not in FRAME_PLACEHOLDERS:
            raise TemplateError(
                f"{origin}: unknown placeholder ${name} "
                f"(placeholders: ${', $'.join(FRAME_PLACEHOLDERS)})"
            )
    if "content" not in template.get_identifiers():
        raise TemplateError(f"{origin}: has no $content, so no page would show")
    if interactive and "scripts" not in template.get_identifiers():
        raise TemplateError(
            f"{origin}: the template is interactive but the frame has no $scripts "
            "(put it just before </body>)"
        )


def resolve_template(
    choice: str | None, workspace: Workspace, source_dir: Path | None
) -> Template:
    """The template a publish run uses.

    Args:
        choice: ``--template``, a bundled name or a folder; ``None`` falls
            back to the workspace's ``c4studio.publish.template``, then to
            ``default``.
        workspace: The workspace being published.
        source_dir: The folder of the workspace's file, which a relative
            folder is resolved against; ``None`` means the current one.

    Raises:
        TemplateError: The choice names no template, or the template
            cannot be used.
    """
    origin = "--template"
    if choice is None:
        choice = workspace.properties.get(TEMPLATE_PROPERTY)
        origin = TEMPLATE_PROPERTY
    if choice is None or not choice.strip():
        return load_bundled("default")
    choice = choice.strip()
    base = source_dir or Path.cwd()
    folder = (base / choice).expanduser()
    if "/" in choice or "\\" in choice or folder.is_dir():
        if not folder.is_dir():
            raise TemplateError(f"{origin}: no template folder at {folder}")
        return load_template(folder)
    if choice in bundled_names():
        return load_bundled(choice)
    raise TemplateError(
        f'{origin}: no template named "{choice}" '
        f"(bundled: {', '.join(bundled_names())}; a folder needs a path)"
    )


def copy_template(name: str, destination: Path) -> list[Path]:
    """Write the bundled template ``name`` into ``destination``, to edit.

    The built-in frame and stylesheet are written too, so the copy has
    every file a template can hold.

    Returns:
        The files written.

    Raises:
        TemplateError: No such template, or ``destination`` is a folder
            that is not empty: copying must not overwrite anyone's work.
    """
    from c4studio.publish.layouts import builtin_frame, builtin_stylesheet

    template = load_bundled(name)
    if destination.exists() and any(destination.iterdir()):
        raise TemplateError(f"{destination} is not empty; copy into a new folder")
    source = _bundled() / name
    destination.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    files = {
        TEMPLATE_FILE: source.joinpath(TEMPLATE_FILE).read_text(encoding="utf-8"),
        FRAME_FILE: template.frame or builtin_frame(template.layout),
        STYLESHEET_FILE: template.stylesheet
        or builtin_stylesheet(template.layout, template.kinds()),
    }
    for file_name, text in files.items():
        target = destination / file_name
        target.write_text(text, encoding="utf-8")
        written.append(target)
    return written
