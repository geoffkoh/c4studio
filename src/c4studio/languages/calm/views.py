"""The views a CALM architecture gets (PP-288).

A CALM document has no views of its own, so c4studio creates the standard
C4 set from the model:

* the system landscape;
* a system context view per system, unless there is only one, when the
  landscape already is that view;
* a container view per system that has containers;
* a component view per container with at least two components;
* a deployment view, when anything is ``deployed-in`` anything;
* a dynamic view per flow.

What each view shows is left to the same rules as a DSL view with
``include *``. Keys are made from CALM ids but limited to
``[A-Za-z0-9_-]``: a key names a file (``c4 render`` writes ``<key>.svg``)
and a URL path, so an id such as ``../x`` must not become one. Keys are
stable as long as the ids are, which is what keeps a saved layout attached
to its view across edits.

An architecture can switch families off with :data:`VIEWS_KEY` in its
top-level metadata (PP-292), since a CALM document is read-only in the
Studio and its views cannot be deleted there: a list of the families to
create, from :data:`VIEW_FAMILIES`.
"""

from __future__ import annotations

import re
from pathlib import Path

from c4studio.diagnostics import Diagnostic, Severity
from c4studio.languages.calm.document import CalmDocument
from c4studio.languages.calm.locator import Locator, dotted
from c4studio.languages.calm.project import IMPLICIT_SYSTEM_ID, Projection
from c4studio.models import (
    Location,
    RelationshipView,
    View,
    ViewType,
    Workspace,
)

_UNSAFE = re.compile(r"[^A-Za-z0-9_-]+")

#: The architecture metadata key listing the view families to create.
VIEWS_KEY = "c4studio.calm.viewFamilies"
#: Every family of created view, in the order they are made.
VIEW_FAMILIES = (
    "landscape",
    "context",
    "containers",
    "components",
    "deployment",
    "flows",
)


def slug(text: str) -> str:
    """``text`` reduced to ``[A-Za-z0-9_-]``, never empty."""
    return _UNSAFE.sub("-", text).strip("-") or "view"


class _Keys:
    """Hands out unique keys, the same ones for the same document."""

    def __init__(self) -> None:
        self.taken: set[str] = set()

    def __call__(self, base: str) -> str:
        key, n = slug(base), 2
        while key in self.taken:
            key, n = f"{slug(base)}-{n}", n + 1
        self.taken.add(key)
        return key


def add_views(
    projection: Projection,
    document: CalmDocument,
    *,
    path: Path | None = None,
    locator: Locator | None = None,
    families: frozenset[str] = frozenset(VIEW_FAMILIES),
) -> None:
    """Add the created views to ``projection.workspace``.

    Args:
        projection: The projected architecture; its workspace gains views.
        document: The CALM document, for its flows.
        path: The file, for diagnostics.
        locator: Lines for diagnostics.
        families: The view families to create (:data:`VIEW_FAMILIES`).
    """
    workspace = projection.workspace
    views = workspace.views
    keys = _Keys()
    systems = [
        s for s in workspace.software_systems if s.location is not Location.EXTERNAL
    ]
    if "landscape" in families and (workspace.people or workspace.software_systems):
        views.system_landscape_views.append(
            View(
                type=ViewType.SYSTEM_LANDSCAPE,
                key=keys("landscape"),
                title="System Landscape",
                include_all=True,
            )
        )
    if "context" in families and len(workspace.software_systems) > 1:
        for system in systems:
            views.system_context_views.append(
                View(
                    type=ViewType.SYSTEM_CONTEXT,
                    key=keys(f"context-{_short(system.id)}"),
                    element_id=system.id,
                    title=f"{system.name} - System Context",
                    include_all=True,
                )
            )
    for system in systems if "containers" in families else []:
        if system.containers:
            views.container_views.append(
                View(
                    type=ViewType.CONTAINER,
                    key=keys(f"containers-{_short(system.id)}"),
                    element_id=system.id,
                    title=f"{system.name} - Containers",
                    include_all=True,
                )
            )
    for system in systems if "components" in families else []:
        for container in system.containers:
            if len(container.components) >= 2:
                views.component_views.append(
                    View(
                        type=ViewType.COMPONENT,
                        key=keys(f"components-{container.id}"),
                        element_id=container.id,
                        container_id=container.id,
                        title=f"{container.name} - Components",
                        include_all=True,
                    )
                )
    if "deployment" in families and projection.environment is not None:
        views.deployment_views.append(
            View(
                type=ViewType.DEPLOYMENT,
                key=keys("deployment"),
                title=f"Deployment - {projection.environment}",
                environment=projection.environment,
                include_all=True,
            )
        )
    if "flows" in families:
        _flow_views(projection, document, keys, path, locator)


def _short(system_id: str) -> str:
    return "architecture" if system_id == IMPLICIT_SYSTEM_ID else system_id


def _flow_views(
    projection: Projection,
    document: CalmDocument,
    keys: _Keys,
    path: Path | None,
    locator: Locator | None,
) -> None:
    workspace = projection.workspace
    relationships = {r.unique_id: r for r in document.relationships}
    model = {r.id: r for r in workspace.relationships if r.id}
    static = {p.id for p in workspace.people}
    for system in workspace.software_systems:
        static.add(system.id)
        for container in system.containers:
            static.add(container.id)
            static.update(c.id for c in container.components)
    for flow in document.flows:
        view = View(
            type=ViewType.DYNAMIC,
            key=keys(f"flow-{flow.unique_id.removeprefix('flow-')}"),
            title=flow.name,
            description=flow.description,
        )
        for cid in flow.controls:
            view.properties[f"calm.control.{cid}"] = "true"
        for i, step in enumerate(flow.transitions):
            place = ("flows", flow.index, "transitions", i)
            calm = relationships[step.relationship_id]
            ids = projection.relationship_ids.get(step.relationship_id, [])
            on_static = all(
                model[r].source_id in static and model[r].destination_id in static
                for r in ids
            )
            if calm.kind not in ("connects", "interacts") or not ids or not on_static:
                if calm.kind not in ("connects", "interacts"):
                    why = f"a {calm.kind} relationship is structure, not a step"
                elif not ids:
                    why = "its relationship is not drawn"
                else:
                    why = "it involves a network, which is drawn only on the deployment view"
                _report(workspace, path, locator, place, f"step left out: {why}")
                continue
            for rid in ids:
                rel = model[rid]
                if step.direction == "destination-to-source":
                    view.relationship_views.append(
                        RelationshipView(
                            id=f"{rel.destination_id}__{rel.source_id}",
                            order=str(step.sequence_number),
                            description=step.description,
                            response=True,
                        )
                    )
                else:
                    view.relationship_views.append(
                        RelationshipView(
                            id=rid,
                            order=str(step.sequence_number),
                            description=step.description,
                        )
                    )
        workspace.views.dynamic_views.append(view)


def _report(
    workspace: Workspace,
    path: Path | None,
    locator: Locator | None,
    place: tuple[str | int, ...],
    message: str,
) -> None:
    found = locator.nearest(place) if locator is not None else None
    line, column = found if found is not None else (None, None)
    diagnostic = Diagnostic(
        message=f"{dotted(place)}: {message}",
        severity=Severity.WARNING,
        path=path,
        line=line,
        column=column,
        code="calm:flow-step",
    )
    workspace.diagnostics.append(diagnostic)
    workspace.parse_warnings.append(str(diagnostic))
