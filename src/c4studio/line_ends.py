"""Edits to a text that keep the line endings it came with.

A file written on Windows ends its lines with ``\\r\\n``. An edit that adds
``\\n`` lines to one leaves a file with both, which every line of a diff
then shows (PP-350).
"""

from __future__ import annotations

from collections.abc import Callable
from functools import wraps
from typing import Concatenate


def keeps_line_ends[**P](
    edit: Callable[Concatenate[str, P], str],
) -> Callable[Concatenate[str, P], str]:
    """Let ``edit``, whose first argument is a text, see ``\\n`` line ends only.

    Its result gets ``\\r\\n`` back when that is what the text had.
    """

    @wraps(edit)
    def wrapper(text: str, /, *args: P.args, **kwargs: P.kwargs) -> str:
        if "\r\n" not in text:
            return edit(text, *args, **kwargs)
        edited = edit(text.replace("\r\n", "\n"), *args, **kwargs)
        return edited.replace("\n", "\r\n")

    return wrapper
