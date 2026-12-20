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
section, and ``layouts.py`` the frame pages are written in. The site
``c4 publish`` writes is ``sections.default_sections`` in the sidebar
layout. Plan: ``docs/publish-templates-plan.md``.
"""

from __future__ import annotations

import shutil
from pathlib import Path

from c4studio.models import Workspace
from c4studio.publish.layouts import STYLESHEET, sidebar_page
from c4studio.publish.sections import default_sections
from c4studio.publish.site import Page, Site

__all__ = ["Page", "Site", "publish"]


def publish(
    workspace: Workspace,
    out_dir: Path,
    *,
    layout_source: Path | None = None,
    perspective: str | None = None,
    clean: bool = False,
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

    Returns:
        Every file written, in the order it was written.

    Raises:
        RenderError: If Node is unavailable or a view fails to render —
            a site with a missing diagram is worse than no site.
    """
    if clean and out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    site = Site.build(workspace, layout_source=layout_source, perspective=perspective)
    sections = default_sections()
    # Every page carries the whole navigation, so plan it all first.
    for section in sections:
        site.pages.extend(section.plan(site))

    written: list[Path] = []

    def write(relative: str, text: str) -> None:
        target = out_dir / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        written.append(target)

    def emit(page: Page, body: str, *, title: str | None = None) -> None:
        write(
            page.path,
            sidebar_page(
                title=title or page.title,
                body=body,
                pages=site.pages,
                current=page.path,
                workspace=workspace,
            ),
        )

    write("site.css", STYLESHEET)
    for section in sections:
        section.write(site, emit)
    return written
