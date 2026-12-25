"""
Structurizr DSL parser.

Supports a subset of the Structurizr DSL spec:
  workspace / model / views blocks, person, softwareSystem, container,
  component elements, -> relationships, and systemContext/container/component views.
"""

from __future__ import annotations

import bisect
import re
import warnings
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from c4studio.diagnostics import Diagnostic, Severity
from c4studio.icons import MAX_ICON_BYTES, file_data_uri
from c4studio.models import (
    Animation,
    AutomaticLayout,
    Border,
    Branding,
    ColorScheme,
    Component,
    Container,
    ContainerInstance,
    CustomElement,
    DeploymentNode,
    ElementStyle,
    Enterprise,
    FilterMode,
    Font,
    HttpHealthCheck,
    IconPosition,
    InfrastructureNode,
    LineStyle,
    Location,
    PaperSize,
    Person,
    Perspective,
    RankDirection,
    Relationship,
    RelationshipStyle,
    RelationshipView,
    Routing,
    Shape,
    SoftwareSystem,
    SoftwareSystemInstance,
    User,
    View,
    ViewType,
    Workspace,
)
from c4studio.models.replication import (
    InstanceRelationship,
    replicated_relationships,
)
from c4studio.parser.docs import (
    DECISION_IMPORTERS,
    DOCUMENTATION_IMPORTERS,
    load_decisions,
    load_sections,
    markdown_files,
)
from c4studio.parser.expressions import (
    evaluate as evaluate_expression,
)
from c4studio.parser.expressions import (
    is_expression_term,
    parse_terms,
    unquote,
)
from c4studio.parser.implied import apply_implied_relationships
from c4studio.parser.sourcemap import SourceMap
from c4studio.themes import ThemeLoadError, load_theme_file

# ---------------------------------------------------------------------------
# Tokeniser
# ---------------------------------------------------------------------------


class TokenType(str):
    pass


_TT = TokenType

IDENT = _TT("IDENT")
STRING = _TT("STRING")
LBRACE = _TT("LBRACE")
RBRACE = _TT("RBRACE")
ARROW = _TT("ARROW")
EQUALS = _TT("EQUALS")
EQEQ = _TT("EQEQ")
NEQ = _TT("NEQ")
DOT = _TT("DOT")
COMMA = _TT("COMMA")
BANG = _TT("BANG")
WILDCARD = _TT("WILDCARD")
COLOR = _TT("COLOR")
NUMBER = _TT("NUMBER")
EOF = _TT("EOF")


@dataclass
class Token:
    """A lexical token and where it sits in the source.

    ``line``/``column`` are 1-based and point at the token's first
    character; ``end_column`` is exclusive, so a diagnostic can underline
    exactly the offending text rather than the whole line.
    """

    type: str
    value: str
    line: int
    column: int = 1
    end_column: int = 1
    #: A string whose closing quote is missing; it ends with its line.
    unterminated: bool = False

    @property
    def text(self) -> str:
        """The value as written, without quotes and with escapes resolved."""
        return unquote(self.value)


_TOKEN_RE = re.compile(
    r"(?P<COMMENT>//[^\n]*)|"
    r"(?P<BLOCK_COMMENT>/\*.*?\*/)|"
    # Full-line only, matching structurizr-java's ^\s*?(//|#) — a mid-line
    # "#" must stay a token because hex colours use it. Anchored, and placed
    # before SKIP so the line's leading whitespace cannot consume the anchor.
    r"(?P<HASH_COMMENT>(?m:^[ \t]*#[^\n]*))|"
    # A text block, as structurizr-java's preProcessLines reads one: it
    # opens with `"""` ending a line and closes at the next line that ends
    # with `"""`. Before STRING, which would read `""` as an empty string.
    r'(?P<TEXT_BLOCK>"""[ \t]*\r?\n(?:[^\n]*\n)*?[^\n]*"""(?=[ \t]*\r?(?:\n|$)))|'
    r'(?P<STRING>"(?:[^"\\\n]|\\.)*")|'
    # Without its closing quote a string ends with its line, as upstream's
    # does, rather than swallowing lines up to the next quote.
    r'(?P<UNTERMINATED>"[^\n]*)|'
    # An unquoted address, before IDENT takes its scheme and the comment
    # rule the rest.
    r"(?P<URL>[A-Za-z][A-Za-z0-9+.\-]*://[^\s\"]+)|"
    # A backslash ending a line joins the next one onto it.
    r"(?P<CONTINUATION>\\\r?\n[ \t]*)|"
    r"(?P<ARROW>->)|"
    r"(?P<EQEQ>==)|"
    r"(?P<NEQ>!=)|"
    r"(?P<EQUALS>=)|"
    r"(?P<DOT>\.)|"
    r"(?P<COMMA>,)|"
    r"(?P<LBRACE>\{)|"
    r"(?P<RBRACE>\})|"
    r"(?P<BANG>!)|"
    r"(?P<WILDCARD>\*)|"
    r"(?P<NEWLINE>\n)|"
    r"(?P<COLOR>#[0-9A-Fa-f]{3,8})|"
    # A hyphen joins a name, unless it is the start of an arrow: `a->b`.
    r"(?P<IDENT>[A-Za-z_](?:[A-Za-z0-9_]|-(?!>))*)|"
    r"(?P<NUMBER>[0-9]+)|"
    r"(?P<SKIP>[ \t\r]+)",
    re.DOTALL,
)


_CONTINUED_RE = re.compile(r"\\\r?\n[ \t]*")


def _text_block(raw: str) -> str:
    """The value of a triple-quoted text block, as structurizr-java reads it.

    The lines between the markers, each losing as much leading whitespace
    as the first of them has; text before the closing marker on its own
    line is dropped, as upstream drops it.
    """
    lines = [line.rstrip("\r") for line in raw.split("\n")[1:-1]]
    first = lines[0] if lines else ""
    indent = len(first) - len(first.lstrip(" \t"))
    body = []
    for line in lines:
        cut = len(line) - len(line.lstrip(" \t"))
        body.append(line[min(indent, cut) :])
    return "\n".join(body)


def _tokenize(text: str) -> list[Token]:
    tokens: list[Token] = []
    line = 1
    # The line a token reports. The parser groups a statement's arguments
    # by line, so a statement joined across lines — by a trailing
    # backslash, or a text block — keeps the line it started on.
    logical = 1
    # Offset of the first character of `line`, so columns are a subtraction.
    line_start = 0
    for m in _TOKEN_RE.finditer(text):
        # Every branch of the pattern is a named group, so a match always has
        # one; narrowing here beats suppressing the Optional at the call.
        kind = m.lastgroup
        if kind is None:  # pragma: no cover - unreachable with this pattern
            continue
        raw = m.group()
        value = raw
        if kind == "TEXT_BLOCK":
            kind = STRING
            value = '"' + _text_block(raw) + '"'
        elif kind == STRING and "\\" in raw:
            value = _CONTINUED_RE.sub("", raw)
        elif kind == "UNTERMINATED":
            kind = STRING
            value = raw.rstrip() + '"'
        elif kind == "URL":
            kind = STRING
            value = f'"{raw}"'
        if kind not in (
            "COMMENT",
            "BLOCK_COMMENT",
            "HASH_COMMENT",
            "NEWLINE",
            "SKIP",
            "CONTINUATION",
        ):
            column = m.start() - line_start + 1
            unterminated = m.lastgroup == "UNTERMINATED"
            tokens.append(
                Token(kind, value, logical, column, column + len(raw), unterminated)
            )
        # Any token may span lines — a block comment, a text block, or a
        # string with an escaped newline — so the position is advanced for
        # all of them, not just the ones that are skipped.
        if "\n" in raw:
            line += raw.count("\n")
            line_start = m.start() + raw.rindex("\n") + 1
            joined = m.lastgroup in ("TEXT_BLOCK", "CONTINUATION") or (
                kind == STRING and raw.count("\n") == len(_CONTINUED_RE.findall(raw))
            )
            if not joined:
                logical = line
    column = len(text) - line_start + 1
    tokens.append(Token(EOF, "", logical, column, column))
    return _join_dotted(tokens)


def _join_dotted(tokens: list[Token]) -> list[Token]:
    """Join ``a.b.c``, written without spaces, into one identifier token.

    A hierarchical identifier (``shop.api``, PP-329) is one name to the
    parser, as it is to structurizr-java. Only identifiers touching a dot
    on both sides are joined, so ``1.0`` and ``a . b`` stay as they were.
    """
    out: list[Token] = []
    i = 0
    while i < len(tokens):
        tok = tokens[i]
        if tok.type == IDENT:
            value, end, j = tok.value, tok.end_column, i + 1
            while (
                j + 1 < len(tokens)
                and tokens[j].type == DOT
                and tokens[j + 1].type == IDENT
                and tokens[j].line == tok.line
                and tokens[j + 1].line == tok.line
                and tokens[j].column == end
                and tokens[j + 1].column == tokens[j].end_column
            ):
                value += "." + tokens[j + 1].value
                end = tokens[j + 1].end_column
                j += 2
            if j > i + 1:
                out.append(Token(IDENT, value, tok.line, tok.column, end))
                i = j
                continue
        out.append(tok)
        i += 1
    return out


# ---------------------------------------------------------------------------
# Parser
# ---------------------------------------------------------------------------


def _element_ids(ws: Workspace) -> set[str]:
    """Every element id in ``ws``: model elements, deployment nodes and instances."""
    ids: set[str] = {p.id for p in ws.people}
    ids.update(e.id for e in ws.model.custom_elements)
    for system in ws.software_systems:
        ids.add(system.id)
        for container in system.containers:
            ids.add(container.id)
            ids.update(component.id for component in container.components)
    stack = list(ws.deployment_nodes)
    while stack:
        node = stack.pop()
        ids.add(node.id)
        ids.update(n.id for n in node.infrastructure_nodes)
        ids.update(i.id for i in node.software_system_instances)
        ids.update(i.id for i in node.container_instances)
        stack.extend(node.children)
    return ids


_SHAPE_MAP = {shape.value.lower(): shape for shape in Shape}
_BORDER_MAP = {border.value.lower(): border for border in Border}

_LINE_STYLE_MAP = {line_style.value.lower(): line_style for line_style in LineStyle}
_ROUTING_MAP = {routing.value.lower(): routing for routing in Routing}
_ICON_POSITION_MAP = {pos.value.lower(): pos for pos in IconPosition}

#: Every element style property this parser recognises. A name outside this
#: set is a typo or a Structurizr feature we have not met, and either way the
#: author deserves to be told rather than have it vanish (PP-108).
_ELEMENT_STYLE_PROPS = frozenset(
    {
        "background",
        "color",
        "colour",
        "stroke",
        "strokewidth",
        "shape",
        "border",
        "icon",
        "iconposition",
        "fontsize",
        "opacity",
        "width",
        "height",
        "metadata",
        "description",
        "properties",
    }
)

#: Recognised, stored, and round-tripped through JSON export — but no
#: renderer draws them. Setting one has no visible effect, so it warns.
_UNPAINTED_ELEMENT_STYLE_PROPS = frozenset(
    {"width", "height", "fontsize", "iconposition"}
)

# terminology keyword → Terminology attribute
_TERMINOLOGY_FIELDS = {
    "enterprise": "enterprise",
    "person": "person",
    "softwaresystem": "software_system",
    "container": "container",
    "component": "component",
    "code": "code",
    "deploymentnode": "deployment_node",
    "infrastructurenode": "infrastructure_node",
    "relationship": "relationship",
}

#: `paperSize <size>` values, matched case-insensitively.
_PAPER_SIZES = {size.value.lower(): size for size in PaperSize}

_RANK_DIRECTION_MAP = {
    "tb": RankDirection.TOP_BOTTOM,
    "bt": RankDirection.BOTTOM_TOP,
    "lr": RankDirection.LEFT_RIGHT,
    "rl": RankDirection.RIGHT_LEFT,
    "topbottom": RankDirection.TOP_BOTTOM,
    "bottomtop": RankDirection.BOTTOM_TOP,
    "leftright": RankDirection.LEFT_RIGHT,
    "rightleft": RankDirection.RIGHT_LEFT,
}

# Child-element keywords allowed inside each element kind's body.
_CHILD_KEYWORDS: dict[str, tuple[str, ...]] = {
    "softwaresystem": ("container",),
    "container": ("component",),
    "deploymentnode": (
        "deploymentnode",
        "infrastructurenode",
        "softwaresysteminstance",
        "containerinstance",
    ),
}


class ParseError(Exception):
    """A problem that stopped parsing.

    Carries its position as data rather than only inside the message, so
    editors and CI can place it. ``path`` and ``line`` refer to the file
    the problem is actually in — resolved through the include source map,
    so a problem inside an ``!include``-ed fragment names that fragment.
    """

    def __init__(
        self,
        message: str,
        *,
        line: int | None = None,
        column: int | None = None,
        end_column: int | None = None,
        path: Path | None = None,
        code: str = "parse-error",
        diagnostics: list[Diagnostic] | None = None,
    ) -> None:
        super().__init__(message)
        self._diagnostics = diagnostics
        self.message = message
        self.line = line
        self.column = column
        self.end_column = end_column
        self.path = path
        self.code = code

    @property
    def diagnostics(self) -> list[Diagnostic]:
        """Every problem found, in source order.

        Parsing recovers from a bad statement and keeps going, so a file
        with several mistakes reports all of them at once instead of one
        per run. Errors raised before recovery is possible — a circular
        ``!include``, a missing include target — carry just themselves.
        """
        return self._diagnostics or [self.as_diagnostic()]

    def as_diagnostic(self) -> Diagnostic:
        """Return this error as a :class:`Diagnostic`."""
        return Diagnostic(
            message=self.message,
            severity=Severity.ERROR,
            path=self.path,
            line=self.line,
            column=self.column,
            end_column=self.end_column,
            code=self.code,
        )


class UnsupportedFeatureWarning(UserWarning):
    """Warning issued when the DSL uses a feature the parser ignores."""


# Everything :meth:`_Parser._parse_element` knows how to build. Named once
# so the aliased and unaliased statement paths cannot drift apart — which
# is how an aliased block came to be parsed as an element and leak its
# enclosing scope (PP-138).
_ELEMENT_KEYWORDS = frozenset(
    {
        "person",
        "softwaresystem",
        "container",
        "component",
        "deploymentnode",
        "infrastructurenode",
        "softwaresysteminstance",
        "containerinstance",
        "deploymentgroup",
        "element",
    }
)


class _Parser:
    def __init__(
        self,
        tokens: list[Token],
        source_map: SourceMap | None = None,
        base_dir: Path | None = None,
        source_lines: list[str] | None = None,
        extends: _Extends | None = None,
    ) -> None:
        self._tokens = tokens
        #: Where an extended base workspace ends and the extending file
        #: starts, and each part's directory (PP-210).
        self._extends = extends
        self._source_map = source_map or SourceMap()
        #: The flattened source, by line. `!docs some-dir/sub` cannot be
        #: read back from tokens — the tokenizer drops `-` and `/` — so
        #: the path comes from the line itself while the *context* comes
        #: from where the directive sits in the token stream (PP-185).
        self._source_lines = source_lines or []
        #: Directory `!docs` and `!adrs` resolve against; None when
        #: parsing a bare string, where they cannot be read at all.
        self._base_dir = base_dir
        #: The element whose body is being parsed, so a `!docs` inside one
        #: attaches to it rather than to the workspace (PP-185).
        self._element_scope: Any | None = None
        self._diagnostics: list[Diagnostic] = []
        self._errors: list[Diagnostic] = []
        self._pos = 0
        # maps DSL identifier → element id used in Workspace
        self._id_map: dict[str, str] = {}
        #: Every element id given out, aliased or not: no two may be equal,
        #: since parents, edges and layouts all find an element by its id.
        self._taken_ids: set[str] = set()
        #: `!identifiers hierarchical` (PP-329): an element's identifier is
        #: registered under its parent's (`shop.api`), and a reference made
        #: inside an element's block is tried against it and its ancestors
        #: first, as structurizr-java's `DslContext.getElement` does.
        self._hierarchical = False
        #: Ids of the elements whose bodies enclose the current statement,
        #: outermost first. In hierarchical mode an element's id is its
        #: registered identifier, so these are the prefixes to try.
        self._scope_keys: list[str] = []
        #: The identifier of the deployment environment being parsed, the
        #: prefix of its top-level deployment nodes in hierarchical mode.
        self._env_key = ""
        #: Where each buffered relationship was written, for resolving its
        #: ends once the model is complete: (enclosing ids, environment).
        self._rel_context: dict[int, tuple[tuple[str, ...], str]] = {}
        #: The tokens naming each buffered relationship's ends (None for an
        #: implicit source), so an end that names nothing can be reported.
        self._rel_tokens: dict[int, tuple[Token | None, Token]] = {}
        # relationships whose source/destination hold raw DSL identifiers
        # until the whole model has been parsed
        self._rel_buffer: list[Relationship] = []
        self._warnings: list[str] = []
        # active deploymentEnvironment name while parsing its block
        self._current_environment: str = ""
        # active group names while parsing nested group blocks
        self._group_stack: list[str] = []
        # deploymentGroup declarations: alias/name → group name
        self._deployment_groups: dict[str, str] = {}
        # key of the view marked `default`, applied to the configuration
        self._default_view_key: str = ""
        #: Step number of the dynamic view being parsed. Explicit rather
        #: than derived from the number of steps recorded, because a
        #: `parallel` block gives several steps one number.
        self._step_order: int = 0
        #: Set while inside `parallel { … }`: the number every step in the
        #: block shares.
        self._parallel_order: int | None = None
        # workspace under construction, for directives that mutate it
        self._ws: Workspace | None = None
        # relationship aliases (`rel = a -> b ...`) for !relationship
        self._rel_aliases: dict[str, Relationship] = {}
        # deploymentEnvironment aliases -> environment name. Upstream
        # registers these as identifiers, and a deployment view resolves
        # one in its environment slot back to the name.
        self._env_aliases: dict[str, str] = {}
        self._implied_relationships = False
        # include/exclude expression lines, resolved once the model is built
        self._pending_expressions: list[tuple[View, str, list[tuple[str, str]]]] = []

    @property
    def _current_group(self) -> str:
        return "/".join(g for g in self._group_stack if g)

    def _dir_for(self, line: int) -> Path | None:
        """Directory a relative path on flattened ``line`` resolves against.

        The workspace file's own directory, as for any file. Under
        ``workspace extends`` that differs by part: the base is parsed as
        its own workspace upstream, so its ``!docs`` and themes resolve
        against where it lives, not where the extending file does.
        """
        if self._extends is None or self._base_dir is None:
            return self._base_dir
        return self._extends.dir_for(line)

    def _extending(self, line: int) -> bool:
        """Whether ``line`` is in the extending file, after the base."""
        return self._extends is not None and line >= self._extends.boundary

    def _peek(self) -> Token:
        # Clamped to the trailing EOF token: recovery can be entered with the
        # position already past the end, and every loop terminates on EOF.
        if self._pos >= len(self._tokens):
            return self._tokens[-1]
        return self._tokens[self._pos]

    def _advance(self) -> Token:
        tok = self._peek()
        if self._pos < len(self._tokens):
            self._pos += 1
        return tok

    def _expect(self, type_: str) -> Token:
        tok = self._advance()
        if tok.type != type_:
            raise ParseError(
                f"expected {type_}, got {tok.type!r} ({tok.value!r})",
                line=tok.line,
                column=tok.column,
                end_column=tok.end_column,
                code="unexpected-token",
            )
        return tok

    def _match(self, *types: str) -> bool:
        return self._peek().type in types

    def _peek_value(self) -> str:
        return self._peek().value

    def _optional_string(self) -> str:
        if self._match(STRING):
            return self._advance().text
        return ""

    def _parse_string(self) -> str:
        return self._expect(STRING).text

    def parse(self) -> Workspace:
        ws = self._parse_workspace()
        # resolve buffered relationships
        for rel in self._rel_buffer:
            scopes, env = self._rel_context.get(id(rel), ((), ""))
            rel.source_id = self._lookup(rel.source_id, scopes, env)
            rel.destination_id = self._lookup(rel.destination_id, scopes, env)
            ws.relationships.append(rel)
        self._report_unknown_ends(ws)
        if self._implied_relationships:
            apply_implied_relationships(ws)
        self._resolve_pending_expressions(ws)
        if self._default_view_key:
            ws.views.configuration.default_view = self._default_view_key
        ws.parse_warnings = self._warnings
        ws.diagnostics = self._diagnostics
        if self._errors:
            # Recovery let parsing continue past each bad statement so every
            # problem could be found; the contract that a broken file raises
            # is kept, with all of them attached.
            first = self._errors[0]
            raise ParseError(
                first.message,
                line=first.line,
                column=first.column,
                end_column=first.end_column,
                path=first.path,
                code=first.code,
                diagnostics=[*self._errors, *self._diagnostics],
            )
        return ws

    def _parse_workspace(self) -> Workspace:
        self._expect_keyword("workspace")
        name = self._optional_string()
        description = self._optional_string()
        self._expect(LBRACE)

        ws = Workspace(name=name, description=description)
        self._ws = ws

        while not self._match(RBRACE, EOF):
            before = self._pos
            self._guard(lambda: self._parse_workspace_item(ws))
            if self._pos == before:
                self._advance()

        if self._match(RBRACE):
            self._advance()
        else:
            tok = self._peek()
            self._record_error(
                ParseError(
                    "workspace block is never closed (missing '}')",
                    line=tok.line,
                    column=tok.column,
                    end_column=tok.end_column,
                    code="unclosed-block",
                )
            )
        return ws

    def _parse_workspace_item(self, ws: Workspace) -> None:
        """Parse one statement of the workspace block."""
        if self._match(BANG):
            self._parse_directive("workspace")
            return
        kw = self._peek_value().lower()
        if kw == "model":
            self._parse_model(ws)
        elif kw == "views":
            self._parse_views(ws)
        elif kw == "configuration":
            self._advance()
            self._parse_workspace_configuration(ws)
        elif kw == "name":
            self._advance()
            value = self._optional_string()
            if value:
                ws.name = value
        elif kw == "description":
            self._advance()
            value = self._optional_string()
            if value:
                ws.description = value
        elif kw == "properties":
            self._advance()
            # These belong on the workspace. The comment that used to sit
            # here said structurizr-java put them on the views configuration,
            # and that is where they went — but upstream reads
            # `properties` in a workspace context as
            # `PropertiesDslContext(workspace)`. The views configuration is
            # the target of `views { properties … }`, a different statement,
            # which is handled in _parse_views.
            ws.properties.update(self._parse_properties_block())
        else:
            self._skip_unknown("workspace")

    def _parse_workspace_configuration(self, ws: Workspace) -> None:
        """Parse ``configuration { scope, visibility, users { ... } }``."""
        if not self._match(LBRACE):
            return
        self._expect(LBRACE)
        config = ws.workspace_configuration
        while not self._match(RBRACE, EOF):
            if not self._match(IDENT):
                self._advance()
                continue
            kw = self._advance().value.lower()
            if kw == "scope":
                config.scope = self._optional_ident() or self._optional_string()
            elif kw == "visibility":
                config.visibility = self._optional_ident() or self._optional_string()
            elif kw == "users" and self._match(LBRACE):
                self._expect(LBRACE)
                while not self._match(RBRACE, EOF):
                    if self._match(IDENT, STRING):
                        username = self._advance().text
                        role = self._optional_ident() or self._optional_string()
                        config.users.append(User(username=username, role=role))
                    else:
                        self._advance()
                self._expect(RBRACE)
            elif self._match(LBRACE):
                self._skip_block()
        self._expect(RBRACE)

    def _optional_ident(self) -> str:
        if self._match(IDENT):
            return self._advance().value
        return ""

    def _resolve_id(self, ref: str) -> str:
        return self._id_map.get(ref, ref)

    def _report_unknown_ends(self, ws: Workspace) -> None:
        """Warn about a relationship end that names no element (PP-329).

        Upstream stops with an error; here the relationship is kept, as it
        always was, and drawn nowhere, but no longer silently. Under
        ``!identifiers hierarchical`` a bare name that is the last part of
        a dotted identifier is what a file written for flat mode says, so
        the warning names the dotted one.
        """
        known = _element_ids(ws)
        for rel in self._rel_buffer:
            tokens = self._rel_tokens.get(id(rel))
            if tokens is None:
                continue
            for end, tok in (
                (rel.source_id, tokens[0]),
                (rel.destination_id, tokens[1]),
            ):
                if tok is None or not end or end in known:
                    continue
                message = f"relationship end {end!r} names no element"
                if self._hierarchical:
                    near = sorted(k for k in self._id_map if k.endswith(f".{end}"))
                    if near:
                        message += f"; did you mean {' or '.join(near[:3])}?"
                self._warn(
                    message,
                    line=tok.line,
                    column=tok.column,
                    end_column=tok.end_column,
                    code="unknown-identifier",
                )

    def _lookup(
        self,
        ref: str,
        scopes: tuple[str, ...] | None = None,
        env: str | None = None,
        accept: Callable[[str], bool] | None = None,
    ) -> str:
        """Resolve identifier ``ref`` to an element id, as upstream does.

        In hierarchical mode a reference inside an element's block is tried
        as a child of each enclosing element, innermost first; outside any
        element but inside a deployment environment, as a child of the
        environment. Either way it falls back to the identifier as written,
        which is all that flat mode does. ``scopes`` and ``env`` default to
        where the parser is now; ``accept``, when given, passes over a
        scoped match of the wrong kind, as upstream's type check does (an
        instance of `ss` inside a deployment node also called `ss`).
        """
        if self._hierarchical and ref:
            chain = tuple(self._scope_keys) if scopes is None else scopes
            environment = self._env_key if env is None else env
            prefixes = [*reversed(chain)] or ([environment] if environment else [])
            for key in prefixes:
                hit = self._id_map.get(f"{key}.{ref}")
                if hit is not None and (accept is None or accept(hit)):
                    return hit
        return self._id_map.get(ref, ref)

    def _qualify(self, alias: str | None, deployment_node: bool = False) -> str | None:
        """The identifier ``alias`` is registered under.

        Flat mode registers it as written. Hierarchical mode prefixes it
        with the enclosing element's identifier, or, for a top-level
        deployment node, its environment's (structurizr-java's
        `IdentifiersRegister.calculateHierarchicalIdentifier`).
        """
        if not alias or not self._hierarchical:
            return alias
        if self._scope_keys:
            return f"{self._scope_keys[-1]}.{alias}"
        if deployment_node and self._env_key:
            return f"{self._env_key}.{alias}"
        return alias

    def _ensure_rel_id(self, ws: Workspace, rel: Relationship) -> str:
        """Return the relationship's id, assigning the next free one if unset."""
        if not rel.id:
            taken = {r.id for r in ws.relationships if r.id}
            n = 1
            while str(n) in taken:
                n += 1
            rel.id = str(n)
        return rel.id

    def _resolve_pending_expressions(self, ws: Workspace) -> None:
        """Resolve deferred include/exclude expression lines against the model."""
        replicated: dict[str, list[InstanceRelationship]] = {}
        for view, mode, tokens in self._pending_expressions:
            candidates = ws.relationships
            stand_ins: dict[int, InstanceRelationship] = {}
            if view.type == ViewType.DEPLOYMENT:
                # Upstream's deployment view selects among the relationships
                # replicated onto instances, not the container-level ones,
                # so `exclude "webInst->apiInst"` must find one to match.
                env = view.environment
                if env not in replicated:
                    replicated[env] = list(replicated_relationships(ws, env))
                extra: list[Relationship] = []
                for copy in replicated[env]:
                    stand_in = copy.as_relationship()
                    stand_ins[id(stand_in)] = copy
                    extra.append(stand_in)
                candidates = [*ws.relationships, *extra]
            outcome = evaluate_expression(
                parse_terms(tokens), ws, candidates, self._resolve_id
            )
            if mode != "include":
                for rel in outcome.relationships:
                    inst_rel = stand_ins.get(id(rel))
                    if inst_rel is not None and (
                        inst_rel.pair not in view.excluded_instance_pairs
                    ):
                        view.excluded_instance_pairs.append(inst_rel.pair)
                outcome.relationships = [
                    r for r in outcome.relationships if id(r) not in stand_ins
                ]
            if mode == "include":
                for eid in sorted(outcome.element_ids):
                    if eid not in view.included_ids:
                        view.included_ids.append(eid)
            else:
                for eid in sorted(outcome.element_ids):
                    if eid not in view.excluded_ids:
                        view.excluded_ids.append(eid)
                for rel in outcome.relationships:
                    rel_id = self._ensure_rel_id(ws, rel)
                    if rel_id not in view.excluded_relationship_ids:
                        view.excluded_relationship_ids.append(rel_id)

    def _capture_expression_line(self, view: View, mode: str, line: int) -> bool:
        """Defer an include/exclude line to the expression engine if needed.

        Returns True (and consumes the line) when it contains expression
        syntax; plain identifier lists return False and take the fast path.
        """
        i = self._pos
        collected: list[tuple[str, str]] = []
        while i < len(self._tokens):
            tok = self._tokens[i]
            if tok.line != line or tok.type in (LBRACE, RBRACE, EOF):
                break
            collected.append((tok.type, tok.value))
            i += 1
        if not collected or not is_expression_term(collected):
            return False
        self._pos = i
        text = " ".join(value for _, value in collected)
        if mode == "include":
            view.include_expressions.append(text)
        else:
            view.exclude_expressions.append(text)
        self._pending_expressions.append((view, mode, collected))
        return True

    def _collect_expression_tokens(self, line: int) -> list[tuple[str, str]]:
        """Consume and return the raw expression tokens remaining on ``line``."""
        collected: list[tuple[str, str]] = []
        while not self._match(LBRACE, RBRACE, EOF) and self._peek().line == line:
            tok = self._advance()
            collected.append((tok.type, tok.value))
        return collected

    def _idents_on_line(self, line: int) -> list[str]:
        """Consume identifiers that remain on ``line``, resolved to element ids.

        Used for view ``include``/``exclude`` statements, which may name
        several elements on one line; identifiers on later lines belong to
        the next view statement.
        """
        resolved: list[str] = []
        while self._match(IDENT) and self._peek().line == line:
            raw = self._advance().value
            resolved.append(self._id_map.get(raw, raw))
        return resolved

    def _expect_keyword(self, kw: str) -> None:
        tok = self._advance()
        if tok.type != IDENT or tok.value.lower() != kw:
            raise ParseError(
                f"expected keyword {kw!r}, got {tok.value!r}",
                line=tok.line,
                column=tok.column,
                end_column=tok.end_column,
                code="unexpected-keyword",
            )

    def _parse_directive(self, scope: str) -> None:
        """Parse a ``!directive`` encountered at the given scope.

        Known directives dispatch to a ``_directive_<name>`` method; unknown
        ones are skipped (their same-line arguments plus any ``{...}`` block)
        and recorded as an unsupported-feature warning.
        """
        bang_tok = self._peek()
        self._expect(BANG)
        if not self._match(IDENT):
            return
        name_tok = self._advance()
        handler = getattr(self, f"_directive_{name_tok.value.lower()}", None)
        if handler is not None:
            handler(scope, name_tok.line)
            return
        while (
            self._match(IDENT, STRING, NUMBER, COLOR, WILDCARD, EQUALS, DOT, COMMA)
            and self._peek().line == name_tok.line
        ):
            self._advance()
        if self._match(LBRACE):
            self._skip_block()
        # The line goes in the field, not the message: `_warn` resolves it
        # through the source map so the warning names the fragment it came
        # from. Formatted into the text it stayed a *flattened* line number
        # attached to no file at all, which no editor can place.
        self._warn(
            f"unsupported directive '!{name_tok.value}' ignored",
            line=name_tok.line,
            code="unsupported-directive",
            # From the `!`, not the name after it: the directive the user
            # wrote is `!bogus`, and that is what should be underlined.
            column=bang_tok.column,
            end_column=name_tok.end_column,
        )

    def _directive_docs(self, scope: str, line: int) -> None:
        self._read_documentation("docs", scope, line)

    def _directive_adrs(self, scope: str, line: int) -> None:
        self._read_documentation("adrs", scope, line)

    def _directive_decisions(self, scope: str, line: int) -> None:
        # Structurizr's newer name for `!adrs` (PP-330).
        self._read_documentation("decisions", scope, line)

    def _documentation_excludes(self, kind: str) -> tuple[str, ...]:
        """Read the `{ exclude <name|regex> … }` block after `!docs`/`!adrs`.

        Values come from the source lines, not tokens: a regular expression
        such as `0001-.*` does not survive the tokenizer.
        """
        excludes: list[str] = []
        self._expect(LBRACE)
        while not self._match(RBRACE, EOF):
            tok = self._peek()
            raw = (
                self._source_lines[tok.line - 1]
                if 0 < tok.line <= len(self._source_lines)
                else ""
            )
            words = raw.split()
            if words and words[0].lower() == "exclude" and len(words) > 1:
                excludes.extend(w.strip('"') for w in words[1:] if w != "}")
            else:
                self._warn(
                    f"only `exclude` is valid inside !{kind}'s block; skipped",
                    line=tok.line,
                    column=tok.column,
                    end_column=tok.end_column,
                    code="unexpected-token",
                )
            line = tok.line
            while not self._match(RBRACE, EOF) and self._peek().line == line:
                self._advance()
        if self._match(RBRACE):
            self._advance()
        return tuple(excludes)

    def _read_documentation(self, kind: str, scope: str, line: int) -> None:
        """Attach `!docs` / `!adrs` to the thing they were written inside.

        They used to be stripped out before tokenising, which is why they
        always landed on the workspace: by the time anything knew about
        them, the context they were written in was gone (PP-185).
        """
        # Consume whatever the path tokenised into, so none of it is left
        # to be parsed as DSL; an `exclude` block is read after it.
        while not self._match(EOF, LBRACE) and self._peek().line == line:
            self._advance()
        excludes: tuple[str, ...] = ()
        if self._match(LBRACE) and self._peek().line == line:
            excludes = self._documentation_excludes(kind)
        raw = (
            self._source_lines[line - 1] if 0 < line <= len(self._source_lines) else ""
        )
        match = _DOCS_RE.match(raw)
        target = match.group("target").strip('"') if match else ""
        if not target:
            self._warn(
                f"!{kind} needs a path; ignored",
                line=line,
                code="unsupported-directive",
            )
            return
        importer = (match.group("importer") or "") if match else ""
        reader = "adrtools"
        if kind == "docs":
            if importer and importer not in DOCUMENTATION_IMPORTERS:
                self._warn(
                    f"!docs importer {importer!r} is a Java class; not run, "
                    "so nothing was read",
                    line=line,
                    code="unsupported-importer",
                )
                return
        elif importer:
            known = DECISION_IMPORTERS.get(importer) or DECISION_IMPORTERS.get(
                importer.lower()
            )
            if known is None:
                self._warn(
                    f"!{kind} importer {importer!r} is not adrtools, madr or "
                    "log4brains; a Java class is not run, so nothing was read",
                    line=line,
                    code="unsupported-importer",
                )
                return
            reader = known
        if self._base_dir is None:
            raise ParseError(
                f"!{kind} {target!r} requires a file context; "
                "parse from a file instead of a string",
                line=line,
            )
        holder = (
            self._element_scope if scope == "element" else getattr(self, "_ws", None)
        )
        if holder is None or not hasattr(holder, "documentation"):
            self._warn(
                f"!{kind} is not supported in {scope}; ignored",
                line=line,
                code="unsupported-directive",
            )
            return
        directory = (self._dir_for(line) or self._base_dir) / target
        directory = directory.resolve()
        if kind == "docs":
            holder.documentation.sections.extend(load_sections(directory, excludes))
        else:
            holder.documentation.decisions.extend(
                load_decisions(directory, reader, excludes)
            )

    def _directive_identifiers(self, scope: str, line: int) -> None:
        """``!identifiers hierarchical|flat``, from this line on (PP-329).

        Upstream honours it in the workspace and model scopes only.
        """
        if self._match(IDENT) and self._peek().line == line:
            mode = self._advance().value.lower()
            if scope in ("workspace", "model") and mode in ("hierarchical", "flat"):
                self._hierarchical = mode == "hierarchical"

    def _directive_impliedrelationships(self, scope: str, line: int) -> None:
        value = ""
        if self._match(IDENT) and self._peek().line == line:
            value = self._advance().value.lower()
        self._implied_relationships = value == "true"

    def _directive_element(self, scope: str, line: int) -> None:
        """``!element <identifier> { ... }`` — extend an existing element."""
        ref = self._optional_ident() or self._optional_string()
        element = None
        if self._ws is not None and ref:
            element = self._ws.find_element(self._lookup(ref))
        if element is None or self._ws is None:
            if self._match(LBRACE):
                self._skip_block()
            return
        if self._match(LBRACE):
            kind = type(element).__name__.lower()
            if kind == "customelement":
                kind = "element"
            self._parse_element_body(self._ws, element, kind)

    def _directive_relationship(self, scope: str, line: int) -> None:
        """``!relationship <alias> { ... }`` — extend an aliased relationship.

        Only a relationship given an alias (``r = a -> b``) can be found this
        way; an unaliased one has no name to refer to.
        """
        ref = self._optional_ident() or self._optional_string()
        rel = self._rel_aliases.get(ref)
        if rel is not None and self._match(LBRACE):
            self._parse_relationship_body(rel)
            return
        if self._match(LBRACE):
            # Skipping in silence made a typo'd alias indistinguishable from
            # a directive that had been applied.
            known = ", ".join(sorted(self._rel_aliases)) or "none"
            self._warn(
                f"!relationship {ref!r} matches no relationship alias; "
                f"block ignored (aliases in scope: {known})",
                line=line,
                code="unknown-relationship-alias",
            )
            self._skip_block()

    def _directive_elements(self, scope: str, line: int) -> None:
        """``!elements <expression> { ... }`` — bulk-modify matching elements."""
        tokens = self._collect_expression_tokens(line)
        if not self._match(LBRACE):
            return
        targets: list[Any] = []
        if self._ws is not None and tokens:
            outcome = evaluate_expression(
                parse_terms(tokens), self._ws, self._rel_buffer, self._resolve_id
            )
            for eid in sorted(outcome.element_ids):
                element = self._ws.find_element(eid)
                if element is not None:
                    targets.append(element)
        if not targets or self._ws is None:
            self._skip_block()
            return
        # the body applies to every matched element: re-parse it per target
        start = self._pos
        for element in targets:
            self._pos = start
            kind = type(element).__name__.lower()
            if kind == "customelement":
                kind = "element"
            self._parse_element_body(self._ws, element, kind)

    def _directive_relationships(self, scope: str, line: int) -> None:
        """``!relationships <expression> { ... }`` — bulk-modify relationships."""
        tokens = self._collect_expression_tokens(line)
        if not self._match(LBRACE):
            return
        matched: list[Relationship] = []
        if self._ws is not None and tokens:
            terms = parse_terms(tokens)
            # A bare `*` here means every relationship, not every element.
            # Upstream rewrites it literally — `expr = WILDCARD +
            # RELATIONSHIP + WILDCARD` — and the same rewrite is what makes
            # the term reach the relationship half of the evaluator at all.
            terms = [("between", "*", "*") if t[0] == "wildcard" else t for t in terms]
            outcome = evaluate_expression(
                terms, self._ws, self._rel_buffer, self._resolve_id
            )
            matched = outcome.relationships
        if not matched:
            # Silence here meant a typo and a correctly-empty match looked
            # identical, which is how the wildcard forms went unnoticed.
            expression = " ".join(value for _, value in tokens) or "(empty)"
            self._warn(
                f"!relationships {expression} matched no relationship; block ignored",
                line=line,
                code="no-relationships-matched",
            )
            self._skip_block()
            return
        start = self._pos
        for rel in matched:
            self._pos = start
            self._parse_relationship_body(rel)

    # A file broken enough to produce this many problems is not being
    # helped by more of them, and an editor should not render hundreds.
    _MAX_ERRORS = 50

    def _record_error(self, error: ParseError) -> None:
        """Store a recovered error, resolved to its originating file."""
        path, line = error.path, error.line
        if path is None and line is not None:
            path, line = self._source_map.resolve(line)
        diagnostic = Diagnostic(
            message=error.message,
            severity=Severity.ERROR,
            path=path,
            line=line,
            column=error.column,
            end_column=error.end_column,
            code=error.code,
        )
        # Recovery can re-report the same spot from a different rule; the
        # user only needs to be told once.
        key = (diagnostic.path, diagnostic.line, diagnostic.column, diagnostic.message)
        if any((d.path, d.line, d.column, d.message) == key for d in self._errors):
            return
        if len(self._errors) < self._MAX_ERRORS:
            self._errors.append(diagnostic)

    def _recover(self, start_pos: int) -> None:
        """Skip the rest of a failed statement, no more than that.

        The DSL is line-oriented, so the remainder of the statement is what
        shares its starting line; the next token on a later line resumes
        parsing. Anchoring to the *failed* statement's line matters: by the
        time the error surfaces the position is often already on the next
        statement, and skipping from there would swallow a statement that
        was never given a chance — hiding the very errors this exists to
        find. Blocks opened while skipping are consumed whole so their
        contents are not reparsed as statements of the enclosing scope, and
        so is one the statement itself had opened: left half read, its
        closing brace would end the enclosing block (PP-348).

        Args:
            start_pos: Where the failed statement began.
        """
        failed_line = self._tokens[min(start_pos, len(self._tokens) - 1)].line
        opened = sum(
            (tok.type == LBRACE) - (tok.type == RBRACE)
            for tok in self._tokens[start_pos : self._pos]
        )
        depth = max(opened, 0)
        while not self._match(EOF):
            tok = self._peek()
            if depth == 0:
                if tok.type == RBRACE:
                    return  # let the enclosing loop close its block
                if tok.line != failed_line:
                    return  # next statement
            self._advance()
            if tok.type == LBRACE:
                depth += 1
            elif tok.type == RBRACE:
                depth -= 1
                if depth <= 0:
                    return

    def _guard(self, parse: Callable[[], None]) -> None:
        """Run one statement, recovering from a parse error within it."""
        start_pos = self._pos
        try:
            parse()
        except ParseError as error:
            self._record_error(error)
            self._recover(start_pos)
            # Guarantee progress, or the enclosing loop spins on the token
            # that failed.
            if self._pos == start_pos:
                self._advance()

    def _warn(
        self,
        message: str,
        line: int | None = None,
        code: str = "",
        column: int | None = None,
        end_column: int | None = None,
    ) -> None:
        """Record a skipped or ignored construct.

        ``line`` is a line of the flattened source and is resolved back to
        the file it came from, so a problem inside an ``!include``-ed
        fragment names that fragment rather than the file that included it.
        """
        path, origin_line = (
            self._source_map.resolve(line) if line is not None else (None, None)
        )
        self._diagnostics.append(
            Diagnostic(
                message=message,
                severity=Severity.WARNING,
                path=path,
                line=origin_line,
                column=column,
                end_column=end_column,
                code=code,
            )
        )
        self._warnings.append(message)
        warnings.warn(message, UnsupportedFeatureWarning, stacklevel=2)

    def _parse_model(self, ws: Workspace) -> None:
        self._advance()  # consume 'model'
        self._expect(LBRACE)
        while not self._match(RBRACE, EOF):
            self._guard(lambda: self._parse_model_item(ws, parent_id=None))
        self._expect(RBRACE)

    def _parse_model_item(self, ws: Workspace, parent_id: str | None) -> None:
        tok = self._peek()

        if tok.type == BANG:
            self._parse_directive("model")
            return

        # relationship: source -> dest ...
        if tok.type == IDENT and self._lookahead_is_arrow():
            self._parse_relationship()
            return

        # assignment: identifier = element_type ... or identifier = a -> b
        if tok.type == IDENT and self._lookahead_is_equals():
            alias = self._advance().value
            self._expect(EQUALS)
            if self._peek().type == IDENT and self._lookahead_is_arrow():
                self._parse_relationship()
                self._rel_aliases[alias] = self._rel_buffer[-1]
                return
            # `prod = deploymentEnvironment "..." { ... }` is not an
            # element and cannot go through _parse_element: that path would
            # read the name, meet the `{` it does not expect, and skip a
            # single token — leaving the body to be parsed as model
            # statements and the closing brace to end `model` early.
            # Upstream accepts the alias (StructurizrDslParser registers a
            # DeploymentEnvironment identifier for it), so accept it here
            # and remember what it points at.
            if (
                self._peek().type == IDENT
                and self._peek().value.lower() == "deploymentenvironment"
            ):
                env_name = self._parse_deployment_environment(ws, alias)
                if env_name:
                    self._env_aliases[alias] = env_name
                return
            # Anything else aliased that is not an element keyword — an
            # aliased `group`, a stray `enterprise`, some future block —
            # must be skipped *whole*. _parse_element would read a name,
            # meet the `{` it does not expect and drop one token, leaving
            # the body to be parsed as model statements and the closing
            # brace to end `model` early.
            following = self._peek()
            if (
                following.type != IDENT
                or following.value.lower() not in _ELEMENT_KEYWORDS
            ):
                self._skip_construct("model")
                return
            self._parse_element(ws, alias, parent_id)
            return

        # keyword elements without alias
        if tok.type == IDENT:
            kw = tok.value.lower()
            if kw in _ELEMENT_KEYWORDS:
                self._parse_element(ws, alias=None, parent_id=parent_id)
                return
            if kw == "enterprise":
                self._parse_enterprise(ws)
                return
            if kw == "group":
                self._parse_group(ws, parent_id)
                return
            if kw == "deploymentenvironment":
                self._parse_deployment_environment(ws)
                return
            if kw == "properties":
                self._advance()
                ws.model.properties.update(self._parse_properties_block())
                return

        self._skip_unknown("model")

    def _lookahead_is_arrow(self) -> bool:
        # Relationships are single-line statements; scanning past the line
        # would match an unrelated `->` on a following line.
        line = self._peek().line
        i = self._pos + 1
        while (
            i < len(self._tokens)
            and self._tokens[i].type in (IDENT, STRING)
            and self._tokens[i].line == line
        ):
            i += 1
        return (
            i < len(self._tokens)
            and self._tokens[i].type == ARROW
            and self._tokens[i].line == line
        )

    def _lookahead_is_equals(self) -> bool:
        return (
            self._pos + 1 < len(self._tokens)
            and self._tokens[self._pos + 1].type == EQUALS
        )

    def _require_name(self, keyword: str, kw_tok: Token) -> str:
        """Read an element's name, which the DSL requires.

        Treating it as optional means a typo produces a nameless element
        rather than a complaint, and the author only finds out when the
        diagram is missing something.
        """
        name = self._optional_string()
        if not name:
            raise ParseError(
                f"{keyword} requires a name",
                line=kw_tok.line,
                column=kw_tok.column,
                end_column=kw_tok.end_column,
                code="missing-name",
            )
        return name

    def _existing_element(
        self, ws: Workspace, kw: str, name: str, parent_id: str | None
    ) -> Person | SoftwareSystem | Container | Component | None:
        """The element of this kind and name the base workspace declared.

        People and software systems are found in the model, containers in
        their system and components in their container — the scopes
        upstream searches. Other kinds are always declared afresh.
        """
        found: list[Person] | list[SoftwareSystem] | list[Container] | list[Component]
        if kw == "person":
            found = ws.people
        elif kw == "softwaresystem":
            found = ws.software_systems
        elif kw == "container":
            system = self._find_system(ws, parent_id)
            found = system.containers if system is not None else []
        elif kw == "component":
            container = self._find_container(ws, parent_id)
            found = container.components if container is not None else []
        else:
            return None
        return next((e for e in found if e.name == name), None)

    def _parse_element(
        self, ws: Workspace, alias: str | None, parent_id: str | None
    ) -> None:
        kw_tok = self._advance()
        kw = kw_tok.value.lower()
        alias = self._qualify(alias, deployment_node=kw == "deploymentnode")
        if kw in ("softwaresysteminstance", "containerinstance"):
            self._parse_instance(ws, kw, alias, parent_id, kw_tok)
            return
        name = self._require_name(kw_tok.value, kw_tok)
        # element <name> [metadata] [description] [tags] — custom elements
        # take a metadata string before the description.
        metadata = self._optional_string() if kw == "element" else ""
        description = self._optional_string()
        technology = (
            self._optional_string()
            if kw in ("container", "component", "deploymentnode", "infrastructurenode")
            else ""
        )
        tags_str = self._optional_string()
        tags = [t.strip() for t in tags_str.split(",")] if tags_str else []

        # deploymentNode <name> [description] [technology] [tags] [instances]
        instances = "1"
        if kw == "deploymentnode":
            # Either a bare count or a quoted expression; both are kept
            # verbatim so range syntax such as "0..N" survives.
            if self._match(NUMBER):
                instances = self._advance().value
            elif self._match(STRING):
                instances = self._advance().text or "1"

        # Extending a workspace, a declaration naming an element the base
        # already has means that element, as upstream's parsers look it up
        # by name before adding one (PP-210). Its alias, if any, now names
        # it too. Unlike upstream, an argument left out keeps the base's
        # value rather than resetting it: `softwareSystem "Shop" { … }` is
        # how an extension adds containers, not how it clears a description.
        if self._extending(kw_tok.line):
            existing = self._existing_element(ws, kw, name, parent_id)
            if existing is not None:
                if description:
                    existing.description = description
                if technology and hasattr(existing, "technology"):
                    existing.technology = technology
                existing.tags.extend(t for t in tags if t not in existing.tags)
                if alias:
                    self._id_map[alias] = existing.id
                if self._match(LBRACE):
                    self._parse_element_body(ws, existing, kw)
                return

        elem_id = "" if kw == "deploymentgroup" else self._claim_id(alias, name, kw_tok)

        if kw == "person":
            location = Location.EXTERNAL if "External" in tags else Location.UNSPECIFIED
            elem = Person(
                id=elem_id,
                name=name,
                description=description,
                tags=tags,
                location=location,
                group=self._current_group,
            )
            ws.people.append(elem)
            if alias:
                self._id_map[alias] = elem_id
            if self._match(LBRACE):
                self._parse_element_body(ws, elem, "person")
        elif kw == "softwaresystem":
            location = Location.EXTERNAL if "External" in tags else Location.UNSPECIFIED
            sys_elem = SoftwareSystem(
                id=elem_id,
                name=name,
                description=description,
                tags=tags,
                location=location,
                group=self._current_group,
            )
            ws.software_systems.append(sys_elem)
            if alias:
                self._id_map[alias] = elem_id
            if self._match(LBRACE):
                self._parse_element_body(ws, sys_elem, "softwaresystem")
        elif kw == "container":
            system = self._find_system(ws, parent_id)
            if system is not None:
                c = Container(
                    id=elem_id,
                    name=name,
                    description=description,
                    technology=technology,
                    tags=tags,
                    parent_id=system.id,
                    group=self._current_group,
                )
                system.containers.append(c)
                if alias:
                    self._id_map[alias] = elem_id
                if self._match(LBRACE):
                    self._parse_element_body(ws, c, "container")
        elif kw == "component":
            container = self._find_container(ws, parent_id)
            if container is not None:
                comp = Component(
                    id=elem_id,
                    name=name,
                    description=description,
                    technology=technology,
                    tags=tags,
                    parent_id=container.id,
                    group=self._current_group,
                )
                container.components.append(comp)
                if alias:
                    self._id_map[alias] = elem_id
                if self._match(LBRACE):
                    self._parse_element_body(ws, comp, "component")
        elif kw == "deploymentnode":
            parent_node = self._find_deployment_node(ws, parent_id)
            node = DeploymentNode(
                id=elem_id,
                name=name,
                description=description,
                technology=technology,
                instances=instances,
                tags=tags,
                environment=self._current_environment,
                parent_id=parent_node.id if parent_node is not None else "",
                group=self._current_group,
            )
            if parent_node is not None:
                parent_node.children.append(node)
            else:
                ws.deployment_nodes.append(node)
            if alias:
                self._id_map[alias] = elem_id
            if self._match(LBRACE):
                self._parse_element_body(ws, node, "deploymentnode")
        elif kw == "infrastructurenode":
            parent_node = self._find_deployment_node(ws, parent_id)
            infra = InfrastructureNode(
                id=elem_id,
                name=name,
                description=description,
                technology=technology,
                tags=tags,
                parent_id=parent_node.id if parent_node is not None else "",
                group=self._current_group,
            )
            if parent_node is not None:
                parent_node.infrastructure_nodes.append(infra)
            if alias:
                self._id_map[alias] = elem_id
            if self._match(LBRACE):
                self._parse_element_body(ws, infra, "infrastructurenode")
        elif kw == "deploymentgroup":
            # deploymentGroup declarations only feed the parser registry;
            # membership is recorded on instances, not the workspace.
            if name:
                self._deployment_groups[name] = name
                if alias:
                    self._deployment_groups[alias] = name
        elif kw == "element":
            custom = CustomElement(
                id=elem_id,
                name=name,
                metadata=metadata,
                description=description,
                tags=tags,
                group=self._current_group,
            )
            ws.model.custom_elements.append(custom)
            if alias:
                self._id_map[alias] = elem_id
            if self._match(LBRACE):
                self._parse_element_body(ws, custom, "element")

    def _parse_instance(
        self,
        ws: Workspace,
        kw: str,
        alias: str | None,
        parent_id: str | None,
        kw_tok: Token,
    ) -> None:
        """Parse ``softwareSystemInstance``/``containerInstance``.

        Syntax: ``<keyword> <identifier> [deploymentGroups] [tags]`` — a
        positional argument whose comma-separated items all name declared
        deployment groups is the group list; anything else is tags.
        """
        line = kw_tok.line
        ref = ""
        if self._match(IDENT) and self._peek().line == line:
            ref = self._advance().value
        elif self._match(STRING) and self._peek().line == line:
            ref = self._advance().text

        deployment_groups: list[str] = []
        tags: list[str] = []
        while self._match(STRING, IDENT) and self._peek().line == line:
            raw = self._advance().text
            items = [t.strip() for t in raw.split(",") if t.strip()]
            if items and all(item in self._deployment_groups for item in items):
                deployment_groups.extend(self._deployment_groups[i] for i in items)
            else:
                tags.extend(items)

        wanted = SoftwareSystem if kw == "softwaresysteminstance" else Container
        target_id = self._lookup(
            ref, accept=lambda eid: isinstance(ws.find_element(eid), wanted)
        )
        inst_id = (
            self._claim_id(alias, alias, kw_tok)
            if alias
            else self._unique_id(f"{target_id}_instance")
        )
        self._taken_ids.add(inst_id)
        parent_node = self._find_deployment_node(ws, parent_id)
        if kw == "softwaresysteminstance":
            inst = SoftwareSystemInstance(
                id=inst_id,
                software_system_id=target_id,
                environment=self._current_environment,
                deployment_groups=deployment_groups,
                tags=tags,
            )
            if parent_node is not None:
                parent_node.software_system_instances.append(inst)
            self._id_map[alias or inst_id] = inst_id
            if self._match(LBRACE):
                self._parse_element_body(ws, inst, kw)
        else:
            cont_inst = ContainerInstance(
                id=inst_id,
                container_id=target_id,
                environment=self._current_environment,
                deployment_groups=deployment_groups,
                tags=tags,
            )
            if parent_node is not None:
                parent_node.container_instances.append(cont_inst)
            self._id_map[alias or inst_id] = inst_id
            if self._match(LBRACE):
                self._parse_element_body(ws, cont_inst, kw)

    def _parse_element_body(self, ws: Workspace, element: Any, kind: str) -> None:
        """Parse the ``{ ... }`` body shared by every element kind.

        Handles the metadata keywords common to all elements, relationships,
        directives, ``group`` blocks, and the child-element keywords valid
        for ``kind``; anything else is skipped.
        """
        self._expect(LBRACE)
        children = _CHILD_KEYWORDS.get(kind, ())
        # Group context does not cross parent boundaries: a container of a
        # grouped system is not itself in the group (structurizr-java).
        saved_groups = self._group_stack
        self._group_stack = []
        self._scope_keys.append(element.id)
        try:
            while not self._match(RBRACE, EOF):
                before = self._pos
                self._guard(
                    lambda: self._parse_element_body_item(ws, element, kind, children)
                )
                # A guard that recovered without consuming anything would spin.
                if self._pos == before:
                    self._advance()
            self._expect(RBRACE)
        finally:
            self._scope_keys.pop()
            self._group_stack = saved_groups

    def _parse_element_body_item(
        self, ws: Workspace, element: Any, kind: str, children: tuple[str, ...]
    ) -> None:
        """Parse one statement of an element body."""
        tok = self._peek()
        if tok.type == BANG:
            previous = self._element_scope
            self._element_scope = element
            try:
                self._parse_directive("element")
            finally:
                self._element_scope = previous
            return
        if tok.type == ARROW or (tok.type == IDENT and self._lookahead_is_arrow()):
            self._parse_relationship(this_id=element.id)
            return
        if tok.type == IDENT and self._lookahead_is_equals():
            alias = self._advance().value
            self._expect(EQUALS)
            # `rel = user -> this` inside an element (upstream's
            # identifiers.dsl): an aliased relationship, not a child.
            if self._match(ARROW) or (
                self._match(IDENT) and self._lookahead_is_arrow()
            ):
                self._parse_relationship(this_id=element.id)
                self._rel_aliases[alias] = self._rel_buffer[-1]
                return
            if self._peek().value.lower() in children:
                self._parse_element(ws, alias=alias, parent_id=element.id)
            else:
                wrong = self._advance()
                self._warn(
                    f"{wrong.value!r} is not valid inside {kind}; skipped",
                    line=wrong.line,
                    column=wrong.column,
                    end_column=wrong.end_column,
                    code="unexpected-element",
                )
            return
        if tok.type == IDENT:
            kw = tok.value.lower()
            if kw in children:
                self._parse_element(ws, alias=None, parent_id=element.id)
                return
            if kw == "group":
                self._parse_group(ws, element.id)
                return
            if self._parse_common_element_keyword(element, kw):
                return
        self._skip_unknown(kind)

    def _parse_common_element_keyword(self, element: Any, kw: str) -> bool:
        """Handle a metadata keyword valid on any element; True if handled."""
        if kw == "description" and hasattr(element, "description"):
            self._advance()
            element.description = self._optional_string()
            return True
        if kw == "technology" and hasattr(element, "technology"):
            self._advance()
            element.technology = self._optional_string()
            return True
        if kw == "url" and hasattr(element, "url"):
            self._advance()
            element.url = self._optional_string()
            return True
        if kw in ("tag", "tags") and hasattr(element, "tags"):
            line = self._advance().line
            while self._match(STRING) and self._peek().line == line:
                raw = self._advance().text
                element.tags.extend(t.strip() for t in raw.split(",") if t.strip())
            return True
        if kw == "properties" and hasattr(element, "properties"):
            self._advance()
            element.properties.update(self._parse_properties_block())
            return True
        if kw == "perspectives" and hasattr(element, "perspectives"):
            self._advance()
            self._parse_perspectives_block(element.perspectives)
            return True
        if kw == "healthcheck" and hasattr(element, "health_checks"):
            # healthCheck <name> <url> [interval] [timeout]
            self._advance()
            check = HttpHealthCheck(
                name=self._optional_string(), url=self._optional_string()
            )
            if self._match(NUMBER):
                check.interval = int(self._advance().value)
            if self._match(NUMBER):
                check.timeout = int(self._advance().value)
            element.health_checks.append(check)
            return True
        return False

    def _dotted_token(self, line: int) -> str:
        """Consume one value token, joining ``a.b.c`` dotted runs on ``line``."""
        parts = [self._advance().text]
        while (
            self._match(DOT)
            and self._peek().line == line
            and self._pos + 1 < len(self._tokens)
            and self._tokens[self._pos + 1].type in (IDENT, NUMBER)
            and self._tokens[self._pos + 1].line == line
        ):
            self._advance()  # consume '.'
            parts.append(self._advance().value)
        return ".".join(parts)

    def _parse_properties_block(self) -> dict[str, str]:
        """Parse ``{ <name> <value> ... }`` name/value pairs, one per line."""
        props: dict[str, str] = {}
        if not self._match(LBRACE):
            return props
        self._expect(LBRACE)
        while not self._match(RBRACE, EOF):
            if not self._match(STRING, IDENT, NUMBER, COLOR):
                self._advance()
                continue
            line = self._peek().line
            name = self._dotted_token(line)
            value = ""
            if self._match(STRING, IDENT, NUMBER, COLOR) and self._peek().line == line:
                value = self._dotted_token(line)
            # extra tokens on the same line are ignored
            while (
                self._match(STRING, IDENT, NUMBER, COLOR, DOT, COMMA)
                and self._peek().line == line
            ):
                self._advance()
            props[name] = value
        self._expect(RBRACE)
        return props

    def _parse_perspectives_block(self, into: list[Perspective]) -> None:
        """Parse a ``perspectives { … }`` block, appending to ``into``.

        Upstream ``PerspectiveParser`` accepts two statement forms::

            <name> <description> [value]
            perspective <name> {
                description <description>
                value <value>
                url <url>
            }

        The block form needs the ``perspective`` keyword and exactly one name
        before the brace. Upstream rejects a malformed line and a duplicate
        name outright; here each is reported and skipped instead.

        Args:
            into: The model item's perspective list.
        """
        if not self._match(LBRACE):
            return
        self._expect(LBRACE)
        while not self._match(RBRACE, EOF):
            tok = self._peek()
            if tok.type == LBRACE:
                self._skip_perspective_junk(tok, "a block with no perspective name")
                continue
            if not self._match(STRING, IDENT, NUMBER):
                self._advance()
                continue
            if (
                tok.type == IDENT
                and tok.value.lower() == "perspective"
                and self._perspective_block_follows()
            ):
                perspective = self._parse_perspective_block()
                self._add_perspective(into, perspective, tok)
                continue
            line_perspective = self._parse_perspective_line()
            if line_perspective is not None:
                self._add_perspective(into, line_perspective, tok)
        self._expect(RBRACE)

    def _perspective_block_follows(self) -> bool:
        """Whether the ``perspective`` at the cursor opens ``<name> {``."""
        line = self._peek().line
        ahead = self._tokens[self._pos + 1 : self._pos + 3]
        return (
            len(ahead) == 2
            and ahead[0].type in (STRING, IDENT, NUMBER)
            and ahead[1].type == LBRACE
            and all(t.line == line for t in ahead)
        )

    def _parse_perspective_line(self) -> Perspective | None:
        """Parse ``<name> <description> [value]``; report and skip otherwise."""
        first = self._peek()
        values: list[str] = []
        while self._match(STRING, IDENT, NUMBER) and self._peek().line == first.line:
            values.append(self._advance().text)
        if self._match(LBRACE) and self._peek().line == first.line:
            hint = (
                "use 'perspective <name> { … }'"
                if len(values) == 1
                else "a block takes exactly one name"
            )
            self._skip_perspective_junk(first, f"a block ({hint})")
            return None
        if not 2 <= len(values) <= 3:
            self._warn(
                f"perspective {values[0]!r} expects <name> <description> [value], "
                f"got {len(values)} token(s); skipped",
                line=first.line,
                column=first.column,
                end_column=first.end_column,
                code="invalid-perspective",
            )
            return None
        return Perspective(
            name=values[0],
            description=values[1],
            value=values[2] if len(values) == 3 else "",
        )

    def _parse_perspective_block(self) -> Perspective:
        """Parse ``perspective <name> { description|value|url <text> }``."""
        self._advance()  # consume 'perspective'
        perspective = Perspective(name=self._advance().text)
        self._expect(LBRACE)
        while not self._match(RBRACE, EOF):
            tok = self._peek()
            kw = tok.value.lower() if tok.type == IDENT else ""
            if kw not in ("description", "value", "url"):
                self._skip_perspective_junk(tok, "an unknown perspective property")
                continue
            self._advance()
            if self._match(STRING, IDENT, NUMBER) and self._peek().line == tok.line:
                setattr(perspective, kw, self._advance().text)
            else:
                self._warn(
                    f"{kw} in perspective {perspective.name!r} expects a value; "
                    "ignored",
                    line=tok.line,
                    column=tok.column,
                    end_column=tok.end_column,
                    code="invalid-perspective",
                )
        self._expect(RBRACE)
        return perspective

    def _skip_perspective_junk(self, tok: Token, what: str) -> None:
        """Skip the rest of ``tok``'s line, and any block it opens, reporting it."""
        while not self._match(RBRACE, EOF) and self._peek().line == tok.line:
            if self._match(LBRACE):
                self._skip_block()
                break
            self._advance()
        self._warn(
            f"skipped {what} {tok.value!r} in perspectives",
            line=tok.line,
            column=tok.column,
            end_column=tok.end_column,
            code="invalid-perspective",
        )

    def _add_perspective(
        self, into: list[Perspective], perspective: Perspective, tok: Token
    ) -> None:
        """Append ``perspective`` unless its name is taken, as upstream requires."""
        if any(p.name == perspective.name for p in into):
            self._warn(
                f"a perspective named {perspective.name!r} already exists; "
                "duplicate skipped",
                line=tok.line,
                column=tok.column,
                end_column=tok.end_column,
                code="duplicate-perspective",
            )
            return
        into.append(perspective)

    def _parse_enterprise(self, ws: Workspace) -> None:
        self._advance()  # consume 'enterprise'
        name = self._optional_string()
        ws.enterprise = Enterprise(name=name)
        if self._match(LBRACE):
            self._expect(LBRACE)
            while not self._match(RBRACE, EOF):
                self._guard(lambda: self._parse_model_item(ws, parent_id=None))
            self._expect(RBRACE)

    def _parse_group(self, ws: Workspace, parent_id: str | None) -> None:
        """Parse ``group "Name" { ... }``; members record the group path.

        Nested group paths join with ``/`` and set the
        ``structurizr.groupSeparator`` model property, matching
        structurizr-java.
        """
        self._advance()  # consume 'group'
        name = self._optional_string()
        self._group_stack.append(name)
        if len(self._group_stack) > 1:
            ws.model.properties.setdefault("structurizr.groupSeparator", "/")
        if self._match(LBRACE):
            self._expect(LBRACE)
            while not self._match(RBRACE, EOF):
                self._guard(lambda: self._parse_model_item(ws, parent_id))
            self._expect(RBRACE)
        self._group_stack.pop()

    def _parse_deployment_environment(
        self, ws: Workspace, alias: str | None = None
    ) -> str:
        """Parse ``deploymentEnvironment "Name" { ... }``.

        Deployment nodes and instances created inside the block are stamped
        with the environment name so deployment views can filter on it.

        Returns:
            The environment name, so an aliased declaration can record what
            its identifier refers to.
        """
        kw_tok = self._advance()  # consume keyword
        env_name = self._optional_string() or self._optional_ident()
        if not env_name:
            raise ParseError(
                "deploymentEnvironment requires a name",
                line=kw_tok.line,
                column=kw_tok.column,
                end_column=kw_tok.end_column,
                code="missing-name",
            )
        if env_name and env_name not in ws.model.deployment_environments:
            ws.model.deployment_environments.append(env_name)
        previous = self._current_environment
        previous_key = self._env_key
        self._current_environment = env_name
        # Upstream gives an unaliased environment a generated identifier,
        # reachable only from inside it; its name serves here.
        self._env_key = alias or env_name.replace(" ", "_")
        if self._match(LBRACE):
            self._expect(LBRACE)
            while not self._match(RBRACE, EOF):
                self._guard(lambda: self._parse_model_item(ws, parent_id=None))
            self._expect(RBRACE)
        self._current_environment = previous
        self._env_key = previous_key
        return env_name

    def _claim_id(self, alias: str | None, name: str, at: Token) -> str:
        """The id of a new element: its alias, or a slug of its name.

        Names repeat (two systems may each have a "Database"), and an id
        may not (PP-343). The first keeps the plain id, so models without
        a repeat keep the ids they always had; a later one is prefixed
        with the id of what encloses it, as a hierarchical identifier is,
        and numbered if that is taken too.

        ``locations.element_locations`` follows the same rule.
        """
        base = alias or name.replace(" ", "_").lower()
        claimed = base
        if base in self._taken_ids:
            if alias and self._id_map.get(alias) == alias:
                self._warn(
                    f"identifier '{alias}' is already in use; "
                    "references to it now mean this element",
                    line=at.line,
                    column=at.column,
                    end_column=at.end_column,
                    code="duplicate-identifier",
                )
            scope = self._scope_keys[-1] if self._scope_keys else self._env_key
            if scope and not base.startswith(f"{scope}."):
                claimed = f"{scope}.{base}"
            claimed = self._unique_id(claimed)
        self._taken_ids.add(claimed)
        return claimed

    def _unique_id(self, base: str) -> str:
        """Return ``base`` or a numbered variant not yet used as an id."""
        taken = self._taken_ids | set(self._id_map.values())
        if base not in taken:
            return base
        n = 2
        while f"{base}_{n}" in taken:
            n += 1
        return f"{base}_{n}"

    def _parse_relationship(self, this_id: str | None = None) -> None:
        src_tok: Token | None = None
        if self._match(ARROW):
            # implicit source: `-> dst ...` inside an element body
            self._advance()
            src = this_id or ""
        else:
            src_tok = self._advance()
            src = src_tok.value
            self._expect(ARROW)
        if not self._match(IDENT):
            tok = self._peek()
            raise ParseError(
                f"relationship requires a destination, got {tok.value!r}"
                if tok.type != EOF
                else "relationship requires a destination",
                line=tok.line,
                column=tok.column,
                end_column=tok.end_column,
                code="missing-destination",
            )
        dst_tok = self._advance()
        dst = dst_tok.value
        if this_id is not None:
            if src.lower() == "this":
                src = this_id
            if dst.lower() == "this":
                dst = this_id
        description = self._optional_string()
        technology = self._optional_string()
        # source/destination hold raw DSL identifiers; parse() resolves them
        # once the whole model is known.
        rel = Relationship(
            source_id=src,
            destination_id=dst,
            description=description,
            technology=technology,
        )
        tags_str = self._optional_string()
        if tags_str:
            rel.tags.extend(t.strip() for t in tags_str.split(",") if t.strip())
        if self._match(LBRACE):
            self._parse_relationship_body(rel)
        if self._hierarchical:
            self._rel_context[id(rel)] = (tuple(self._scope_keys), self._env_key)
        # `this` was replaced by the element's own id, which always exists.
        self._rel_tokens[id(rel)] = (
            src_tok
            if src_tok is not None and src_tok.value.lower() != "this"
            else None,
            dst_tok,
        )
        self._rel_buffer.append(rel)

    def _parse_relationship_body(self, rel: Relationship) -> None:
        """Parse a relationship's nested block: tags, url, properties, perspectives.

        Those four are the whole vocabulary, here and upstream: a relationship
        block is a `ModelItemDslContext`, and `StructurizrDslParser` gates
        exactly `tags`/`tag`, `url`, `properties` and `perspectives` on it.
        `technology` and `description` are *not* among them — they are set
        positionally on the `->` line, or in bulk via `!relationships`.

        Anything else is reported rather than dropped. It used to be dropped,
        which is what made `!relationship r { technology "grpc" }` look like
        the directive did nothing at all.
        """
        self._expect(LBRACE)
        while not self._match(RBRACE, EOF):
            if not self._match(IDENT):
                self._advance()
                continue
            kw = self._peek_value().lower()
            if kw in ("tag", "tags"):
                line = self._advance().line
                while self._match(STRING) and self._peek().line == line:
                    raw = self._advance().text
                    rel.tags.extend(t.strip() for t in raw.split(",") if t.strip())
            elif kw == "url":
                self._advance()
                rel.url = self._optional_string()
            elif kw == "properties":
                self._advance()
                rel.properties.update(self._parse_properties_block())
            elif kw == "perspectives":
                self._advance()
                self._parse_perspectives_block(rel.perspectives)
            else:
                token = self._advance()
                hint = ""
                if kw in ("technology", "description"):
                    hint = (
                        f"; {kw} is set on the relationship's own line, "
                        f"or in bulk with !relationships"
                    )
                self._warn(
                    f"unknown relationship property {token.value!r}; ignored{hint}",
                    line=token.line,
                    code="unknown-relationship-property",
                    column=token.column,
                    end_column=token.end_column,
                )
        self._expect(RBRACE)

    def _parse_views(self, ws: Workspace) -> None:
        self._advance()  # consume 'views'
        self._expect(LBRACE)
        while not self._match(RBRACE, EOF):
            self._guard(lambda: self._parse_views_item(ws))
        self._expect(RBRACE)

    def _parse_views_item(self, ws: Workspace) -> None:
        """Parse one statement of the ``views`` block."""
        tok = self._peek()
        if tok.type == BANG:
            self._parse_directive("views")
            return
        if tok.type != IDENT:
            self._advance()
            return
        kw = tok.value.lower()
        if kw == "systemlandscape":
            ws.views.append(self._parse_view(ViewType.SYSTEM_LANDSCAPE))
        elif kw == "systemcontext":
            ws.views.append(self._parse_view(ViewType.SYSTEM_CONTEXT))
        elif kw == "container":
            ws.views.append(self._parse_view(ViewType.CONTAINER))
        elif kw == "component":
            ws.views.append(self._parse_view(ViewType.COMPONENT))
        elif kw == "dynamic":
            ws.views.append(self._parse_view(ViewType.DYNAMIC))
        elif kw == "deployment":
            ws.views.append(self._parse_view(ViewType.DEPLOYMENT))
        elif kw == "custom":
            ws.views.append(self._parse_view(ViewType.CUSTOM))
        elif kw == "image":
            ws.views.append(self._parse_image_view())
        elif kw == "styles":
            self._parse_styles(ws)
        elif kw in ("theme", "themes"):
            self._parse_themes(ws)
        elif kw == "filtered":
            ws.views.append(self._parse_filtered_view())
        elif kw == "branding":
            self._advance()
            self._parse_branding(ws)
        elif kw == "terminology":
            self._advance()
            self._parse_terminology(ws)
        elif kw == "properties":
            # This is what upstream routes to the views configuration
            # (`PropertiesDslContext(workspace.getViews().getConfiguration())`).
            # It used to be skipped as an unsupported block, while
            # *workspace*-level properties were written here instead —
            # the two were the wrong way round.
            self._advance()
            ws.views.configuration.properties.update(self._parse_properties_block())
        else:
            self._skip_unknown("views")

    # structurizr-java resolves the name "default" to this URL
    # (ThemeParser.DEFAULT_THEME_URL); it is the only built-in alias, as
    # every other name is a runtime-installed theme, which has no
    # equivalent here.
    _DEFAULT_THEME_NAME = "default"
    _DEFAULT_THEME_URL = "https://static.structurizr.com/themes/default/theme.json"

    def _parse_themes(self, ws: Workspace) -> None:
        """Parse ``theme <name|url|file>`` / ``themes <name|url|file> ...``.

        A bare name is a valid alias, and ``default`` is the one
        structurizr-java defines. A quoted value that is not a URL is a
        theme file, inlined where it is declared (PP-199).
        """
        keyword = self._advance()
        themes = ws.views.configuration.themes
        # Bounded to the keyword's own line: an unquoted name is an IDENT,
        # and without this the next statement would be swallowed as a theme.
        while self._match(STRING, IDENT) and self._peek().line == keyword.line:
            token = self._advance()
            value = token.text
            if not value:
                continue
            if token.type == IDENT:
                if value.lower() == self._DEFAULT_THEME_NAME:
                    themes.append(self._DEFAULT_THEME_URL)
                else:
                    self._warn(
                        f"unknown theme name {value!r}; only 'default' and "
                        "URLs are supported",
                        line=token.line,
                        column=token.column,
                        end_column=token.end_column,
                        code="unknown-theme",
                    )
                continue
            if "://" in value:
                themes.append(value)
            else:
                self._inline_file_theme(ws, value, token)

    def _inline_file_theme(self, ws: Workspace, target: str, token: Token) -> None:
        """Copy a theme file's styles into the workspace, as upstream does.

        structurizr-java inlines a file theme rather than referencing it
        (``ThemeUtils.inlineAllStylesFromTheme``): its styles join the
        workspace's own, and every relative icon becomes a ``data:`` URI.
        The result needs no network and no file server, and a JSON export
        carries the styles rather than a path nothing else can resolve.

        One deliberate difference: upstream merges at the point the
        ``theme`` line appears, so order decides who wins. Here a file
        theme is held apart (``Configuration.theme_file_styles``) and
        applied like a fetched one — before the workspace's own styles,
        which always win — so URL and file themes follow one rule, and
        lint does not report a theme's unused tags as the author's.

        Upstream throws on a missing or broken file. Here it fails soft,
        like every other construct this parser cannot use: a diagnostic,
        and the diagram renders without the theme.
        """
        where = {
            "line": token.line,
            "column": token.column,
            "end_column": token.end_column,
        }
        if self._base_dir is None:
            self._warn(
                f"theme file {target!r} needs a file context; parse from a "
                "file instead of a string",
                code="theme-not-found",
                **where,
            )
            return
        path = ((self._dir_for(token.line) or self._base_dir) / target).resolve()
        try:
            styles = load_theme_file(path)
        except OSError:
            self._warn(
                f"theme file not found: {target!r} ({path})",
                code="theme-not-found",
                **where,
            )
            return
        except ThemeLoadError as exc:
            self._warn(
                f"theme file {target!r} is not a valid theme: {exc}",
                code="invalid-theme",
                **where,
            )
            return
        inlined = ws.views.configuration.theme_file_styles
        inlined.element_styles.extend(styles.element_styles)
        inlined.relationship_styles.extend(styles.relationship_styles)

    def _style_icon(self, value: str, token: Token) -> str:
        """An element style's ``icon``, with a file embedded (PP-232).

        As upstream's ``ElementStyleParser.parseIcon``: a URL or ``data:``
        URI stands as written, and anything else is a file relative to the
        one the style is written in (an ``!include``-d fragment included),
        read into a ``data:`` URI so every surface can draw it with no file
        server. Upstream throws on a missing file; here it is a warning and
        the box draws without the icon.
        """
        if not value or value.startswith(("http://", "https://", "data:")):
            return value
        where = {
            "line": token.line,
            "column": token.column,
            "end_column": token.end_column,
        }
        origin, _ = self._source_map.resolve(token.line)
        directory = origin.parent if origin is not None else self._dir_for(token.line)
        if directory is None:
            self._warn(
                f"icon file {value!r} needs a file context; parse from a file "
                "instead of a string",
                code="icon-not-found",
                **where,
            )
            return ""
        path = (directory / value).resolve()
        if not path.is_file():
            self._warn(
                f"icon file not found: {value!r} ({path})",
                code="icon-not-found",
                **where,
            )
            return ""
        embedded = file_data_uri(path)
        if embedded is None:
            self._warn(
                f"icon file {value!r} is not a supported image (PNG, JPEG, "
                f"GIF, SVG or WebP, up to {MAX_ICON_BYTES // 1024} KB)",
                code="icon-not-found",
                **where,
            )
            return ""
        return embedded

    def _parse_branding(self, ws: Workspace) -> None:
        """Parse ``branding { logo <url> font <name> [url] }``."""
        if not self._match(LBRACE):
            return
        self._expect(LBRACE)
        branding = ws.views.configuration.branding or Branding()
        while not self._match(RBRACE, EOF):
            if not self._match(IDENT):
                self._advance()
                continue
            kw = self._advance().value.lower()
            if kw == "logo":
                branding.logo = self._optional_string()
            elif kw == "font":
                branding.font = Font(
                    name=self._optional_string(), url=self._optional_string()
                )
        self._expect(RBRACE)
        ws.views.configuration.branding = branding

    def _parse_terminology(self, ws: Workspace) -> None:
        """Parse ``terminology { <element kind> <label> ... }``."""
        if not self._match(LBRACE):
            return
        self._expect(LBRACE)
        terminology = ws.views.configuration.terminology
        while not self._match(RBRACE, EOF):
            if not self._match(IDENT):
                self._advance()
                continue
            kw = self._advance().value.lower()
            attr = _TERMINOLOGY_FIELDS.get(kw)
            value = self._optional_string()
            if attr and value:
                setattr(terminology, attr, value)
        self._expect(RBRACE)

    def _parse_styles(self, ws: Workspace) -> None:
        """Parse a views-level ``styles`` block into the view configuration.

        Supports ``element "Tag" { ... }`` and ``relationship "Tag" { ... }``
        rules; unknown rule kinds and properties are skipped.
        """
        self._advance()  # consume 'styles'
        if not self._match(LBRACE):
            return
        self._expect(LBRACE)
        styles = ws.views.configuration.styles
        while not self._match(RBRACE, EOF):
            kw = self._peek_value().lower() if self._match(IDENT) else ""
            if kw == "element":
                self._advance()
                style = ElementStyle(tag=self._optional_string())
                variants = self._parse_element_style_body(style)
                styles.element_styles.append(style)
                styles.element_styles.extend(variants)
            elif kw == "relationship":
                self._advance()
                rel_style = RelationshipStyle(tag=self._optional_string())
                rel_variants = self._parse_relationship_style_body(rel_style)
                styles.relationship_styles.append(rel_style)
                styles.relationship_styles.extend(rel_variants)
            else:
                self._advance()
        self._expect(RBRACE)

    def _style_value(self) -> str:
        """Consume and return one style property value token, if present."""
        if self._match(COLOR, STRING):
            return self._advance().text
        if self._match(IDENT, NUMBER):
            return self._advance().value
        return ""

    def _parse_element_style_body(self, style: ElementStyle) -> list[ElementStyle]:
        """Parse an element style block; returns light/dark variant styles."""
        variants: list[ElementStyle] = []
        if not self._match(LBRACE):
            return variants
        self._expect(LBRACE)
        while not self._match(RBRACE, EOF):
            if not self._match(IDENT):
                self._advance()
                continue
            prop_token = self._advance()
            prop = prop_token.value.lower()
            if prop == "properties" and self._match(LBRACE):
                # A style is a PropertyHolder upstream (`AbstractStyle`), so
                # this is the documented place for anything the language
                # itself has no keyword for — see `c4studio.legend`.
                style.properties.update(self._parse_properties_block())
                continue
            if prop in ("light", "dark") and self._match(LBRACE):
                variant = ElementStyle(
                    tag=style.tag,
                    color_scheme=(
                        ColorScheme.LIGHT if prop == "light" else ColorScheme.DARK
                    ),
                )
                variants.append(variant)
                variants.extend(self._parse_element_style_body(variant))
                continue
            value = self._style_value()
            if prop == "background":
                style.background = value
            elif prop in ("color", "colour"):
                style.color = value
            elif prop == "stroke":
                style.stroke = value
            elif prop == "strokewidth" and value.isdigit():
                style.stroke_width = int(value)
            elif prop == "shape":
                style.shape = _SHAPE_MAP.get(value.lower())
            elif prop == "border":
                style.border = _BORDER_MAP.get(value.lower())
            elif prop == "icon":
                style.icon_source = value
                style.icon = self._style_icon(value, prop_token)
            elif prop == "iconposition":
                style.icon_position = _ICON_POSITION_MAP.get(value.lower())
            elif prop == "fontsize" and value.isdigit():
                style.font_size = int(value)
            elif prop == "opacity" and value.isdigit():
                style.opacity = int(value)
            elif prop == "width" and value.isdigit():
                style.width = int(value)
            elif prop == "height" and value.isdigit():
                style.height = int(value)
            elif prop == "metadata":
                style.metadata = value.lower() == "true"
            elif prop == "description":
                style.description = value.lower() == "true"
            # The value token has been consumed either way; what is left is
            # deciding whether to say something about the property name.
            if prop not in _ELEMENT_STYLE_PROPS:
                self._warn(
                    f"unknown element style property {prop!r} "
                    f"on tag {style.tag!r}; ignored",
                    line=prop_token.line,
                    code="unknown-style-property",
                    column=prop_token.column,
                    end_column=prop_token.end_column,
                )
            elif prop in _UNPAINTED_ELEMENT_STYLE_PROPS:
                self._warn(
                    f"element style property {prop!r} on tag {style.tag!r} "
                    "is parsed and exported but not drawn by any renderer",
                    line=prop_token.line,
                    code="ignored-style-property",
                    column=prop_token.column,
                    end_column=prop_token.end_column,
                )
        self._expect(RBRACE)
        return variants

    def _parse_relationship_style_body(
        self, style: RelationshipStyle
    ) -> list[RelationshipStyle]:
        """Parse a relationship style block; returns light/dark variants."""
        variants: list[RelationshipStyle] = []
        if not self._match(LBRACE):
            return variants
        self._expect(LBRACE)
        while not self._match(RBRACE, EOF):
            if not self._match(IDENT):
                self._advance()
                continue
            prop = self._advance().value.lower()
            if prop == "properties" and self._match(LBRACE):
                style.properties.update(self._parse_properties_block())
                continue
            if prop in ("light", "dark") and self._match(LBRACE):
                variant = RelationshipStyle(
                    tag=style.tag,
                    color_scheme=(
                        ColorScheme.LIGHT if prop == "light" else ColorScheme.DARK
                    ),
                )
                variants.append(variant)
                variants.extend(self._parse_relationship_style_body(variant))
                continue
            value = self._style_value()
            if prop in ("color", "colour"):
                style.color = value
            elif prop == "thickness" and value.isdigit():
                style.thickness = int(value)
            elif prop == "width" and value.isdigit():
                style.width = int(value)
            elif prop == "fontsize" and value.isdigit():
                style.font_size = int(value)
            elif prop == "dashed":
                style.dashed = value.lower() == "true"
            elif prop == "style":
                style.style = _LINE_STYLE_MAP.get(value.lower())
            elif prop == "routing":
                style.routing = _ROUTING_MAP.get(value.lower())
            elif prop == "jump":
                style.jump = value.lower() == "true"
            elif prop == "position" and value.isdigit():
                style.position = int(value)
            elif prop == "opacity" and value.isdigit():
                style.opacity = int(value)
            elif prop == "metadata":
                style.metadata = value.lower() == "true"
            elif prop == "description":
                style.description = value.lower() == "true"
        self._expect(RBRACE)
        return variants

    def _parse_view(self, view_type: ViewType) -> View:
        self._advance()  # consume keyword
        element_id = ""
        if view_type in (ViewType.SYSTEM_LANDSCAPE, ViewType.CUSTOM):
            pass  # unscoped views; the first token is the key
        elif self._match(WILDCARD):
            self._advance()  # deployment scope "*" means unscoped
        elif self._match(IDENT):
            raw_id = self._advance().value
            element_id = self._id_map.get(raw_id, raw_id)
        environment = ""
        if view_type == ViewType.DEPLOYMENT:
            # deployment <scope> <environment> [key] [title] [description]
            if self._match(STRING):
                environment = self._advance().text
            elif self._match(IDENT):
                environment = self._advance().value
                # An identifier here may name a deploymentEnvironment
                # rather than be the environment's own name, which is how
                # upstream resolves it too.
                environment = self._env_aliases.get(environment, environment)
        key = ""
        if self._match(IDENT):
            key = self._advance().value
        elif self._match(STRING):
            key = self._advance().text
        title = self._optional_string()
        description = self._optional_string()
        view = View(
            type=view_type,
            key=key or element_id or environment,
            element_id=element_id,
            title=title,
            description=description,
            environment=environment,
        )
        if self._match(LBRACE):
            self._expect(LBRACE)
            self._step_order = 0
            self._parallel_order = None
            while not self._match(RBRACE, EOF):
                self._guard(lambda: self._parse_view_item(view))
            self._expect(RBRACE)
        return view

    def _parse_image_view(self) -> View:
        """Parse ``image <*|element> [key] { <source keywords> }``.

        Body keywords: ``plantuml``/``mermaid``/``image`` with a
        source, ``kroki <format> <source>``, and ``title``. A source that is
        a file path must be quoted.
        """
        self._advance()  # consume 'image'
        element_id = ""
        if self._match(WILDCARD):
            self._advance()
        elif self._match(IDENT):
            raw_id = self._advance().value
            element_id = self._id_map.get(raw_id, raw_id)
        key = ""
        if self._match(IDENT):
            key = self._advance().value
        elif self._match(STRING):
            key = self._advance().text
        view = View(
            type=ViewType.IMAGE,
            key=key or element_id or "image",
            element_id=element_id,
        )
        if self._match(LBRACE):
            self._expect(LBRACE)
            while not self._match(RBRACE, EOF):
                if not self._match(IDENT):
                    self._advance()
                    continue
                kw = self._advance().value.lower()
                if kw in ("plantuml", "mermaid", "image"):
                    view.content = self._optional_string()
                    view.content_type = kw
                elif kw == "kroki":
                    fmt = self._optional_ident()
                    view.content = self._optional_string()
                    view.content_type = f"kroki/{fmt}" if fmt else "kroki"
                elif kw == "title":
                    view.title = self._optional_string()
            self._expect(RBRACE)
        return view

    def _parse_filtered_view(self) -> View:
        """Parse ``filtered <baseKey> <include|exclude> <tags> [key] [title]``.

        Tags may be a single identifier or a quoted comma-separated list.
        """
        self._advance()  # consume 'filtered'
        base_key = ""
        if self._match(IDENT):
            base_key = self._advance().value
        elif self._match(STRING):
            base_key = self._advance().text

        mode = FilterMode.INCLUDE
        if self._match(IDENT):
            raw_mode = self._advance().value.lower()
            if raw_mode == "exclude":
                mode = FilterMode.EXCLUDE

        tags: list[str] = []
        if self._match(STRING):
            raw_tags = self._advance().text
            tags = [t.strip() for t in raw_tags.split(",") if t.strip()]
        elif self._match(IDENT):
            tags = [self._advance().value]

        key = ""
        if self._match(IDENT):
            key = self._advance().value
        elif self._match(STRING):
            key = self._advance().text
        title = self._optional_string()
        description = self._optional_string()
        if self._match(LBRACE):
            self._skip_block()

        return View(
            type=ViewType.FILTERED,
            key=key or f"{base_key}_{mode.value.lower()}",
            title=title,
            description=description,
            base_view_key=base_key,
            filter_mode=mode,
            filter_tags=tags,
        )

    def _parse_view_item(self, view: View) -> None:
        tok = self._peek()
        if tok.type == BANG:
            self._parse_directive("view")
            return
        # Dynamic views list ordered interaction steps: `a -> b "description"`.
        # Steps are stored as RelationshipViews whose id encodes the
        # endpoints (`src__dst`) and whose order is the 1-based step number.
        if (
            view.type == ViewType.DYNAMIC
            and tok.type == IDENT
            and self._lookahead_is_arrow()
        ):
            raw_src = self._advance().value
            self._expect(ARROW)
            raw_dst = self._expect(IDENT).value
            description = self._optional_string()
            self._optional_string()  # optional technology, not stored
            if self._match(LBRACE):
                self._skip_block()  # step metadata block, not stored
            src = self._id_map.get(raw_src, raw_src)
            dst = self._id_map.get(raw_dst, raw_dst)
            if self._parallel_order is None:
                self._step_order += 1
                order = self._step_order
            else:
                order = self._parallel_order
            view.relationship_views.append(
                RelationshipView(
                    id=f"{src}__{dst}",
                    description=description,
                    order=str(order),
                )
            )
            return
        if tok.type == IDENT:
            kw = tok.value.lower()
            if kw == "include":
                line = self._advance().line
                if self._capture_expression_line(view, "include", line):
                    return
                # Any mix on one line, as upstream: `include * extra`.
                while self._peek().line == line:
                    if self._match(WILDCARD):
                        self._advance()
                        view.include_all = True
                    elif self._match(IDENT):
                        view.included_ids.extend(self._idents_on_line(line))
                    else:
                        break
                return
            if kw == "exclude":
                line = self._advance().line
                if self._capture_expression_line(view, "exclude", line):
                    return
                view.excluded_ids.extend(self._idents_on_line(line))
                return
            if kw == "autolayout":
                # autoLayout [direction] [rankSeparation] [nodeSeparation]
                line = self._advance().line
                direction_str = ""
                if self._match(IDENT) and self._peek().line == line:
                    direction_str = self._advance().value.lower()
                rank_dir = _RANK_DIRECTION_MAP.get(
                    direction_str, RankDirection.TOP_BOTTOM
                )
                layout = AutomaticLayout(rank_direction=rank_dir)
                if self._match(NUMBER) and self._peek().line == line:
                    layout.rank_separation = int(self._advance().value)
                if self._match(NUMBER) and self._peek().line == line:
                    layout.node_separation = int(self._advance().value)
                view.auto_layout = layout
                return
            if kw == "title":
                self._advance()
                view.title = self._optional_string()
                return
            if kw == "description":
                self._advance()
                view.description = self._optional_string()
                return
            if kw == "default":
                self._advance()
                self._default_view_key = view.key
                return
            if kw == "properties":
                self._advance()
                view.properties.update(self._parse_properties_block())
                return
            if kw == "animation":
                self._advance()
                if self._match(LBRACE):
                    self._parse_animation(view)
                return
            if kw == "parallel" and view.type == ViewType.DYNAMIC:
                self._advance()
                self._parse_parallel(view)
                return
            if kw == "papersize":
                token = self._advance()
                raw = self._style_value()
                size = _PAPER_SIZES.get(raw.lower())
                if size is None:
                    self._warn(
                        f"unknown paperSize {raw!r}; ignored",
                        line=token.line,
                        column=token.column,
                        end_column=token.end_column,
                        code="unknown-paper-size",
                    )
                else:
                    view.paper_size = size
                return
        # Never a bare `advance()`: an unknown *block* dropped token by
        # token leaves its closing brace to be read as the end of this
        # view, taking every statement after it with it. That is what
        # `parallel` used to do (PP-186).
        self._skip_unknown(f"{view.type.value} view")

    def _parse_parallel(self, view: View) -> None:
        """Parse ``parallel { … }``: every step inside shares one number.

        Upstream's dynamic views number a parallel block's steps alike, so
        the viewer shows them as one moment in the sequence rather than
        several.
        """
        if not self._match(LBRACE):
            return
        self._expect(LBRACE)
        self._step_order += 1
        self._parallel_order = self._step_order
        while not self._match(RBRACE, EOF):
            self._parse_view_item(view)
        self._expect(RBRACE)
        self._parallel_order = None

    def _parse_animation(self, view: View) -> None:
        """Parse ``animation { <ids...> ... }`` — one step per line."""
        self._expect(LBRACE)
        while not self._match(RBRACE, EOF):
            if self._match(IDENT):
                ids = self._idents_on_line(self._peek().line)
                if ids:
                    view.animations.append(
                        Animation(order=len(view.animations) + 1, element_ids=ids)
                    )
            else:
                self._advance()
        self._expect(RBRACE)

    def _skip_unknown(self, scope: str) -> None:
        """Skip an unrecognised construct without consuming its scope.

        A bare ``advance()`` is not enough when the construct opens a block:
        its tokens are dropped one at a time until its closing brace, which
        the enclosing loop then reads as the end of *its* block, silently
        discarding everything after it. Unknown blocks are therefore skipped
        whole, brace-balanced, and reported — the same contract the parser
        applies to unsupported directives.

        Args:
            scope: Enclosing construct, named in the warning for context.
        """
        tok = self._advance()
        if self._match(LBRACE):
            self._skip_block()
            self._warn(
                f"skipped unsupported block {tok.value!r} in {scope}",
                line=tok.line,
                column=tok.column,
                end_column=tok.end_column,
                code="unsupported-block",
            )
            return
        self._warn(
            f"skipped unexpected {tok.value!r} in {scope}",
            line=tok.line,
            column=tok.column,
            end_column=tok.end_column,
            code="unexpected-token",
        )

    def _skip_construct(self, scope: str) -> None:
        """Skip a whole construct from its keyword, block included.

        :meth:`_skip_unknown` handles the ``keyword {`` shape, where the
        brace follows immediately. This handles the general one, where a
        name and other arguments sit between — ``group "Team" {`` — by
        consuming the statement's own line and then, if it opened a block,
        the block.

        Same contract either way, and the one `CLAUDE.md` states: a skipped
        construct must never consume its enclosing scope.
        """
        start = self._peek()
        while not self._match(EOF):
            if self._match(LBRACE):
                self._skip_block()
                break
            if self._peek().line != start.line:
                break
            self._advance()
        self._warn(
            f"skipped unsupported {start.value!r} in {scope}",
            line=start.line,
            column=start.column,
            end_column=start.end_column,
            code="unsupported-block",
        )

    def _skip_block(self) -> None:
        self._expect(LBRACE)
        depth = 1
        while depth > 0 and not self._match(EOF):
            tok = self._advance()
            if tok.type == LBRACE:
                depth += 1
            elif tok.type == RBRACE:
                depth -= 1

    def _find_deployment_node(
        self, ws: Workspace, parent_id: str | None
    ) -> DeploymentNode | None:
        if parent_id is None:
            return None
        return _search_deployment_nodes(ws.deployment_nodes, parent_id)

    def _find_system(
        self, ws: Workspace, parent_id: str | None
    ) -> SoftwareSystem | None:
        if parent_id is None:
            return None
        for s in ws.software_systems:
            if s.id == parent_id:
                return s
        return None

    def _find_container(self, ws: Workspace, parent_id: str | None) -> Container | None:
        if parent_id is None:
            return None
        for s in ws.software_systems:
            for c in s.containers:
                if c.id == parent_id:
                    return c
        return None


def _search_deployment_nodes(
    nodes: list[DeploymentNode], target_id: str
) -> DeploymentNode | None:
    for node in nodes:
        if node.id == target_id:
            return node
        found = _search_deployment_nodes(node.children, target_id)
        if found is not None:
            return found
    return None


# ---------------------------------------------------------------------------
# !include preprocessing
# ---------------------------------------------------------------------------

SourceOverlay = Mapping[Path, str]
"""Resolved absolute paths mapped to text standing in for the file on disk.

The seam an editor needs: a fragment is not a valid workspace on its own,
so checking an unsaved buffer means parsing its *root* with the buffer
substituted for one of the files the root includes. Diagnostics still come
back attributed to the fragment, because ``SourceMap`` already maps
flattened lines to their origin file.

A first, narrow increment of the ``SourceResolver`` idea in
``docs/roadmap.md``: enough to type-check a buffer, without committing to
a full read-through-a-protocol rewrite of include handling.
"""

_INCLUDE_RE = re.compile(
    r'^[ \t]*!include[ \t]+(?P<target>"[^"]+"|\S+)[ \t]*$', re.MULTILINE
)

#: `!docs <path> [importer]`, `!adrs` and `!decisions` likewise, with an
#: optional `{` opening an `exclude` block (PP-330).
_DOCS_RE = re.compile(
    r'^[ \t]*!(?P<kind>docs|adrs|decisions)[ \t]+(?P<target>"[^"]+"|[^\s{]+)'
    r"(?:[ \t]+(?P<importer>[^\s{]+))?[ \t]*(?P<brace>\{)?[ \t]*$",
    re.MULTILINE | re.IGNORECASE,
)

#: `workspace extends <file|url> {` — the brace on the same line, as every
#: example upstream writes it.
_EXTENDS_RE = re.compile(
    r'^[ \t]*workspace[ \t]+extends[ \t]+(?P<target>"[^"]+"|[^\s{]+)[ \t]*\{[ \t]*$',
    re.IGNORECASE | re.MULTILINE,
)

#: The first `workspace` statement, extending or not.
_WORKSPACE_RE = re.compile(r"^[ \t]*workspace\b", re.IGNORECASE | re.MULTILINE)


@dataclass(frozen=True)
class _Extends:
    """How a ``workspace extends`` source was spliced (PP-210).

    Attributes:
        boundary: First flattened line of the extending file's own body;
            everything before it came from the base workspace (or its own
            base, for a chain).
        parts: ``(first flattened line, workspace file directory)`` per
            spliced workspace, in order, for resolving relative paths.
    """

    boundary: int
    parts: tuple[tuple[int, Path], ...]

    def dir_for(self, line: int) -> Path:
        starts = [start for start, _ in self.parts]
        index = max(bisect.bisect_right(starts, line) - 1, 0)
        return self.parts[index][1]


def _splice_extends(
    source: str,
    base_dir: Path | None,
    origin: Path | None,
    source_map: SourceMap,
    warnings_out: list[tuple[int, str, str]],
    overlay: SourceOverlay | None = None,
    stack: tuple[Path, ...] = (),
) -> tuple[str, _Extends | None]:
    """Expand includes, splicing in the base of a ``workspace extends``.

    Upstream parses the base workspace and then carries on parsing the
    extending file into it, with the base's identifiers and constants in
    scope. A line-based splice gets the same from one parser: the base's
    flattened text with its closing brace removed, then the extending
    file's with its header blanked, so one workspace block holds both and
    the source map still names the right file for every line.

    Only a local DSL base is spliced. A URL is not fetched — opening a
    model must not make this machine call a host the file names — and a
    JSON base is not read; either is reported, and the extending file is
    parsed on its own.

    Returns:
        The flattened text, and how it was spliced (``None`` when the
        source extends nothing).

    Raises:
        ParseError: If there is no file context, the base does not exist,
            or the bases form a cycle.
    """
    source = _clean(source)
    lines = source.split("\n")
    first = _WORKSPACE_RE.search(source)
    header = _EXTENDS_RE.match(source, first.start()) if first is not None else None
    if header is None:
        flat, _ = _expand_includes(
            source,
            base_dir,
            stack,
            origin=origin,
            source_map=source_map,
            overlay=overlay,
        )
        return flat, None

    index = source.count("\n", 0, header.start())
    target = header.group("target").strip('"')

    def standalone(message: str) -> tuple[str, None]:
        warnings_out.append((index + 1, message, "unsupported-extends"))
        lines[index] = "workspace {"
        flat, _ = _expand_includes(
            "\n".join(lines),
            base_dir,
            stack,
            origin=origin,
            source_map=source_map,
            overlay=overlay,
        )
        return flat, None

    if re.match(r"https?://", target, re.IGNORECASE):
        return standalone(
            f"workspace extends {target}: a base workspace is not fetched from a "
            "URL; parsed without it"
        )
    if target.lower().endswith(".json"):
        return standalone(
            f"workspace extends {target}: extending a JSON workspace is not "
            "supported; parsed without it"
        )
    if base_dir is None:
        raise ParseError(
            f"workspace extends {target!r} requires a file context; "
            "parse from a file instead of a string",
            line=index + 1,
            path=origin,
        )
    base = (base_dir / target).resolve()
    if base in stack or base == origin:
        chain = " -> ".join(str(p) for p in (*stack, origin, base) if p is not None)
        raise ParseError(
            f"Circular workspace extends: {chain}", line=index + 1, path=origin
        )
    text = overlay.get(base) if overlay is not None else None
    if text is None:
        if not base.is_file():
            raise ParseError(
                f"workspace extends target not found: {base}",
                line=index + 1,
                path=origin,
            )
        text = _read_source(base)

    ancestry = (*stack, *((origin,) if origin is not None else ()))
    base_flat, inner = _splice_extends(
        text, base.parent, base, source_map, warnings_out, overlay, ancestry
    )
    # The base's own closing brace would end the workspace before the
    # extension's body; the extending file's closes it instead.
    close = base_flat.rfind("}")
    if close >= 0:
        base_flat = base_flat[:close] + " " + base_flat[close + 1 :]
    start = base_flat.count("\n") + 2
    lines[index] = ""
    ext_flat, _ = _expand_includes(
        "\n".join(lines),
        base_dir,
        stack,
        origin=origin,
        source_map=source_map,
        flat_line=start,
        overlay=overlay,
    )
    parts = (inner.parts if inner is not None else ((1, base.parent),)) + (
        (start, base_dir),
    )
    boundary = inner.boundary if inner is not None else start
    return base_flat + "\n" + ext_flat, _Extends(boundary, parts)


def _expand_includes(
    source: str,
    base_dir: Path | None,
    stack: tuple[Path, ...],
    origin: Path | None = None,
    source_map: SourceMap | None = None,
    flat_line: int = 1,
    overlay: SourceOverlay | None = None,
) -> tuple[str, int]:
    """Replace ``!include <path>`` lines with the referenced file contents.

    Paths are resolved relative to the including file's directory and may
    themselves contain further includes. Used before tokenising so the
    parser only ever sees a single flattened source.

    Expansion is line-based so ``source_map`` can record which file each
    flattened line came from: without that, a problem inside an included
    fragment is reported against a line of the including file.

    Args:
        source: DSL text possibly containing ``!include`` lines.
        base_dir: Directory relative paths resolve against; ``None`` when
            parsing a bare string, in which case any ``!include`` is an
            error.
        stack: Chain of files already being expanded, for cycle detection.
        origin: File ``source`` was read from, recorded in the map.
        source_map: Collects the flattened-line to origin-line runs.
        flat_line: 1-based line the expanded output starts at.
        overlay: Text to use in place of what is on disk, by resolved
            path. Consulted before the filesystem, so an editor can check
            an unsaved buffer — including one for a file that does not
            exist yet.

    Returns:
        The flattened text and the next free flattened line number.

    Raises:
        ParseError: If there is no file context, the target does not exist,
            or the includes form a cycle.
    """
    out: list[str] = []
    lines = _clean(source).split("\n")
    run_open = False

    for index, line in enumerate(lines):
        match = _INCLUDE_RE.match(line)
        if match is None:
            if source_map is not None and not run_open:
                source_map.add(flat_line + len(out), origin, index + 1)
                run_open = True
            out.append(line)
            continue

        # An include splices another file in place of this line, so the
        # current run ends here and a fresh one starts after the splice.
        run_open = False
        target = match.group("target").strip('"')
        if base_dir is None:
            raise ParseError(
                f"!include {target!r} requires a file context; "
                "parse from a file instead of a string",
                line=index + 1,
                path=origin,
            )
        included = (base_dir / target).resolve()
        if included in stack:
            chain = " -> ".join(str(p) for p in (*stack, included))
            raise ParseError(f"Circular !include: {chain}", line=index + 1, path=origin)
        # The overlay wins over the filesystem, and is checked before
        # existence: a fragment the user has typed but not yet saved has
        # no file to find.
        text = overlay.get(included) if overlay is not None else None
        if text is None:
            if not included.is_file():
                raise ParseError(
                    f"!include target not found: {included}",
                    line=index + 1,
                    path=origin,
                )
            text = _read_source(included)
        expanded, _ = _expand_includes(
            text,
            included.parent,
            (*stack, included),
            origin=included,
            source_map=source_map,
            flat_line=flat_line + len(out),
            overlay=overlay,
        )
        out.extend(expanded.split("\n"))

    return "\n".join(out), flat_line + len(out)


# ---------------------------------------------------------------------------
# !script stripping and !const/!var substitution (preprocessing)
# ---------------------------------------------------------------------------

_SCRIPT_RE = re.compile(r"^[ \t]*!script\b[^\n{]*\{", re.MULTILINE)

_CONST_RE = re.compile(
    r"^[ \t]*!(?P<kind>const|constant|var)[ \t]+"
    r'(?P<name>"[^"]+"|\S+)[ \t]+'
    r'(?P<value>"""[ \t]*\n(?:[^\n]*\n)*?[^\n]*"""|"(?:[^"\\]|\\.)*"|\S+)[ \t]*$',
    re.MULTILINE,
)

_PLACEHOLDER_RE = re.compile(r"\$\{([A-Za-z0-9_.\-]+)\}")


#: What may hide a brace in a script: a string on one line, a triple-quoted
#: one, or a comment. An apostrophe in a comment opens nothing.
_SCRIPT_PART_RE = re.compile(
    r"//[^\n]*|/\*.*?\*/|"
    r'"""(?:[^\\]|\\.)*?"""|\'\'\'(?:[^\\]|\\.)*?\'\'\'|'
    r'"(?:[^"\\\n]|\\.)*"|'
    r"'(?:[^'\\\n]|\\.)*'|"
    r"(?P<open>\{)|(?P<close>\})",
    re.DOTALL,
)

#: Upstream ends an inline script at a line holding nothing but a brace.
_SCRIPT_END_RE = re.compile(r"^[ \t]*\}[ \t]*$", re.MULTILINE)


def _script_end(source: str, start: int) -> int:
    """Where the script whose body begins at ``start`` ends, brace included."""
    depth = 1
    for part in _SCRIPT_PART_RE.finditer(source, start):
        if part.lastgroup == "open":
            depth += 1
        elif part.lastgroup == "close":
            depth -= 1
            if depth == 0:
                return part.end()
    # The braces do not balance, so read it as upstream would.
    end = _SCRIPT_END_RE.search(source, start)
    return end.end() if end is not None else len(source)


def _strip_scripts(source: str, warnings_out: list[tuple[int, str, str]]) -> str:
    """Remove ``!script <lang> { ... }`` blocks, recording a warning each.

    Script bodies are foreign syntax (Groovy/Kotlin/JS) whose strings may
    contain unbalanced braces, so they are removed textually, before
    tokenising, by a brace counter that knows strings and comments.
    """
    result = source
    while True:
        match = _SCRIPT_RE.search(result)
        if match is None:
            return result
        pos = _script_end(result, match.end())
        line = result.count("\n", 0, match.start()) + 1
        warnings_out.append(
            (
                line,
                "unsupported directive '!script' ignored (body skipped)",
                "unsupported-directive",
            )
        )
        # Replace the block with as many blank lines as it occupied: every
        # later line number (and the include source map) depends on the
        # preprocessing passes not shifting anything.
        removed = result[match.start() : pos]
        result = result[: match.start()] + "\n" * removed.count("\n") + result[pos:]


def _apply_constants(source: str) -> str:
    """Collect ``!const``/``!var`` definitions and substitute ``${NAME}``.

    In the order written, as structurizr-java does: a definition may use
    the names before it, and a variable given a second value has the first
    one up to that line. A constant cannot be redefined, nor share a name
    with a variable. An unknown ``${...}`` is left as it is, except that a
    name only defined further down is accepted, which upstream does not do.

    Raises:
        ParseError: If a constant is redefined; it carries the line.
    """
    values: dict[str, str] = {}
    constants: set[str] = set()

    def substitute(text: str) -> str:
        return _PLACEHOLDER_RE.sub(lambda m: values.get(m.group(1), m.group(0)), text)

    out: list[str] = []
    done = 0
    for match in _CONST_RE.finditer(source):
        out.append(substitute(source[done : match.start()]))
        done = match.end()
        kind = match.group("kind")
        name = match.group("name").strip('"')
        raw = match.group("value")
        if raw.startswith('"""'):
            value = _text_block(raw)
        elif raw.startswith('"') and len(raw) > 1:
            # Escapes stay: the value goes back between quotes.
            value = raw[1:-1]
        else:
            value = raw
        line = source.count("\n", 0, match.start("kind")) + 1
        is_const = kind in ("const", "constant")
        if name in constants:
            raise ParseError(f"Cannot redefine constant {name!r} (!{kind})", line=line)
        if is_const and name in values:
            raise ParseError(
                f"Cannot define constant {name!r}: a variable with that name exists",
                line=line,
            )
        values[name] = substitute(value)
        if is_const:
            constants.add(name)
        # A text block spans lines; keep them, or every diagnostic below
        # the definition would point a few lines too high.
        out.append("\n" * raw.count("\n"))
    if not values:
        return source
    out.append(substitute(source[done:]))
    return substitute("".join(out))


def _clean(text: str) -> str:
    """Text as the parser reads it: no byte order mark, and ``\\n`` line ends."""
    return text.removeprefix("\ufeff").replace("\r\n", "\n")


def _read_source(path: Path) -> str:
    """Read a DSL file.

    Raises:
        ParseError: If it is not UTF-8 text.
    """
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise ParseError(f"not a utf-8 text file: {error}", path=path) from error


def parse_dsl(
    source: str,
    base_dir: str | Path | None = None,
    path: str | Path | None = None,
    *,
    overlay: SourceOverlay | None = None,
) -> Workspace:
    """Parse a Structurizr DSL string and return a Workspace.

    Args:
        source: The DSL text.
        base_dir: Directory that ``!include``, ``!docs`` and ``!adrs``
            paths resolve against (directives in included fragments resolve
            against the root file's directory). When ``None`` (parsing a
            bare string), any of these directives raises
            :class:`ParseError`.
        path: File ``source`` was read from, so diagnostics can name it.
            ``None`` when parsing a bare string.
        overlay: Unsaved text to use in place of what is on disk, keyed by
            resolved path. Lets an editor check a buffer in the context of
            the workspace that includes it, rather than on its own — a
            fragment is not a valid workspace by itself, so checking one
            in isolation reports nothing useful.

    Raises:
        ParseError: Carrying the path and line of the problem.
    """
    resolved = Path(base_dir).resolve() if base_dir is not None else None
    root = Path(path).resolve() if path is not None else None
    source_map = SourceMap()
    preprocess_warnings: list[tuple[int, str, str]] = []
    flattened, extends = _splice_extends(
        source, resolved, root, source_map, preprocess_warnings, overlay
    )
    flattened = _strip_scripts(flattened, preprocess_warnings)

    try:
        flattened = _apply_constants(flattened)
        tokens = _tokenize(flattened)
        preprocess_warnings.extend(
            (tok.line, "a quote is missing its closing quote", "unterminated-string")
            for tok in tokens
            if tok.unterminated
        )
        # `!docs` and `!adrs` are handled by the parser, which knows what
        # they were written inside; stripping them here attached every one
        # of them to the workspace (PP-185).
        workspace = _Parser(
            tokens,
            source_map,
            base_dir=resolved,
            source_lines=flattened.split("\n"),
            extends=extends,
        ).parse()
    except ParseError as error:
        # Positions from the parser are flattened-source lines; resolve them
        # to the file the user actually has to edit.
        if error.line is not None and error.path is None:
            error.path, error.line = source_map.resolve(error.line)
        raise
    # Preprocessing runs before tokenising, so its positions are flattened
    # lines too and resolve through the same map.
    for line, message, code in preprocess_warnings:
        origin_path, origin_line = source_map.resolve(line)
        diagnostic = Diagnostic(
            message=message,
            severity=Severity.WARNING,
            path=origin_path,
            line=origin_line,
            code=code,
        )
        warnings.warn(str(diagnostic), UnsupportedFeatureWarning, stacklevel=2)
        workspace.diagnostics.append(diagnostic)
        workspace.parse_warnings.append(str(diagnostic))

    return workspace


def parse_dsl_file(path: str | Path) -> Workspace:
    """Read a .dsl file and parse it, resolving any ``!include`` directives."""
    path = Path(path).resolve()
    return parse_dsl(_read_source(path), base_dir=path.parent, path=path)


def collect_source_files(path: str | Path) -> list[Path]:
    """Return ``path`` plus every file it (transitively) ``!include``s.

    Best-effort: unreadable targets are skipped, a file that is not UTF-8
    is read as far as it can be, and cycles are ignored, so
    this is safe to call on sources that would fail to parse. Used by the
    web app to know which files to watch for live-reload.

    A target that is *declared but does not exist yet* is returned too,
    even though there is nothing to recurse into. Creating it is precisely
    what fixes the parse, and a caller watching mtimes cannot notice a file
    it was never told about — so omitting it makes "add the include, then
    create the fragment" a dead end.
    """
    root = Path(path).resolve()
    seen: set[Path] = set()
    ordered: list[Path] = []

    def visit(current: Path, workspace_dir: Path) -> None:
        if current in seen:
            return
        seen.add(current)
        ordered.append(current)
        try:
            text = current.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return
        # A base workspace is a file the model is built from, so editing it
        # must reload too; its own paths resolve from where it lives.
        extends = _EXTENDS_RE.search(text)
        if extends is not None:
            target = extends.group("target").strip('"')
            if not re.match(r"https?://", target, re.IGNORECASE):
                base = (current.parent / target).resolve()
                visit(base, base.parent)
        for match in _INCLUDE_RE.finditer(text):
            target = match.group("target").strip('"')
            included = (current.parent / target).resolve()
            if included.is_file():
                visit(included, workspace_dir)
            elif not included.exists() and included not in seen:
                seen.add(included)
                ordered.append(included)
        for match in _DOCS_RE.finditer(text):
            target = match.group("target").strip('"')
            directory = (workspace_dir / target).resolve()
            for doc in markdown_files(directory):
                if doc not in seen:
                    seen.add(doc)
                    ordered.append(doc)

    visit(root, root.parent)
    return ordered
