"""What every part of the parser stands on."""

from __future__ import annotations

import warnings
from collections.abc import Callable
from pathlib import Path
from typing import Any

from c4studio.diagnostics import Diagnostic, Severity
from c4studio.languages.structurizr.dsl.errors import (
    ParseError,
    UnsupportedFeatureWarning,
)
from c4studio.languages.structurizr.dsl.preprocess import Extends
from c4studio.languages.structurizr.dsl.sourcemap import SourceMap
from c4studio.languages.structurizr.dsl.tokens import (
    ARROW,
    BANG,
    COLOR,
    COMMA,
    DOT,
    EOF,
    EQUALS,
    IDENT,
    LBRACE,
    NUMBER,
    RBRACE,
    STRING,
    WILDCARD,
    Token,
)
from c4studio.models import (
    Relationship,
    View,
    Workspace,
)


class ParserBase:
    """The token stream, the state of a parse, and how one survives a mistake.

    A mistake costs its own statement: :meth:`_guard` records it and
    :meth:`_recover` finds the next one. A construct that is not supported
    is skipped whole, so it never consumes the scope around it.
    """

    def __init__(
        self,
        tokens: list[Token],
        source_map: SourceMap | None = None,
        base_dir: Path | None = None,
        source_lines: list[str] | None = None,
        extends: Extends | None = None,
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

    def _optional_ident(self) -> str:
        if self._match(IDENT):
            return self._advance().value
        return ""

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

    def _style_value(self) -> str:
        """Consume and return one style property value token, if present."""
        if self._match(COLOR, STRING):
            return self._advance().text
        if self._match(IDENT, NUMBER):
            return self._advance().value
        return ""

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
