"""Capability highlight diagrams: what realises a capability, in context
(PP-316).

A capability page draws the elements that realise it, the relationships
between them, and one step of context: whatever they use or are used by.
The realisers are drawn as the model draws them and the context is
faded, so the diagram says which boxes the capability *is* without a
script; an interactive site's viewer adds its capability lens on top.

Built as the data diagrams are (``dataflow.derived_view``): a view in
memory over a copy of the workspace whose relationships are exactly the
lines to draw. An end inside a realiser is drawn as that realiser, and a
context element is drawn at the level C4 would show it beside the
realiser: the outermost element containing it that does not also contain
the realiser, so a container of the same system is drawn as a container
and one of another system as that system. A capability realised by more
than ``MAX_BOXES`` boxes, such as a level-1 capability across the estate,
is drawn a level up, each realiser as its software system, so the picture
stays one a reader can take in. Either way only the claiming elements'
own relationships are drawn, so a system drawn for one container does not
bring every line the system has. Groups are left out: a diagram of a
capability is not a picture of the model's groups, and a group boundary
holding some boxes and not the containers beside them would mislead. The
real workspace is never changed.
"""

from __future__ import annotations

import copy
from collections.abc import Iterable
from dataclasses import dataclass

from c4studio.lint_model import ModelIndex
from c4studio.models import View, Workspace, endpoint_group
from c4studio.models.views import ElementStyle, RelationshipStyle, Styles
from c4studio.publish.dataflow import Edge, derived_view, lift_to_outermost

#: The tag that fades a context element or line in the copy. Never in a
#: real model: the prefix is c4studio's, and it exists only in the copy.
CONTEXT_TAG = "c4studio:publish:context"

#: How opaque a faded box or line is, as Structurizr's ``opacity`` (a
#: percentage).
CONTEXT_OPACITY = 40

#: How many realising boxes a diagram draws before it draws each as its
#: software system instead.
MAX_BOXES = 6


@dataclass(frozen=True)
class Highlight:
    """A capability's diagram, ready to draw.

    Attributes:
        workspace: The copy to draw from.
        view: The view, in memory.
        realisers: The boxes that realise the capability, in model order.
        context: The faded boxes around them.
    """

    workspace: Workspace
    view: View
    realisers: tuple[str, ...]
    context: tuple[str, ...]


def _chain(index: ModelIndex, element_id: str) -> list[str]:
    """``element_id``'s ancestors, outermost first, then itself."""
    return [a.id for a in reversed(list(index.ancestors(element_id)))] + [element_id]


def _system(index: ModelIndex, element_id: str) -> str:
    """The software system ``element_id`` is in, or itself when it is in
    none (a person, a system, a deployment node)."""
    for candidate in _chain(index, element_id):
        element = index.by_id.get(candidate)
        if element is not None and element.kind == "softwareSystem":
            return candidate
    return element_id


def highlight_view(
    workspace: Workspace,
    index: ModelIndex,
    key: str,
    title: str,
    elements: Iterable[str],
) -> Highlight | None:
    """The diagram for a capability realised by ``elements``.

    Args:
        workspace: The real workspace.
        index: Its flattened model.
        key: What makes the view's key unique among in-memory views.
        title: The view's title.
        elements: The elements that claim the capability, or one under it.

    Returns:
        The diagram, or ``None`` when no element is known to the model.
    """
    known = [e for e in dict.fromkeys(elements) if e in index.by_id]
    if not known:
        return None
    # Only the claimants' own relationships are drawn: a system drawn for
    # one of its containers does not bring every line the system has.
    claimants = set(known)
    boxes = lift_to_outermost(index, known)
    realisers = list(dict.fromkeys(boxes[e] for e in known))
    if len(realisers) > MAX_BOXES:
        known = list(dict.fromkeys(_system(index, e) for e in known))
        boxes = lift_to_outermost(index, known)
        realisers = list(dict.fromkeys(boxes[e] for e in known))
    # Every element inside a realiser is drawn as it.
    drawn_as: dict[str, str] = {}
    for element in index.elements:
        for candidate in _chain(index, element.id)[::-1]:
            if candidate in boxes:
                drawn_as[element.id] = boxes[candidate]
                break
    holders = {a for r in realisers for a in _chain(index, r)[:-1]}

    def beside(realiser: str, other: str) -> str | None:
        """``other`` as drawn beside ``realiser``: the outermost element
        containing it below what the two share, skipping any that holds
        a realiser; ``None`` when ``other`` contains ``realiser``."""
        mine, theirs = _chain(index, realiser), _chain(index, other)
        shared = 0
        while shared < min(len(mine), len(theirs)) and mine[shared] == theirs[shared]:
            shared += 1
        if shared == len(theirs):
            return None
        for candidate in theirs[shared:]:
            if candidate not in holders:
                return candidate
        return other

    lines: dict[tuple[str, str], list[str]] = {}
    technologies: dict[tuple[str, str], list[str]] = {}
    context: list[str] = []
    for relationship in index.relationships:
        source, target = relationship.source_id, relationship.destination_id
        if relationship.derived or endpoint_group(source) or endpoint_group(target):
            continue
        if not any(
            claimants.intersection(_chain(index, end)) for end in (source, target)
        ):
            continue
        start, end = drawn_as.get(source), drawn_as.get(target)
        if start is None and end is None:
            continue
        if start is not None and end is not None:
            if start == end:
                continue
            pair = (start, end)
        elif start is not None:
            other = beside(start, target)
            if other is None:
                continue
            pair = (start, other)
            context.append(other)
        else:
            assert end is not None
            other = beside(end, source)
            if other is None:
                continue
            pair = (other, end)
            context.append(other)
        said = lines.setdefault(pair, [])
        if relationship.description and relationship.description not in said:
            said.append(relationship.description)
        used = technologies.setdefault(pair, [])
        if relationship.technology and relationship.technology not in used:
            used.append(relationship.technology)
    context = [c for c in dict.fromkeys(context) if c not in realisers]
    edges = [
        Edge(a, b, "; ".join(said), ", ".join(technologies[(a, b)]))
        for (a, b), said in lines.items()
    ]
    derived, view = derived_view(
        workspace, index, key, title, edges, extra_ids=realisers
    )
    _fade(derived, workspace, set(context))
    for drawn in [*realisers, *context]:
        for each in _chain(index, drawn):
            box = derived.model.find_element(each)
            if box is not None:
                box.group = ""
    return Highlight(
        workspace=derived,
        view=view,
        realisers=tuple(realisers),
        context=tuple(context),
    )


def _fade(derived: Workspace, workspace: Workspace, context: set[str]) -> None:
    """Fade the ``context`` boxes of ``derived``, and every line touching
    one, by a style of the copy's own."""
    for element_id in context:
        box = derived.model.find_element(element_id)
        if box is not None:
            box.tags = [*box.tags, CONTEXT_TAG]
    for relationship in derived.model.relationships:
        if relationship.source_id in context or relationship.destination_id in context:
            relationship.tags = [*relationship.tags, CONTEXT_TAG]
    # The copy's views share the real workspace's; give it its own styles.
    derived.views = copy.copy(workspace.views)
    configuration = copy.copy(workspace.views.configuration)
    derived.views.configuration = configuration
    styles = workspace.views.configuration.styles
    configuration.styles = Styles(
        element_styles=[
            *styles.element_styles,
            ElementStyle(tag=CONTEXT_TAG, opacity=CONTEXT_OPACITY),
        ],
        relationship_styles=[
            *styles.relationship_styles,
            RelationshipStyle(tag=CONTEXT_TAG, opacity=CONTEXT_OPACITY),
        ],
    )
