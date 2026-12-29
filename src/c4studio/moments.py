"""A timeline's moments, loaded and ready to draw (PP-386)."""

from __future__ import annotations

from c4studio.graph.react_flow import is_supported
from c4studio.languages.base import Timeline
from c4studio.models import View, Workspace
from c4studio.render import Panel
from c4studio.sources import WorkspaceLoadError, load_workspace


def moment_panels(
    timeline: Timeline,
    *,
    view_key: str | None = None,
    only: list[str] | None = None,
    use_layouts: bool = True,
) -> list[Panel]:
    """One panel a moment, headed by the moment's name and date.

    Args:
        timeline: The timeline.
        view_key: The view to draw of every moment; else the one the
            timeline asks for, else each architecture's first. A moment
            without that view has no panel: what the view is about did not
            exist then.
        only: The moments to draw, by key, in this order; all by default.
        use_layouts: Whether each architecture's saved layout is used.

    Raises:
        WorkspaceLoadError: An architecture cannot be loaded, ``only``
            names no moment, or no moment has the view.
    """
    by_key = {moment.key: moment for moment in timeline.moments}
    unknown = [key for key in only or () if key not in by_key]
    if unknown:
        raise WorkspaceLoadError(
            f"No moment named {', '.join(unknown)}. Available: {', '.join(by_key)}"
        )
    wanted = view_key or timeline.view
    panels: list[Panel] = []
    offered: dict[str, None] = {}
    for key in only or by_key:
        moment = by_key[key]
        workspace = load_workspace(moment.path)
        views = [view for view in workspace.views if is_supported(view)]
        offered.update(dict.fromkeys(view.key for view in views))
        view = _chosen(workspace, views, wanted)
        if view is None:
            continue
        since = f" ({moment.since})" if moment.since else ""
        panels.append(
            Panel(
                workspace,
                view,
                f"{moment.name}{since}",
                moment.path if use_layouts else None,
            )
        )
    if not panels:
        raise WorkspaceLoadError(
            f"No moment has a view {wanted!r}. Available: {', '.join(offered)}"
        )
    return panels


def _chosen(workspace: Workspace, views: list[View], wanted: str) -> View | None:
    if wanted:
        return next((view for view in views if view.key == wanted), None)
    return views[0] if views else None
