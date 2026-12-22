"""How CALM node types map to C4 (PP-288).

This is FINOS's default C4 mapping
(``https://calm.finos.org/standards/c4/1.1/calm-default.c4-mapping.json``),
the one ``calm docify`` and CALM Hub use when nothing else is set, so a
CALM document draws the same in c4studio as in FINOS's own tools.

A mapping file of one's own (PP-292) is FINOS's format, checked by FINOS's
rules so a file c4studio accepts is one ``calm docify --c4-mapping``
accepts too: ``unique-id``, ``node-types`` (a kind, or ``{kind,
external}``), ``nesting``, and ``extends`` naming the mapping it layers
over. An architecture names its mapping in its top-level metadata, under
:data:`MAPPING_KEY`. Nothing is fetched: ``extends`` may name FINOS's
default by its URL, a ``file:`` URI, or (a c4studio extension, which
FINOS's tools reject) a path relative to the mapping that extends.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Literal, cast
from urllib.parse import urlparse

C4Kind = Literal[
    "person",
    "software-system",
    "container",
    "component",
    "deployment-node",
    "enterprise-boundary",
    "hidden",
]

DEFAULT_MAPPING_URL = (
    "https://calm.finos.org/standards/c4/1.1/calm-default.c4-mapping.json"
)
#: Every URL FINOS's tools read as the default mapping.
DEFAULT_MAPPING_URLS = frozenset(
    {
        DEFAULT_MAPPING_URL,
        "https://calm.finos.org/standards/c4/1.0/calm-default.c4-mapping.json",
    }
)
#: The architecture metadata key naming its C4 mapping file.
MAPPING_KEY = "c4studio.calm.mappingFile"

C4_KINDS: tuple[C4Kind, ...] = (
    "person",
    "software-system",
    "container",
    "component",
    "deployment-node",
    "enterprise-boundary",
    "hidden",
)
#: The kinds an entry may mark ``external``.
EXTERNAL_KINDS = frozenset({"person", "software-system", "container", "component"})
_FIELDS = frozenset(
    {"$schema", "$id", "unique-id", "description", "extends", "node-types", "nesting"}
)
_ABSOLUTE_URI = re.compile(r"^[a-z][a-z0-9+.-]*:", re.IGNORECASE)


@dataclass(frozen=True)
class MappingEntry:
    """What one node type becomes.

    Attributes:
        kind: The C4 kind.
        external: Whether elements of this type are drawn as external.
    """

    kind: C4Kind
    external: bool = False


@dataclass(frozen=True)
class C4Mapping:
    """A C4 mapping.

    Attributes:
        unique_id: The mapping's ``unique-id``.
        node_types: Node type to entry. A type with no entry is drawn as a
            software system, or one level below its parent.
        nesting: ``demote`` shows a node one level below a parent of the
            same or a lower level; ``strict`` reports it instead.
    """

    unique_id: str
    node_types: dict[str, MappingEntry] = field(default_factory=dict)
    nesting: Literal["demote", "strict"] = "demote"


def default_mapping() -> C4Mapping:
    """FINOS's default C4 mapping."""
    return C4Mapping(
        unique_id="calm-default-c4-mapping",
        node_types={
            "actor": MappingEntry("person"),
            "system": MappingEntry("software-system"),
            "service": MappingEntry("container"),
            "database": MappingEntry("container"),
            "webclient": MappingEntry("container"),
            "data-asset": MappingEntry("container"),
            "ldap": MappingEntry("container"),
            "ecosystem": MappingEntry("enterprise-boundary"),
            "network": MappingEntry("deployment-node"),
        },
    )


class MappingError(ValueError):
    """A C4 mapping cannot be used: unreadable, invalid, or out of reach."""


def check_mapping(value: Any, label: str) -> dict[str, Any]:
    """FINOS's checks on one mapping document.

    Args:
        value: The parsed JSON.
        label: What to call it in a message (its path).

    Returns:
        ``value``, known to be a mapping document.

    Raises:
        MappingError: It breaks a rule FINOS's tools enforce.
    """

    def fail(problem: str) -> MappingError:
        return MappingError(f"{label} is not a valid C4 mapping: {problem}")

    if not isinstance(value, dict):
        raise fail("it is not a JSON object")
    for name in value:
        if name not in _FIELDS:
            raise fail(f'"{name}" is not a mapping field')
    if not isinstance(value.get("unique-id"), str) or not value["unique-id"]:
        raise fail('"unique-id" must be a non-empty string')
    for name in ("$schema", "$id"):
        if name in value and not (
            isinstance(value[name], str) and _ABSOLUTE_URI.match(value[name])
        ):
            raise fail(f'"{name}" must be an absolute URI')
    if "extends" in value and not (
        isinstance(value["extends"], str) and value["extends"]
    ):
        raise fail('"extends" must be a URI or a path')
    if "description" in value and not isinstance(value["description"], str):
        raise fail('"description" must be a string')
    if value.get("nesting", "demote") not in ("demote", "strict"):
        raise fail('"nesting" must be "demote" or "strict"')
    node_types = value.get("node-types", {})
    if not isinstance(node_types, dict):
        raise fail('"node-types" must be an object')
    for node_type, entry in node_types.items():
        if node_type == "":
            raise fail("a node type must not be empty")
        if isinstance(entry, dict):
            extra = next((k for k in entry if k not in ("kind", "external")), None)
            if extra is not None:
                raise fail(f'"{extra}" of "{node_type}" is not an entry field')
            if "external" in entry and not isinstance(entry["external"], bool):
                raise fail(f'"external" of "{node_type}" must be true or false')
        kind = entry.get("kind") if isinstance(entry, dict) else entry
        if kind not in C4_KINDS:
            raise fail(f'"{node_type}" must map to one of {", ".join(C4_KINDS)}')
        external = isinstance(entry, dict) and entry.get("external") is True
        if external and kind not in EXTERNAL_KINDS:
            raise fail(
                f'"{node_type}" can be external only with the kinds '
                f"{', '.join(sorted(EXTERNAL_KINDS))}"
            )
    return value


def _reference(reference: str, base: Path) -> Path | None:
    """The local file a reference names, or ``None`` for FINOS's default.

    Raises:
        MappingError: It is a URL other than FINOS's default; c4studio
            never fetches one.
    """
    if reference in DEFAULT_MAPPING_URLS:
        return None
    if _ABSOLUTE_URI.match(reference) and not re.match(
        r"^[a-z]:[\\/]", reference, re.IGNORECASE
    ):
        parsed = urlparse(reference)
        if parsed.scheme == "file":
            # `Path.from_uri`, not the URI's path: on Windows that path is
            # `/C:/...`, which is no path at all (PP-334).
            try:
                return Path.from_uri(reference)
            except ValueError as exc:
                raise MappingError(
                    f"cannot load the C4 mapping {reference}: {exc}"
                ) from exc
        raise MappingError(
            f"cannot load the C4 mapping {reference}: c4studio does not fetch "
            "mappings; save it beside the architecture and name it by its path"
        )
    return (base / reference).resolve()


def load_mapping(reference: str, base: Path) -> tuple[C4Mapping, list[Path]]:
    """Load a mapping and everything it ``extends``, merged.

    Args:
        reference: A path (relative to ``base``), a ``file:`` URI, or
            FINOS's default mapping URL.
        base: The folder a relative path starts from.

    Returns:
        The merged mapping and the files it was read from, for live
        reload.

    Raises:
        MappingError: A file is missing, unreadable or invalid, a URL other
            than the default is named, or the chain extends itself.
    """
    chain: list[dict[str, Any]] = []
    files: list[Path] = []
    current: str | None = reference
    folder = base
    on_default = False
    while current is not None:
        path = _reference(current, folder)
        if path is None:
            on_default = True
            break
        if path in files:
            raise MappingError(
                f"the C4 mapping {path} extends itself through its chain"
            )
        try:
            text = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            raise MappingError(f"the C4 mapping {path} does not exist") from None
        except OSError as exc:
            raise MappingError(f"cannot read the C4 mapping {path}: {exc}") from exc
        try:
            data = json.loads(text)
        except json.JSONDecodeError as exc:
            raise MappingError(
                f"the C4 mapping {path} is not valid JSON: {exc}"
            ) from exc
        chain.append(check_mapping(data, str(path)))
        files.append(path)
        extends = data.get("extends")
        current = extends if isinstance(extends, str) else None
        folder = path.parent
    if not chain:  # the reference itself is FINOS's default
        return default_mapping(), files
    return _merge(chain, on_default), files


def _merge(chain: list[dict[str, Any]], on_default: bool) -> C4Mapping:
    """FINOS's merge: the base of the chain first, each layer over it.

    The default is part of the chain only when the chain ``extends`` it:
    a mapping that extends nothing names every type it maps, and the rest
    are software systems.
    """
    base = default_mapping()
    node_types = dict(base.node_types) if on_default else {}
    nesting: str = "demote"
    for document in reversed(chain):
        for node_type, entry in document.get("node-types", {}).items():
            if isinstance(entry, dict):
                node_types[node_type] = MappingEntry(
                    cast(C4Kind, entry["kind"]), entry.get("external") is True
                )
            else:
                node_types[node_type] = MappingEntry(cast(C4Kind, entry))
        nesting = document.get("nesting", nesting)
    return C4Mapping(
        unique_id=chain[0]["unique-id"],
        node_types=node_types,
        nesting=cast(Literal["demote", "strict"], nesting),
    )
