"""``!docs``, ``!adrs`` and ``!decisions``."""

from __future__ import annotations

from c4studio.languages.shared.docs import (
    DECISION_IMPORTERS,
    DOCUMENTATION_IMPORTERS,
    load_decisions,
    load_sections,
)
from c4studio.languages.structurizr.dsl.base import ParserBase
from c4studio.languages.structurizr.dsl.errors import ParseError
from c4studio.languages.structurizr.dsl.preprocess import DOCS_RE
from c4studio.languages.structurizr.dsl.tokens import EOF, LBRACE, RBRACE


class DocumentationParser(ParserBase):
    """Documentation and decision records, attached to what they sit in."""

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
        match = DOCS_RE.match(raw)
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
