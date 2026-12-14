"""Where each element of a CALM document is defined (PP-288).

The CALM counterpart of :func:`c4studio.parser.locations.element_locations`,
which lint findings and the Studio's go-to-definition use to put a line on
an element. The elements made from one node (its deployment node, its
instances) all point at that node.
"""

from __future__ import annotations

import json
from pathlib import Path

from c4studio.calm.locator import Locator


def calm_locations(path: Path) -> dict[str, tuple[Path, int]]:
    """``{element_id: (path, line)}``; empty when ``path`` is not CALM."""
    try:
        text = path.read_text(encoding="utf-8")
        data = json.loads(text)
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return {}
    if not isinstance(data, dict) or not isinstance(data.get("nodes"), list):
        return {}
    locator = Locator(text, data)
    lines: dict[str, int] = {}
    for index, node in enumerate(data["nodes"]):
        if not isinstance(node, dict) or not isinstance(node.get("unique-id"), str):
            continue
        found = locator.position(("nodes", index))
        if found is not None:
            lines.setdefault(node["unique-id"], found[0])
    hosts: dict[str, str] = {}
    for rel in data.get("relationships") or []:
        typed = rel.get("relationship-type") if isinstance(rel, dict) else None
        body = typed.get("deployed-in") if isinstance(typed, dict) else None
        if isinstance(body, dict) and isinstance(body.get("nodes"), list):
            for child in body["nodes"]:
                if isinstance(child, str) and isinstance(body.get("container"), str):
                    hosts.setdefault(child, body["container"])
    out = {uid: (path, line) for uid, line in lines.items()}
    for uid, line in lines.items():
        out.setdefault(f"deploy:{uid}", (path, line))
    for child, host in hosts.items():
        if child in lines:
            out.setdefault(f"{child}@{host}", (path, lines[child]))
    return out
