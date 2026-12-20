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
import shutil
from collections.abc import Callable
from pathlib import Path

from c4studio.models import Workspace
from c4studio.publish.layouts import builtin_stylesheet, render_page
from c4studio.publish.sections import Emit, sections_for
from c4studio.publish.site import Page, Site
from c4studio.publish.template import Template, resolve_template
from c4studio.publish.yamlfile import TemplateError

__all__ = ["Page", "Site", "Template", "TemplateError", "publish"]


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
) -> list[Path]:
    """Write a self-contained site for ``workspace``.

    Args:
        workspace: The parsed workspace.
        out_dir: Directory to write into; created if absent.
        layout_source: Root source file whose layout sidecar to honour,
            so published diagrams match what was arranged. ``None``
            renders a fresh auto-layout.
        perspective: Draw every diagram with this perspective shown.
        clean: Remove ``out_dir`` first. Off by default: publishing into
            a directory should not be a way to lose what is already in
            it.
        template: A loaded template, or a bundled name or folder as
            ``c4 publish --template`` takes. ``None`` uses the workspace's
            ``c4studio.publish.template``, else ``default``.
        source_dir: The workspace file's folder, which a template folder
            and the files a template reads are relative to. ``None``
            means the current folder.
        warn: Called with each thing worth fixing that need not stop the
            publish, such as a record naming no element; ``None`` drops
            them.

    Returns:
        Every file written, in the order it was written.

    Raises:
        RenderError: If Node is unavailable or a view fails to render —
            a site with a missing diagram is worse than no site.
        TemplateError: The template, or a file it reads, cannot be found
            or used. Raised before anything is written.
    """
    if not isinstance(template, Template):
        template = resolve_template(template, workspace, source_dir)
    site = Site.build(
        workspace,
        layout_source=layout_source,
        perspective=perspective,
        views=template.views(workspace),
        catalogue=template.has("catalogue"),
        source_dir=source_dir,
    )
    sections = sections_for(template)
    # Read the project folder first: a mistake there must stop the run
    # before the output folder is touched.
    for _, section in sections:
        section.prepare(site)
    # Every page carries the whole navigation, so plan it all first.
    for _, section in sections:
        site.pages.extend(section.plan(site))
    if warn is not None:
        for message in site.warnings:
            warn(message)

    if clean and out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    written: list[Path] = []

    def write(relative: str, text: str) -> None:
        target = out_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        written.append(target)

    def emitter(tab: str) -> Emit:
        def emit(page: Page, body: str, *, title: str | None = None) -> None:
            # A view two sections select is listed under both, written once.
            if out_dir / page.path in written:
                return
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
                ),
            )

        return emit

    write(
        "site.css",
        template.stylesheet or builtin_stylesheet(template.layout, template.kinds()),
    )
    for tab, section in sections:
        section.write(site, emitter(tab))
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
