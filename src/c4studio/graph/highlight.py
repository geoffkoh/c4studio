"""Highlighting part of a view (``c4studio.highlight``, PP-413).

What the terms name keeps its look; everything else in the view is marked
:data:`MUTED`, which the Studio and the SVG renderer both draw as they draw
what an impact or a perspective leaves out. Decided here, once, so the two
cannot disagree.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any

from c4studio.models import DeploymentNode, Workspace

#: Set on the nodes and lines a highlight leaves out.
MUTED = "muted"

#: The key's row for them, in the grey an impact's has.
_ROW = {
    "kind": "element",
    "label": "Not highlighted",
    "colour": "#d7dce1",
    "shape": "RoundedBox",
    "border": "",
}


def _instances(nodes: Iterable[DeploymentNode]) -> dict[str, str]:
    """The element each instance is of, by the instance's id."""
    found: dict[str, str] = {}
    for node in nodes:
        found.update({i.id: i.container_id for i in node.container_instances})
        found.update(
            {i.id: i.software_system_id for i in node.software_system_instances}
        )
        found.update(_instances(node.children))
    return found


def _node_matches(term: str, node: Mapping[str, Any], element: str) -> bool:
    data = node["data"]
    kind, _, name = (part.strip() for part in term.partition(":"))
    if kind == "tag" and name:
        return name in data.get("tags", [])
    if kind == "group" and name:
        path = data.get("groupPath")
        return path is not None and name in (path, data.get("label"))
    return "groupPath" not in data and term in (node["id"], element, data.get("label"))


def _edge_matches(term: str, edge: Mapping[str, Any]) -> bool:
    kind, _, name = (part.strip() for part in term.partition(":"))
    return kind == "tag" and bool(name) and name in edge["data"].get("tags", [])


def unmatched(
    workspace: Workspace, data: Mapping[str, Any], terms: Iterable[str]
) -> list[str]:
    """The terms that name nothing in the view ``data`` draws."""
    of = _instances(workspace.model.deployment_nodes)
    return [
        term
        for term in terms
        if not any(_node_matches(term, n, of.get(n["id"], "")) for n in data["nodes"])
        and not any(_edge_matches(term, e) for e in data["edges"])
    ]


def highlight(workspace: Workspace, data: dict[str, Any], terms: list[str]) -> None:
    """Mark what ``terms`` leave out of the view, in place.

    A boundary that is named keeps all it holds. A line is kept when its own
    tag is named, with the boxes at its ends, or when both its ends are.
    Other boundaries fade with the rest, as they do under an impact. Terms
    that name nothing in this view leave it as it is, rather than fading all
    of it.
    """
    for item in (*data["nodes"], *data["edges"]):
        item["data"].pop(MUTED, None)
    of = _instances(workspace.model.deployment_nodes)
    lit: set[str] = set()
    # A boundary comes before what it holds.
    for node in data["nodes"]:
        named = any(_node_matches(t, node, of.get(node["id"], "")) for t in terms)
        if named or node.get("parentId") in lit:
            lit.add(node["id"])
    lines = [
        edge
        for edge in data["edges"]
        if any(_edge_matches(term, edge) for term in terms)
        or (edge["source"] in lit and edge["target"] in lit)
    ]
    kept = lit | {end for line in lines for end in (line["source"], line["target"])}
    if not kept:
        return
    kept_lines = {id(line) for line in lines}
    faded = [node for node in data["nodes"] if node["id"] not in kept]
    faded += [edge for edge in data["edges"] if id(edge) not in kept_lines]
    for item in faded:
        item["data"][MUTED] = True
    if faded:
        data["legend"] = [*data.get("legend", []), dict(_ROW)]
