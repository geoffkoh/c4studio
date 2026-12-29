"""Sets of views shown side by side (PP-385).

``"c4studio.panels.Migration" "Today, Interim, Target"``, among the
workspace's properties or the ``views`` block's, names a set: its views,
by key, in the order they are shown.
"""

from __future__ import annotations

from dataclasses import dataclass

from c4studio.graph.react_flow import is_supported
from c4studio.models import View, Workspace

PANELS_PREFIX = "c4studio.panels."


@dataclass(frozen=True)
class PanelSet:
    """Views to show side by side, with a heading each.

    Attributes:
        name: What the set is called.
        views: The views it shows, in order.
        unknown: The keys it lists that are no view, or none that can be
            drawn.
    """

    name: str
    views: tuple[View, ...]
    unknown: tuple[str, ...] = ()


def panel_set(workspace: Workspace, name: str, keys: str) -> PanelSet:
    """The set of the views in ``keys``, separated by commas."""
    drawable = {view.key: view for view in workspace.views if is_supported(view)}
    wanted = list(dict.fromkeys(k for k in map(str.strip, keys.split(",")) if k))
    return PanelSet(
        name,
        tuple(drawable[key] for key in wanted if key in drawable),
        tuple(key for key in wanted if key not in drawable),
    )


def panel_sets(workspace: Workspace) -> list[PanelSet]:
    """Every set the workspace names, the ``views`` block's winning."""
    properties = {
        **workspace.properties,
        **workspace.views.configuration.properties,
    }
    return [
        panel_set(workspace, name, value)
        for key, value in properties.items()
        if key.startswith(PANELS_PREFIX) and (name := key[len(PANELS_PREFIX) :].strip())
    ]
