"""The directives that change how the model reads, or add to it.

``ParserBase._parse_directive`` finds a handler by name, so a method
``_directive_<name>`` here is all a new directive needs.
"""

from __future__ import annotations

from typing import Any

from c4studio.languages.structurizr.dsl.expressions import (
    evaluate as evaluate_expression,
)
from c4studio.languages.structurizr.dsl.expressions import (
    parse_terms,
)
from c4studio.languages.structurizr.dsl.model import ModelParser
from c4studio.languages.structurizr.dsl.tokens import EOF, IDENT, LBRACE, RBRACE
from c4studio.models import (
    Relationship,
)


class DirectivesParser(ModelParser):
    """``!identifiers``, ``!impliedRelationships``, ``!element`` and the rest."""

    def _collect_expression_tokens(self, line: int) -> list[tuple[str, str]]:
        """Consume and return the raw expression tokens remaining on ``line``."""
        collected: list[tuple[str, str]] = []
        while not self._match(LBRACE, RBRACE, EOF) and self._peek().line == line:
            tok = self._advance()
            collected.append((tok.type, tok.value))
        return collected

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
