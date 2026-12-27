"""Recolouring a CALM architecture, through its theme file (PP-324).

The rule goes in a theme file the architecture names with
``c4studio.calm.theme``: the last one with a rule for the tag, else the
last one named. With none named, ``<stem>.theme.json`` beside the
architecture is created and named, which is two files' edits, the theme's
first so it exists when the architecture's save reloads.
"""

from __future__ import annotations

from pathlib import Path

from c4studio.languages.base import (
    Refusal,
    StylePlan,
    StyleRefusedError,
    StyleRequest,
)
from c4studio.languages.calm import (
    LOCKED_REASON,
    THEME_KEY,
    calm_locked,
    theme_edit,
    theme_references,
)
from c4studio.languages.shared.style_values import StyleEditError

ELEMENT_STYLE = (
    "A CALM element cannot be recoloured on its own: CALM has no tags to "
    "give it. Recolour every element of its node type or control instead"
)


def plan_style(request: StyleRequest) -> StylePlan:
    """The text edits that recolour everything with a tag.

    Raises:
        StyleRefusedError: It cannot be done.
    """
    if request.element is not None:
        raise StyleRefusedError(Refusal.UNAVAILABLE, ELEMENT_STYLE)
    path = request.path
    tag = request.tag
    if tag is None:
        raise StyleRefusedError(Refusal.INVALID, "Give the tag to recolour")

    def relative(target: Path) -> str:
        return target.relative_to(request.root).as_posix()

    texts: dict[str, str] = {}
    originals: dict[str, str | None] = {}

    def text_of(rel: str) -> str | None:
        if rel not in originals:
            originals[rel] = request.text_of(rel)
        return texts.get(rel, originals[rel])

    architecture = relative(path)
    arch_text = text_of(architecture)
    if arch_text is None:
        raise StyleRefusedError(Refusal.UNAVAILABLE, "The architecture was not found")
    if calm_locked(arch_text):
        raise StyleRefusedError(Refusal.LOCKED, LOCKED_REASON)

    named: list[str] = []
    outside = False
    for reference in theme_references(arch_text):
        if reference.startswith(("http://", "https://")):
            continue
        resolved = (path.parent / reference).resolve()
        if not resolved.is_relative_to(request.root):
            outside = True
            continue
        named.append(relative(resolved))

    target = next(
        (
            rel
            for rel in reversed(named)
            if (text := text_of(rel)) is not None
            and theme_edit.has_rule(text, request.kind, tag)
        ),
        None,
    )
    created = False
    if target is None:
        if named:
            target = named[-1]
        elif outside:
            raise StyleRefusedError(
                Refusal.UNAVAILABLE,
                "The architecture's theme file is outside the folder the "
                "Studio serves: edit it there",
            )
        else:
            stem = path.name.split(".")[0]
            target = relative(path.parent / f"{stem}.theme.json")
            created = True

    value = request.value
    if request.property == "icon" and value is not None:
        value = request.icon_for(value, target)
    try:
        before = text_of(target)
        if before is None:
            texts[target] = theme_edit.new_theme(
                f"{path.name.split('.')[0]} theme",
                request.kind,
                tag,
                request.property,
                value,
            )
        elif theme_edit.has_rule(before, request.kind, tag):
            texts[target] = theme_edit.set_property(
                before, request.kind, tag, request.property, value
            )
        else:
            texts[target] = theme_edit.add_rule(
                before, request.kind, tag, request.property, value
            )
        if created:
            texts[architecture] = theme_edit.add_theme_reference(
                arch_text, THEME_KEY, Path(target).name
            )
    except StyleEditError as exc:
        raise StyleRefusedError(Refusal.INVALID, str(exc)) from exc

    files = [
        (rel, texts[rel])
        for rel in (target, architecture)
        if rel in texts and texts[rel] != originals.get(rel)
    ]
    return StylePlan(files, tag, theme=target)
