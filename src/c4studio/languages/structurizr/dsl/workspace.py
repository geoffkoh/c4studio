"""The whole workspace, from its text."""

from __future__ import annotations

import warnings
from pathlib import Path

from c4studio.diagnostics import Diagnostic, Severity
from c4studio.languages.shared.implied import apply_implied_relationships
from c4studio.languages.structurizr.dsl.directives import DirectivesParser
from c4studio.languages.structurizr.dsl.documentation import DocumentationParser
from c4studio.languages.structurizr.dsl.errors import (
    ParseError,
    UnsupportedFeatureWarning,
)
from c4studio.languages.structurizr.dsl.preprocess import (
    SourceOverlay,
    apply_constants,
    read_source,
    splice_extends,
    strip_scripts,
)
from c4studio.languages.structurizr.dsl.sourcemap import SourceMap
from c4studio.languages.structurizr.dsl.tokens import (
    BANG,
    EOF,
    IDENT,
    LBRACE,
    RBRACE,
    STRING,
    tokenize,
)
from c4studio.languages.structurizr.dsl.views import ViewsParser
from c4studio.models import (
    User,
    Workspace,
)


class _Parser(DirectivesParser, DocumentationParser, ViewsParser):
    """The parser for a ``workspace``, put together from its parts."""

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
    flattened, extends = splice_extends(
        source, resolved, root, source_map, preprocess_warnings, overlay
    )
    flattened = strip_scripts(flattened, preprocess_warnings)

    try:
        flattened = apply_constants(flattened)
        tokens = tokenize(flattened)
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
    return parse_dsl(read_source(path), base_dir=path.parent, path=path)
