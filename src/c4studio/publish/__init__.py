"""A static site for the model (PP-188).

c4studio has a complete authoring loop — write, see, arrange, render,
commit — and no consumption loop: reading the model has meant installing
c4studio and opening a file. This is the other half. Every view as a
page, the `!docs` prose and the ADRs beside them, navigation between, and
nothing to install for whoever reads it.

**One page per view, not one page with a switcher.** The test is whether
a link survives being pasted into a ticket or a wiki: a page per view can
be linked to, bookmarked and diffed; a switcher makes every diagram the
same URL.

**Self-contained by construction.** Diagrams are inlined SVG, and the
renderer already embeds theme icons as `data:` URIs, so a published
folder has no external references at all — no CDN, no fonts, no network.
Open it from a file:// path on a locked-down laptop and it is the same
site.

**Built from sections** (PP-306): ``site.py`` holds the site model and
the facts every section shares, ``sections/`` one module per kind of
section, and ``layouts.py`` the frame pages are written in.

**Shaped by a template** (PP-307, ``template.py``): which sections, in
what order and under which titles, in which layout. The bundled
``default`` template is the site ``c4 publish`` has always written.
Plan: ``docs/publish-templates-plan.md``.
"""

from __future__ import annotations

import html
import importlib.resources
import shutil
from collections.abc import Callable, Sequence
from importlib.resources.abc import Traversable
from pathlib import Path

from c4studio.models import Workspace
from c4studio.publish.layouts import (
    MODEL_SCRIPT,
    builtin_stylesheet,
    render_page,
    theme_bridge,
)
from c4studio.publish.sections import Emit, Section, sections_for
from c4studio.publish.site import Page, Site
from c4studio.publish.sitedata import model_script, site_data
from c4studio.publish.template import Template, resolve_template
from c4studio.publish.theme import Theme, resolve_theme, theme_files
from c4studio.publish.yamlfile import TemplateError
from c4studio.render import Panel

__all__ = [
    "OutputFolderError",
    "Page",
    "Site",
    "Template",
    "TemplateError",
    "Theme",
    "publish",
]


class OutputFolderError(ValueError):
    """The output folder cannot be cleaned without losing other files."""


def _check_cleanable(out_dir: Path, *keep: Path | None) -> None:
    """Refuse to clean a folder that is, or holds, the project itself.

    Args:
        out_dir: The folder ``clean`` would replace.
        keep: Files and folders that must survive; ``None`` is skipped.

    Raises:
        OutputFolderError: ``out_dir`` is not a folder, or is or contains
            one of ``keep``.
    """
    target = out_dir.resolve()
    if target.exists() and not target.is_dir():
        raise OutputFolderError(f"{out_dir} is a file, not a folder")
    for path in keep:
        if path is not None and path.resolve().is_relative_to(target):
            raise OutputFolderError(
                f"refusing to clean {out_dir}: it holds {path.resolve()}, "
                "which would be deleted. Publish into a folder of its own"
            )


def publish(
    workspace: Workspace,
    out_dir: Path,
    *,
    layout_source: Path | None = None,
    perspective: str | None = None,
    clean: bool = False,
    template: Template | str | None = None,
    source_dir: Path | None = None,
    warn: Callable[[str], None] | None = None,
    theme: Theme | str | None = None,
    timeline: tuple[str, Sequence[Panel]] | None = None,
) -> list[Path]:
    """Write a self-contained site for ``workspace``.

    Args:
        workspace: The parsed workspace.
        out_dir: Directory to write into; created if absent.
        layout_source: Root source file whose layout sidecar to honour,
            so published diagrams match what was arranged. ``None``
            renders a fresh auto-layout.
        perspective: Draw every diagram with this perspective shown.
        clean: Replace ``out_dir``, removing what was in it. Off by
            default: publishing into a directory should not be a way to
            lose what is already in it. The new site is written beside
            the old one and takes its place only when complete, so a
            failed run leaves the old site alone.
        template: A loaded template, or a bundled name or folder as
            ``c4 publish --template`` takes. ``None`` uses the workspace's
            ``c4studio.publish.template``, else ``default``.
        source_dir: The workspace file's folder, which a template folder
            and the files a template reads are relative to. ``None``
            means the current folder.
        warn: Called with each thing worth fixing that need not stop the
            publish, such as a record naming no element; ``None`` drops
            them.
        theme: A loaded theme, or a bundled name or folder as
            ``c4 publish --theme`` takes. ``None`` uses the workspace's
            ``c4studio.publish.theme``, else the template's ``theme``,
            else none.
        timeline: A title, and drawings to show side by side on a page of
            that name after the first section of views (PP-386).

    Returns:
        Every file written, in the order it was written.

    Raises:
        RenderError: If Node is unavailable or a view fails to render —
            a site with a missing diagram is worse than no site.
        TemplateError: The template, its theme, or a file it reads,
            cannot be found or used. Raised before anything is written.
        OutputFolderError: ``clean`` was asked for on a folder that is,
            or contains, the workspace's folder or the current one.
    """
    if clean:
        _check_cleanable(out_dir, source_dir, layout_source, Path.cwd())
    if not isinstance(template, Template):
        template = resolve_template(template, workspace, source_dir)
    if not isinstance(theme, Theme):
        theme = resolve_theme(theme, workspace, template.theme, source_dir)
    site = Site.build(
        workspace,
        layout_source=layout_source,
        perspective=perspective,
        views=template.views(workspace),
        catalogue=template.has("catalogue"),
        source_dir=source_dir,
    )
    site.timeline = timeline
    sections = sections_for(template)
    # Read the project folder first: a mistake there must stop the run
    # before the output folder is touched.
    for _, section in sections:
        section.prepare(site)
    site.check_badges()
    # Every page carries the whole navigation, so plan it all first.
    for _, section in sections:
        site.pages.extend(section.plan(site))
    # What each section holds, for a dashboard: asked once all have planned.
    site.summaries = [
        summary for _, section in sections if (summary := section.summary(site))
    ]
    if warn is not None:
        for message in site.warnings:
            warn(message)

    if not (clean and out_dir.exists()):
        written = _write_site(site, template, theme, sections, out_dir)
        _warn_of_files(site, warn)
        return written

    target = out_dir.resolve()
    staging = target.with_name(f".{target.name}.c4studio-new")
    shutil.rmtree(staging, ignore_errors=True)
    try:
        written = _write_site(site, template, theme, sections, staging)
        shutil.rmtree(target)
        staging.rename(target)
    finally:
        shutil.rmtree(staging, ignore_errors=True)
    _warn_of_files(site, warn)
    return [out_dir / path.relative_to(staging) for path in written]


def _warn_of_files(site: Site, warn: Callable[[str], None] | None) -> None:
    """Report the images and links that lead nowhere, known once the pages are written."""
    if warn is not None:
        for message in site.files.problems:
            warn(message)


def _write_site(
    site: Site,
    template: Template,
    theme: Theme | None,
    sections: list[tuple[str, Section]],
    out_dir: Path,
) -> list[Path]:
    """Write every page and asset of a planned ``site`` into ``out_dir``."""
    workspace = site.workspace
    out_dir.mkdir(parents=True, exist_ok=True)

    written: list[Path] = []
    # Every page, with the section that wrote it, for the viewer's model.
    emitted: list[tuple[Page, str, str]] = []

    def write(relative: str, text: str) -> None:
        target = out_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        written.append(target)

    def emitter(tab: str, kind: str) -> Emit:
        def emit(page: Page, body: str, *, title: str | None = None) -> None:
            # A view two sections select is listed under both, written once.
            if out_dir / page.path in written:
                return
            emitted.append((page, tab, kind))
            write(
                page.path,
                render_page(
                    layout=template.layout,
                    frame=template.frame,
                    title=title or page.title,
                    body=body,
                    pages=site.pages,
                    current=page.path,
                    current_tab=tab,
                    workspace=workspace,
                    interactive=template.interactive,
                    theme=theme,
                ),
            )

        return emit

    write(
        "site.css",
        template.stylesheet or builtin_stylesheet(template.layout, template.kinds()),
    )
    if theme is not None:
        for relative, data in theme_files(theme, theme_bridge(template.layout)):
            target = out_dir / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            written.append(target)
    kinds = [spec.kind for spec in template.sections]
    for (tab, section), kind in zip(sections, kinds, strict=True):
        section.write(site, emitter(tab, kind))
    for source, relative in site.files.copies.items():
        target = out_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(source.read_bytes())
        written.append(target)
    if template.interactive:
        # The viewer and the model it reads (PP-313): files in the folder,
        # like everything else, so the site stays self-contained.
        described = [
            (tab, kind, section)
            for (tab, section), kind in zip(sections, kinds, strict=True)
        ]
        write(MODEL_SCRIPT, model_script(site_data(site, template, described, emitted)))
        written.extend(_copy_assets(out_dir))
    if site.pages and not (out_dir / "index.html").exists():
        # A site opens at index.html. A template without an overview
        # still gets one: a pointer to its first page (no script: a
        # meta refresh, and a link for anything that ignores it).
        first = html.escape(site.pages[0].path)
        write(
            "index.html",
            '<!DOCTYPE html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n'
            f'<meta http-equiv="refresh" content="0; url={first}">\n'
            f"<title>{html.escape(workspace.name or 'Workspace')}</title>\n"
            f'</head>\n<body>\n<p><a href="{first}">Open the site</a></p>\n'
            "</body>\n</html>\n",
        )
    return written


def _assets() -> Traversable:
    return importlib.resources.files("c4studio.publish") / "assets"


def _copy_assets(out_dir: Path) -> list[Path]:
    """Copy c4studio's viewer and what it needs (``publish/assets/``)
    into ``out_dir/assets/``, byte for byte."""
    copied: list[Path] = []

    def copy(folder: Traversable, relative: str) -> None:
        for entry in sorted(folder.iterdir(), key=lambda e: e.name):
            if entry.name.startswith((".", "_")):
                continue  # __init__.py, __pycache__, editor litter
            if entry.is_dir():
                copy(entry, f"{relative}{entry.name}/")
                continue
            target = out_dir / relative / entry.name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(entry.read_bytes())
            copied.append(target)

    root = _assets()
    if root.is_dir():
        copy(root, "assets/")
    return copied
