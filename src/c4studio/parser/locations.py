"""Locate element definitions in DSL source files.

Maps element ids to their definition site — ``(file, line)`` in the
*original* source files, not the ``!include``-flattened text — by
tokenising each file independently with the parser's tokenizer and
matching the same definition patterns ``_Parser`` uses:

- ``alias = keyword ...`` → id is the alias
- ``keyword "Name" ...`` → id is the slugified name
- ``[alias =] containerInstance ref`` → alias or a generated
  ``<ref>_instance[_n]`` id
- under ``!identifiers hierarchical`` (PP-329), an alias is prefixed by
  the enclosing element's id, or a top-level deployment node's by its
  environment's, as the parser registers it
- an id already given out is prefixed by the enclosing element's or
  environment's (PP-343)

The scan is best-effort and read-only: it reproduces the parser's id
rules without running the parser, so it never fails on files the parser
would reject, and unmatchable constructs are simply absent from the
result. Used by the web app's source viewer for
double-click-to-definition.
"""

from __future__ import annotations

from pathlib import Path

from c4studio.parser.dsl import (
    ARROW,
    BANG,
    EQUALS,
    IDENT,
    LBRACE,
    RBRACE,
    STRING,
    _tokenize,
    collect_source_files,
)

_DSL_SUFFIXES = frozenset({".dsl", ".structurizr"})

_ELEMENT_KEYWORDS = frozenset(
    {
        "person",
        "softwaresystem",
        "container",
        "component",
        "deploymentnode",
        "infrastructurenode",
        "element",
    }
)
_INSTANCE_KEYWORDS = frozenset({"softwaresysteminstance", "containerinstance"})


def _slug(name: str) -> str:
    """The parser's id for an unaliased element (dsl.py `_parse_element`)."""
    return name.replace(" ", "_").lower()


def _qualify(alias: str, keyword: str, scopes: list[tuple[int, str, str]]) -> str:
    """The id a hierarchical alias gets, as `dsl._Parser._qualify` makes it."""
    if scopes and (scopes[-1][1] == "element" or keyword == "deploymentnode"):
        return f"{scopes[-1][2]}.{alias}"
    return alias


def element_locations(root: str | Path) -> dict[str, tuple[Path, int]]:
    """Return ``{element_id: (source_file, line)}`` for a workspace source.

    Scans the root file plus every transitive ``!include`` fragment; the
    first definition wins when an id appears more than once. A CALM
    document gives each node's line, which its instances and deployment
    node share (PP-288); other JSON has none.
    """
    if Path(root).suffix.lower() == ".json":
        from c4studio.calm.locations import calm_locations

        return calm_locations(Path(root))
    locations: dict[str, tuple[Path, int]] = {}
    taken: set[str] = set()

    def unique(base: str) -> str:
        if base not in taken:
            return base
        n = 2
        while f"{base}_{n}" in taken:
            n += 1
        return f"{base}_{n}"

    # What each declaration was given, by scope, kind and name: extending a
    # workspace, a second one means the same element.
    declared: dict[tuple[str, str, str], str] = {}

    def claim(base: str, keyword: str, name: str) -> str:
        """The parser's id for an element (`dsl._Parser._claim_id`)."""
        scope = scopes[-1][2] if scopes else ""
        known = declared.get((scope, keyword, name))
        if known is not None:
            return known
        eid = base
        if base in taken:
            if scope and not base.startswith(f"{scope}."):
                eid = f"{scope}.{base}"
            eid = unique(eid)
        if name:
            declared[scope, keyword, name] = eid
        return eid

    def record(eid: str, path: Path, line: int) -> None:
        taken.add(eid)
        locations.setdefault(eid, (path, line))

    scopes: list[tuple[int, str, str]] = []

    # `!identifiers hierarchical` holds from where it is written, across
    # the root and the fragments it includes, in the order they are read.
    hierarchical = False

    for path in collect_source_files(root):
        if path.suffix.lower() not in _DSL_SUFFIXES:
            continue
        try:
            tokens = _tokenize(path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue

        i = 0
        depth = 0
        # Depth of the current `styles { ... }` block, if inside one; its
        # `element "Tag"` rules must not be indexed as element definitions.
        styles_depth: int | None = None
        # The elements and environments whose blocks enclose the scan, as
        # (depth inside the block, "element" or "environment", id); and the
        # one just declared, whose `{` on the same line opens such a block.
        scopes = []
        pending: tuple[int, str, str] | None = None

        while i < len(tokens):
            tok = tokens[i]
            if pending is not None and tok.line != pending[0]:
                pending = None
            if tok.type == LBRACE:
                depth += 1
                if pending is not None:
                    scopes.append((depth, pending[1], pending[2]))
                    pending = None
                i += 1
                continue
            if tok.type == RBRACE:
                if scopes and scopes[-1][0] == depth:
                    scopes.pop()
                depth -= 1
                if styles_depth is not None and depth < styles_depth:
                    styles_depth = None
                i += 1
                continue
            if (
                tok.type == BANG
                and i + 2 < len(tokens)
                and tokens[i + 1].value.lower() == "identifiers"
                and tokens[i + 2].type == IDENT
            ):
                hierarchical = tokens[i + 2].value.lower() == "hierarchical"
                i += 3
                continue
            if tok.type != IDENT:
                i += 1
                continue
            if styles_depth is None and tok.value.lower() == "styles":
                nxt = tokens[i + 1] if i + 1 < len(tokens) else None
                if nxt is not None and nxt.type == LBRACE:
                    styles_depth = depth + 1
                i += 1
                continue
            if styles_depth is not None:
                i += 1
                continue

            # alias = keyword ...
            if (
                i + 2 < len(tokens)
                and tokens[i + 1].type == EQUALS
                and tokens[i + 2].type == IDENT
                and tokens[i + 2].value.lower()
                in _ELEMENT_KEYWORDS | _INSTANCE_KEYWORDS
            ):
                eid = (
                    _qualify(tok.value, tokens[i + 2].value.lower(), scopes)
                    if hierarchical
                    else tok.value
                )
                named = tokens[i + 3] if i + 3 < len(tokens) else None
                name = (
                    named.value.strip('"')
                    if named is not None and named.type == STRING
                    else ""
                )
                eid = claim(eid, tokens[i + 2].value.lower(), name)
                record(eid, path, tok.line)
                pending = (tok.line, "element", eid)
                i += 3
                continue

            # [alias =] deploymentEnvironment "Name" { ... }
            if tok.value.lower() == "deploymentenvironment":
                named = tokens[i + 1] if i + 1 < len(tokens) else None
                aliased = (
                    i >= 2
                    and tokens[i - 1].type == EQUALS
                    and tokens[i - 2].type == IDENT
                    and tokens[i - 2].line == tok.line
                )
                if aliased:
                    pending = (tok.line, "environment", tokens[i - 2].value)
                elif named is not None and named.type in (STRING, IDENT):
                    key = named.value.strip('"').replace(" ", "_")
                    pending = (tok.line, "environment", key)
                i += 1
                continue

            # Relationship source: skip `a -> ...` so aliases that shadow
            # keywords never match below.
            if i + 1 < len(tokens) and tokens[i + 1].type == ARROW:
                i += 2
                continue

            keyword = tok.value.lower()
            nxt = tokens[i + 1] if i + 1 < len(tokens) else None
            if keyword in _ELEMENT_KEYWORDS:
                # keyword "Name" ... (view headers like `container s Key`
                # have an IDENT after the keyword, so they never match).
                if nxt is not None and nxt.type == STRING:
                    name = nxt.value.strip('"')
                    eid = claim(_slug(name), keyword, name)
                    record(eid, path, tok.line)
                    pending = (tok.line, "element", eid)
                    i += 2
                    continue
            elif keyword in _INSTANCE_KEYWORDS:
                # containerInstance ref (unaliased): generated unique id.
                ref = None
                if nxt is not None and nxt.type == IDENT:
                    ref = nxt.value
                elif nxt is not None and nxt.type == STRING:
                    ref = nxt.value.strip('"')
                if ref is not None:
                    eid = unique(f"{ref}_instance")
                    record(eid, path, tok.line)
                    pending = (tok.line, "element", eid)
                    i += 2
                    continue
            i += 1

    return locations


#: The style rules a ``styles`` block holds, by the kind of thing they paint.
_STYLE_KINDS = frozenset({"element", "relationship"})


def style_locations(root: str | Path) -> list[tuple[str, str, Path, int]]:
    """Return ``(kind, tag, source_file, line)`` for every style rule (PP-230).

    ``kind`` is ``"element"`` or ``"relationship"``. Every rule is listed,
    in source order across the root and its ``!include`` fragments: two
    rules for one tag both apply, the later winning where they overlap,
    so a caller jumping to "the" style wants the last. A theme's styles
    come from a URL, not a file, and so never appear here.
    """
    found: list[tuple[str, str, Path, int]] = []
    for path in collect_source_files(root):
        if path.suffix.lower() not in _DSL_SUFFIXES:
            continue
        try:
            tokens = _tokenize(path.read_text(encoding="utf-8", errors="replace"))
        except OSError:
            continue
        depth = 0
        # Depth just inside the current `styles { ... }`; a rule is only a
        # rule directly at that depth, not inside another rule's body.
        styles_depth: int | None = None
        for i, tok in enumerate(tokens):
            if tok.type == LBRACE:
                depth += 1
            elif tok.type == RBRACE:
                depth -= 1
                if styles_depth is not None and depth < styles_depth:
                    styles_depth = None
            elif tok.type == IDENT and styles_depth is None:
                nxt = tokens[i + 1] if i + 1 < len(tokens) else None
                if (
                    tok.value.lower() == "styles"
                    and nxt is not None
                    and nxt.type == LBRACE
                ):
                    styles_depth = depth + 1
            elif (
                tok.type == IDENT
                and depth == styles_depth
                and tok.value.lower() in _STYLE_KINDS
                and i + 1 < len(tokens)
                and tokens[i + 1].type in (STRING, IDENT)
            ):
                tag = tokens[i + 1].value.strip('"')
                found.append((tok.value.lower(), tag, path, tok.line))
    return found
