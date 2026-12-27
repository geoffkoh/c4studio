"""Recolouring a DSL workspace: which rule to change, in which file (PP-231).

``style_edit`` changes a text; this decides which one. A tag's edit goes to
its last rule, or to a new rule after every other. An element's own edit
uses a tag only that element carries when a rule for it exists; otherwise
the element gets a new tag, its own name, and a rule for it.
"""

from __future__ import annotations

from pathlib import Path

from c4studio.graph.tag_counts import element_tag_counts, relationship_tag_counts
from c4studio.languages.base import (
    Refusal,
    StylePlan,
    StyleRefusedError,
    StyleRequest,
)
from c4studio.languages.shared.style_values import StyleEditError
from c4studio.languages.structurizr.locations import (
    element_locations,
    style_locations,
)
from c4studio.languages.structurizr.style_edit import (
    add_element_tag,
    add_rule,
    is_own_tag,
    own_tag_name,
    set_rule_property,
)


def plan_style(request: StyleRequest) -> StylePlan:
    """The text edits that recolour a tag or an element.

    Raises:
        StyleRefusedError: It cannot be done.
    """
    if (request.tag is None) == (request.element is None):
        raise StyleRefusedError(Refusal.INVALID, "Give exactly one of tag and element")

    def relative(path: Path) -> str:
        try:
            return path.relative_to(request.root).as_posix()
        except ValueError:
            return path.name

    rules = [
        (kind, tag, relative(path))
        for kind, tag, path, _ in style_locations(request.path)
    ]
    texts: dict[str, str] = {}
    originals: dict[str, str] = {}

    def text_of(rel: str) -> str:
        if rel not in texts:
            text = request.text_of(rel)
            if text is None:
                raise StyleRefusedError(Refusal.UNAVAILABLE, f"{rel} was not found")
            texts[rel] = originals[rel] = text
        return texts[rel]

    def rule_file(tag: str) -> str:
        # The tag's last rule; for a new rule, the file holding the last
        # rule of all, so the new one is declared after it and wins.
        for kind, rule_tag, rel in reversed(rules):
            if kind == request.kind and rule_tag == tag:
                return rel
        return rules[-1][2] if rules else relative(request.path)

    tag = request.tag
    new_tag = False
    if request.element is not None:
        if request.kind != "element":
            raise StyleRefusedError(
                Refusal.INVALID, "Only an element can be restyled alone"
            )
        element = request.workspace.find_element(request.element)
        if element is None:
            raise StyleRefusedError(Refusal.MISSING, f"No element {request.element!r}")
        counts = element_tag_counts(request.workspace)
        written = {rule_tag for kind, rule_tag, _ in rules if kind == "element"}
        # Reuse only a tag made for this element by an earlier "only
        # this": a generic tag that one element happens to carry today
        # (`Database`) would pass the colour to the next one tagged.
        own = [
            t
            for t in element.tags
            if is_own_tag(t, element.name) and counts[t] == 1 and t in written
        ]
        if own:
            tag = own[-1]
        else:
            location = element_locations(request.path).get(request.element)
            if location is None:
                raise StyleRefusedError(
                    Refusal.UNAVAILABLE, "The element's definition was not found"
                )
            defined_in = relative(location[0])
            if defined_in in request.unsaved:
                raise StyleRefusedError(
                    Refusal.UNAVAILABLE,
                    f"Save {defined_in} first: it has unsaved changes",
                )
            taken = (
                set(counts)
                | set(relationship_tag_counts(request.workspace))
                | {rule_tag for _, rule_tag, _ in rules}
            )
            tag = own_tag_name(element.name, taken)
            new_tag = True
            try:
                texts[defined_in] = add_element_tag(
                    text_of(defined_in), location[1], tag
                )
            except StyleEditError as exc:
                raise StyleRefusedError(Refusal.UNAVAILABLE, str(exc)) from exc
    assert tag is not None

    target = rule_file(tag)
    value = request.value
    if request.property == "icon" and value is not None:
        value = request.icon_for(value, target)
    try:
        before = text_of(target)
        edit = add_rule if new_tag else set_rule_property
        texts[target] = edit(before, request.kind, tag, request.property, value)
    except StyleEditError as exc:
        raise StyleRefusedError(Refusal.INVALID, str(exc)) from exc

    files = [(rel, text) for rel, text in texts.items() if text != originals[rel]]
    return StylePlan(files, tag, new_tag)
