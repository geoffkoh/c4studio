"""View titles with properties in them (PP-384).

``title "${scope}: ${moment}"`` takes each name from the view's properties,
then the ``views`` block's, then the workspace's. So one title pattern can
be repeated over a set of views, each saying only what differs. The model
keeps what was written: exports, and Structurizr, see the pattern. A
``!const`` of the same name is spliced in when the DSL is read, before
this, and so wins.
"""

from __future__ import annotations

import re

from c4studio.models import View, Workspace

_NAME = re.compile(r"\$\{([^${}]+)\}")


def _value(workspace: Workspace, view: View, name: str) -> str | None:
    for properties in (
        view.properties,
        workspace.views.configuration.properties,
        workspace.properties,
    ):
        if name in properties:
            return properties[name]
    return None


def shown_title(workspace: Workspace, view: View) -> str:
    """The view's title as a reader should see it; empty when it has none.

    A name no property sets is left as written, where it can be noticed.
    """

    def value(match: re.Match[str]) -> str:
        found = _value(workspace, view, match[1].strip())
        return match[0] if found is None else found

    return _NAME.sub(value, view.title)


def unset_names(workspace: Workspace, view: View) -> list[str]:
    """The names in the view's title that no property sets, in order."""
    names = (match[1].strip() for match in _NAME.finditer(view.title))
    return [n for n in dict.fromkeys(names) if _value(workspace, view, n) is None]
