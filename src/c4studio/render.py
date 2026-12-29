"""Headless SVG rendering of a view, via the bundled diagram renderer.

Layout and painting live in TypeScript (`packages/diagram-core`) because
that is where the web app's layout already lives; duplicating it in Python
would mean two implementations drifting apart, which is the mistake PP-88
existed to undo. The build bundles that code into a single dependency-free
ES module shipped inside this package, so rendering needs a ``node``
binary and nothing else — no npm install, no browser, no server.

``node`` is therefore required for :func:`render_view` **only**. Parsing,
Mermaid generation, JSON export and the web app are untouched by it, and a
missing binary is reported as an actionable error rather than a traceback.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from c4studio import layout_sidecar
from c4studio.graph.react_flow import react_flow_graph
from c4studio.graph.titles import shown_title
from c4studio.graph.view_graph import apply_positions, apply_sizes
from c4studio.icons.images import inline_icons
from c4studio.models import View, Workspace

#: Environment variable pointing at a specific ``node`` binary, for
#: installations where it is not on ``PATH`` (nvm, conda, CI images).
NODE_ENV_VAR = "C4STUDIO_NODE"

#: The pre-rename spelling. Still honoured because this variable typically
#: lives in CI configuration that outlives a package rename.
LEGACY_NODE_ENV_VAR = "PYSTRUCTURIZR_NODE"

#: How long a single diagram may take before we give up on it.
RENDER_TIMEOUT_SECONDS = 60


class RenderError(Exception):
    """Raised when a diagram cannot be rendered."""


def renderer_script() -> Path:
    """Path to the bundled renderer shipped inside this package."""
    return Path(__file__).resolve().parent / "renderer" / "diagram-render.mjs"


def node_executable() -> str:
    """Locate ``node``, preferring an explicitly configured binary.

    Raises:
        RenderError: If no usable ``node`` can be found, with instructions.
    """
    configured = os.environ.get(NODE_ENV_VAR) or os.environ.get(LEGACY_NODE_ENV_VAR)
    if configured:
        if Path(configured).exists():
            return configured
        raise RenderError(
            f"{NODE_ENV_VAR} points at {configured}, which does not exist."
        )
    found = shutil.which("node")
    if found:
        return found
    raise RenderError(
        "rendering needs Node.js, which was not found on PATH. Install "
        "Node 18 or newer, or set "
        f"{NODE_ENV_VAR} to a node binary. Every other command "
        "(generate, export, check, webapp) works without it."
    )


def _payload_with_layout(
    workspace: Workspace, view: View, layout_source: Path | None
) -> dict[str, Any]:
    """Build the graph payload, applying the layout sidecar when asked.

    The same sections the web app applies, read through the same module
    (:mod:`c4studio.layout_sidecar`) — a rendered diagram that disagreed
    with the one on screen would be worse than one that was never
    arranged at all.

    Args:
        workspace: The workspace being rendered.
        view: The view to render.
        layout_source: Root source file whose sidecar to honour, or
            ``None`` for a fresh auto-layout.

    Returns:
        The React Flow payload the renderer consumes.
    """
    if layout_source is None:
        return react_flow_graph(workspace, view)

    positions = layout_sidecar.read_positions(layout_source).get(view.key, {})
    apply_positions(view, {eid: (g[0], g[1]) for eid, g in positions.items()})
    apply_sizes(
        view, {eid: (g[2], g[3]) for eid, g in positions.items() if len(g) == 4}
    )

    expanded = layout_sidecar.read_ids(layout_source, "expanded").get(view.key)
    collapsed = layout_sidecar.read_ids(layout_source, "collapsed").get(view.key)
    payload = react_flow_graph(
        workspace,
        view,
        set(expanded) if expanded else None,
        set(collapsed) if collapsed else None,
    )

    layout_sidecar.attach_waypoints(
        payload, layout_sidecar.read_waypoints(layout_source).get(view.key, {})
    )
    layout_sidecar.attach_routing(
        payload, layout_sidecar.read_routing(layout_source).get(view.key, {})
    )
    layout_sidecar.attach_sides(
        payload, layout_sidecar.read_sides(layout_source).get(view.key, {})
    )
    layout_sidecar.attach_labels(
        payload, layout_sidecar.read_labels(layout_source).get(view.key, {})
    )
    line_style = layout_sidecar.read_line_styles(layout_source).get(view.key)
    if line_style is not None:
        payload["lineStyle"] = line_style
    chrome = layout_sidecar.read_chrome(layout_source).get(view.key)
    if chrome:
        # The renderer places title and legend itself unless told where
        # they were dragged to.
        payload["chrome"] = {name: [int(x), int(y)] for name, (x, y) in chrome.items()}
    return payload


def render_view(
    workspace: Workspace,
    view: View,
    *,
    padding: int = 24,
    title: str | None = None,
    show_title: bool = True,
    show_legend: bool = True,
    perspective: str | None = None,
    layout_source: Path | None = None,
    layout_engine: str | None = None,
    links: Mapping[str, str] | None = None,
) -> str:
    """Render ``view`` as a standalone SVG document.

    The graph payload is exactly what the web app's API serves, so the
    rendered positions come from the same layout code the browser runs —
    including any layout the user has saved for this view.

    Theme icons are fetched once each and embedded as ``data:`` URIs, so
    the result carries no external references; an icon that cannot be
    fetched is dropped and its element renders without one.

    Args:
        workspace: The workspace the view belongs to.
        view: The view to render.
        padding: Blank margin around the diagram bounds, in pixels.
        title: ``<title>`` for the document; defaults to the view's title.
        show_title: Draw the title as a heading above the diagram. The
            document ``<title>`` is written either way — it is metadata,
            not ink.
        show_legend: Draw the legend of styles used, when the view has any.
        layout_source: The workspace's root source file, when the layout
            sidecar beside it should be honoured — the arrangement made in
            the Studio: positions, boundary sizes, waypoints, label
            offsets, expanded/collapsed groups and moved chrome. ``None``
            renders a fresh auto-layout, which is what makes the output
            reproducible on a machine that has no sidecar (PP-180).
        perspective: Show one perspective — fade what does not carry it,
            badge what does, and list its values in the legend. The name
            is not validated here; one nothing carries fades the diagram
            whole, which is the honest answer to "does anything here have
            it?" and what the viewer's picker does too.
        layout_engine: ``dagre`` or ``elk``, overriding the
            ``c4studio.layout.engine`` property for this render. Like the
            property it only places what has no stored position, so with a
            saved arrangement it changes nothing unless ``layout_source``
            is ``None``.
        links: Element id → URL. A box drawn for one of these ids is
            wrapped in a link to it (a boundary, only its label), which is
            how ``c4 publish`` makes a diagram something to click through
            (PP-304). Ids not drawn are ignored.

    Returns:
        A complete SVG document.

    Raises:
        RenderError: If Node is unavailable, the bundled renderer is
            missing, or the renderer fails.
    """
    payload = _prepared(workspace, view, layout_source, layout_engine, links)
    caption = title if title is not None else (shown_title(workspace, view) or view.key)
    options = _options(padding, caption, show_title, show_legend, perspective)
    return _run(payload, options, view.key)


@dataclass(frozen=True)
class Panel:
    """One view to draw beside others.

    Attributes:
        workspace: The workspace the view belongs to.
        view: The view.
        title: Its heading; the view's own title when empty.
        layout_source: As :func:`render_view`'s.
    """

    workspace: Workspace
    view: View
    title: str = ""
    layout_source: Path | None = None

    @property
    def heading(self) -> str:
        return self.title or shown_title(self.workspace, self.view) or self.view.key


def render_panels(
    panels: Sequence[Panel],
    *,
    padding: int = 24,
    title: str | None = None,
    show_title: bool = True,
    show_legend: bool = True,
    perspective: str | None = None,
    layout_engine: str | None = None,
) -> str:
    """Render ``panels`` side by side as one SVG, a heading over each (PP-385).

    Each panel is the view as :func:`render_view` draws it, its own legend
    included, and the arguments mean what they mean there. ``title`` is the
    document's; each panel has its own heading.

    Raises:
        RenderError: As :func:`render_view`.
    """
    drawn = [
        {
            "title": panel.heading,
            "payload": _prepared(
                panel.workspace, panel.view, panel.layout_source, layout_engine, None
            ),
        }
        for panel in panels
    ]
    options = _options(padding, title, show_title, show_legend, perspective)
    return _run({"panels": drawn}, options, ", ".join(p.heading for p in panels))


def _prepared(
    workspace: Workspace,
    view: View,
    layout_source: Path | None,
    layout_engine: str | None,
    links: Mapping[str, str] | None,
) -> dict[str, Any]:
    """``view``'s payload, ready for the renderer."""
    payload = _payload_with_layout(workspace, view, layout_source)
    if layout_engine is not None:
        payload["layoutEngine"] = layout_engine
    # Theme icons are remote URLs; embedding them here keeps the rendered
    # file self-contained and keeps the Node side off the network.
    inline_icons(payload)
    if links:
        for node in payload["nodes"]:
            href = links.get(node["id"])
            if href:
                node["data"]["href"] = href
    return payload


def _options(
    padding: int,
    title: str | None,
    show_title: bool,
    show_legend: bool,
    perspective: str | None,
) -> list[str]:
    """The renderer's command-line options."""
    options = ["--padding", str(padding)]
    if title:
        options += ["--title", title]
    if not show_title:
        options.append("--no-title")
    if not show_legend:
        options.append("--no-legend")
    if perspective:
        options += ["--perspective", perspective]
    return options


def _run(payload: dict[str, Any], options: list[str], name: str) -> str:
    """Draw ``payload`` with the bundled renderer; ``name`` is for errors."""
    script = renderer_script()
    if not script.exists():
        raise RenderError(
            f"the bundled renderer is missing ({script}). A source checkout "
            "needs `npm install && npm run build` at the repository root."
        )
    command = [node_executable(), str(script), *options]

    try:
        result = subprocess.run(
            command,
            input=json.dumps(payload),
            capture_output=True,
            text=True,
            # UTF-8, not the locale's codepage: on Windows that is
            # cp1252, which garbles every non-ASCII name (PP-334).
            encoding="utf-8",
            errors="replace",
            timeout=RENDER_TIMEOUT_SECONDS,
            # Explicitly not `check=True`. The return code is checked below,
            # which turns a failure into a RenderError carrying the
            # renderer's stderr; `check=True` would raise
            # CalledProcessError first and lose that.
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise RenderError(
            f"rendering {name} timed out after {RENDER_TIMEOUT_SECONDS}s"
        ) from exc
    except OSError as exc:
        raise RenderError(f"could not run the renderer: {exc}") from exc

    if result.returncode != 0:
        detail = result.stderr.strip() or f"exit code {result.returncode}"
        raise RenderError(f"rendering {name} failed: {detail}")
    return result.stdout
