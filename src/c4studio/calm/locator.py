"""Where a JSON value sits in its text (PP-287).

``json.loads`` gives values but not positions, and a problem in a CALM
document is only useful to an editor with a line on it. :class:`Locator`
scans the text once and records where every value starts, keyed by its
JSON pointer, so any check that names a place in the parsed data can name
it in the file too.

The scanner only records positions; values still come from ``json.loads``.
It follows ``json.loads`` where the two could disagree: a duplicated key
keeps its last value, so it keeps the last position too. If the text is not
something it can scan, every lookup answers ``None`` rather than a wrong
line.

Pointers can name an array item by index, as RFC 6901 does
(``/nodes/3/name``), or by the item's ``unique-id`` (``/nodes/db/name``),
which is how the CALM CLI reports them.
"""

from __future__ import annotations

import json
import re
from bisect import bisect_right
from collections.abc import Sequence
from typing import Any

Pointer = tuple[str, ...]

_WS = re.compile(r"[ \t\n\r]*")
_STRING = re.compile(r'"(?:[^"\\]|\\.)*"', re.DOTALL)
_NUMBER = re.compile(r"-?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?(?:[eE][+-]?[0-9]+)?")
_LITERALS = ("true", "false", "null")


class _ScanError(Exception):
    """The text is not JSON this scanner can follow."""


def parse_pointer(pointer: str) -> Pointer:
    """Split an RFC 6901 pointer (``/a/0/b~1c``) into its unescaped parts."""
    if pointer in ("", "/"):
        return () if pointer == "" else ("",)
    if not pointer.startswith("/"):
        pointer = "/" + pointer
    return tuple(
        part.replace("~1", "/").replace("~0", "~") for part in pointer[1:].split("/")
    )


def format_pointer(parts: Sequence[str | int]) -> str:
    """Join parts into an RFC 6901 pointer."""
    return "".join(
        "/" + str(part).replace("~", "~0").replace("/", "~1") for part in parts
    )


def dotted(parts: Sequence[str | int]) -> str:
    """A place for a message: ``relationships[3].relationship-type.connects``."""
    text = ""
    for part in parts:
        if isinstance(part, int):
            text += f"[{part}]"
        else:
            text += f".{part}" if text else part
    return text or "(document)"


class Locator:
    """Positions of the values in one JSON text.

    Args:
        text: The JSON text.
        data: The text already parsed, if it is to hand. Needed only to
            resolve a pointer that names an array item by ``unique-id``;
            parsed from ``text`` when omitted and such a pointer is asked
            for.
    """

    def __init__(self, text: str, data: Any = None) -> None:
        self._text = text
        self._data = data
        self._offsets: dict[Pointer, int] = {}
        self._line_starts = [0] + [m.end() for m in re.finditer("\n", text)]
        try:
            end = self._value(self._skip(0), ())
            if self._skip(end) != len(text):
                raise _ScanError("trailing text")
        except (_ScanError, RecursionError, IndexError):
            self._offsets = {}

    # ------------------------------------------------------------------
    # Lookups
    # ------------------------------------------------------------------

    def offset(self, pointer: str | Sequence[str | int]) -> int | None:
        """The character offset where the value at ``pointer`` starts."""
        parts = self._resolve(pointer)
        return None if parts is None else self._offsets.get(parts)

    def position(self, pointer: str | Sequence[str | int]) -> tuple[int, int] | None:
        """The 1-based ``(line, column)`` of the value at ``pointer``."""
        offset = self.offset(pointer)
        if offset is None:
            return None
        line = bisect_right(self._line_starts, offset)
        return line, offset - self._line_starts[line - 1] + 1

    def nearest(self, pointer: str | Sequence[str | int]) -> tuple[int, int] | None:
        """:meth:`position`, or that of the closest enclosing value.

        A missing field has no position of its own; the object that should
        have held it is the right place to point at.
        """
        parts = (
            parse_pointer(pointer)
            if isinstance(pointer, str)
            else tuple(str(p) for p in pointer)
        )
        for size in range(len(parts), -1, -1):
            found = self.position(parts[:size])
            if found is not None:
                return found
        return None

    def __len__(self) -> int:
        """How many values were located; 0 when the text could not be."""
        return len(self._offsets)

    # ------------------------------------------------------------------
    # Pointer resolution
    # ------------------------------------------------------------------

    def _resolve(self, pointer: str | Sequence[str | int]) -> Pointer | None:
        parts = (
            parse_pointer(pointer)
            if isinstance(pointer, str)
            else tuple(str(p) for p in pointer)
        )
        if parts in self._offsets:
            return parts
        # Some segment names an array item by unique-id: walk the data.
        if self._data is None:
            try:
                self._data = json.loads(self._text)
            except json.JSONDecodeError:
                return None
        node: Any = self._data
        resolved: list[str] = []
        for part in parts:
            if isinstance(node, dict):
                if part not in node:
                    return None
                node = node[part]
                resolved.append(part)
            elif isinstance(node, list):
                if part.isdigit() and int(part) < len(node):
                    index = int(part)
                else:
                    index = next(
                        (
                            i
                            for i, item in enumerate(node)
                            if isinstance(item, dict) and item.get("unique-id") == part
                        ),
                        -1,
                    )
                    if index < 0:
                        return None
                node = node[index]
                resolved.append(str(index))
            else:
                return None
        return tuple(resolved)

    # ------------------------------------------------------------------
    # The scanner
    # ------------------------------------------------------------------

    def _skip(self, pos: int) -> int:
        match = _WS.match(self._text, pos)
        return match.end() if match else pos

    def _forget(self, prefix: Pointer) -> None:
        """Drop ``prefix`` and everything under it: a duplicate key's first
        value is replaced, positions and all."""
        size = len(prefix)
        for key in [k for k in self._offsets if k[:size] == prefix]:
            del self._offsets[key]

    def _value(self, pos: int, here: Pointer) -> int:
        """Record the value at ``pos`` and return where it ends."""
        self._offsets[here] = pos
        char = self._text[pos]
        if char == "{":
            return self._object(pos, here)
        if char == "[":
            return self._array(pos, here)
        if char == '"':
            match = _STRING.match(self._text, pos)
            if match is None:
                raise _ScanError(f"unterminated string at {pos}")
            return match.end()
        for literal in _LITERALS:
            if self._text.startswith(literal, pos):
                return pos + len(literal)
        match = _NUMBER.match(self._text, pos)
        if match is None or match.end() == pos:
            raise _ScanError(f"unexpected {char!r} at {pos}")
        return match.end()

    def _object(self, pos: int, here: Pointer) -> int:
        pos = self._skip(pos + 1)
        if self._text[pos] == "}":
            return pos + 1
        while True:
            match = _STRING.match(self._text, pos)
            if match is None:
                raise _ScanError(f"expected a key at {pos}")
            key = json.loads(match.group(0))
            pos = self._skip(match.end())
            if self._text[pos] != ":":
                raise _ScanError(f"expected ':' at {pos}")
            child = (*here, key)
            self._forget(child)
            pos = self._skip(self._value(self._skip(pos + 1), child))
            if self._text[pos] == "}":
                return pos + 1
            if self._text[pos] != ",":
                raise _ScanError(f"expected ',' or '}}' at {pos}")
            pos = self._skip(pos + 1)

    def _array(self, pos: int, here: Pointer) -> int:
        pos = self._skip(pos + 1)
        if self._text[pos] == "]":
            return pos + 1
        index = 0
        while True:
            pos = self._skip(self._value(pos, (*here, str(index))))
            if self._text[pos] == "]":
                return pos + 1
            if self._text[pos] != ",":
                raise _ScanError(f"expected ',' or ']' at {pos}")
            pos = self._skip(pos + 1)
            index += 1
