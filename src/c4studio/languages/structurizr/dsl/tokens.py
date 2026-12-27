"""The tokeniser: DSL text to tokens."""

from __future__ import annotations

import re
from dataclasses import dataclass

from c4studio.languages.structurizr.dsl.expressions import (
    unquote,
)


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


def text_block(raw: str) -> str:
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


def tokenize(text: str) -> list[Token]:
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
            value = '"' + text_block(raw) + '"'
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
