"""The capability map a ``capability-map`` section reads (PP-309).

``capabilities.yaml`` in the project folder holds the business's
capabilities as nesting, one to four levels deep:

.. code-block:: yaml

    capabilities:
      - name: Trading
        children:
          - name: Order execution
            id: trade.exec            # optional
            description: Routing and filling orders.
            children:
              - name: Smart order routing

A level is how deep a capability sits, never written down; a fifth level
is an error. Elements claim capabilities with the property
``"capability" "trade.exec, Smart order routing"``: ids or names,
separated by commas, matched ignoring case and surrounding spaces. A
capability with an ``id`` can be named either way; one without is named
by its name, so two that would be named the same way are an error asking
for an ``id``, never a guess.

Not model elements, on purpose (plan decision 3): the business usually
owns the map, and one map can serve several workspaces.
"""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path

from c4studio.publish.yamlfile import Fields, TemplateError, load_yaml_file

#: The deepest a capability may sit.
MAX_LEVEL = 4

#: The element property that claims capabilities.
CLAIM_PROPERTY = "capability"


@dataclass(eq=False)
class Capability:
    """One capability in the map.

    Attributes:
        name: Its name.
        id: Its id, if the map gives one.
        description: What it is, or empty.
        level: How deep it sits: 1 at the top, at most ``MAX_LEVEL``.
        place: Where it is written, for messages
            (``capabilities[0].children[1]``).
        parent: The capability it sits under, if any.
        children: The capabilities under it, in the map's order.
    """

    name: str
    id: str | None
    description: str
    level: int
    place: str
    parent: Capability | None = None
    children: list[Capability] = field(default_factory=list)

    def ancestors(self) -> list[Capability]:
        """Its parent, its parent's parent, and so on to the top."""
        found: list[Capability] = []
        node = self.parent
        while node is not None:
            found.append(node)
            node = node.parent
        return found

    def walk(self) -> Iterator[Capability]:
        """It, then every capability under it, depth first."""
        yield self
        for child in self.children:
            yield from child.walk()


@dataclass
class CapabilityMap:
    """A loaded and checked capability map.

    Attributes:
        roots: The level-1 capabilities, in the map's order.
        origin: The file it was read from.
        refs: Every way a capability can be named, normalised by
            ``ref_key``, to the capability it names.
        ambiguous: Names shared by capabilities that all have ids, which
            a claim must therefore not use.
    """

    roots: list[Capability]
    origin: str
    refs: dict[str, Capability] = field(default_factory=dict)
    ambiguous: set[str] = field(default_factory=set)

    def all(self) -> list[Capability]:
        """Every capability, depth first in the map's order."""
        return [node for root in self.roots for node in root.walk()]

    def find(self, ref: str) -> Capability | None:
        """The capability ``ref`` (an id or a name) names, if any."""
        return self.refs.get(ref_key(ref))


def ref_key(text: str) -> str:
    """How an id or name is matched: ignoring case and surrounding space."""
    return text.strip().casefold()


def claims(value: str) -> list[str]:
    """The ids or names in a ``capability`` property value."""
    return [part.strip() for part in value.split(",") if part.strip()]


def load_capabilities(path: Path) -> CapabilityMap:
    """Read and check the capability map at ``path``.

    Raises:
        TemplateError: It cannot be read, a level is too deep, or two
            capabilities would be named the same way.
    """
    if not path.is_file():
        raise TemplateError(f"{path}: a capability map is a YAML file")
    origin = str(path)
    fields = Fields(origin)
    data = fields.mapping(
        load_yaml_file(path), "", allowed=("capabilities",), required=("capabilities",)
    )
    entries = fields.sequence(data["capabilities"], "capabilities")
    if not entries:
        raise fields.error("capabilities", "must list at least one capability")
    roots = [
        _capability(fields, entry, f"capabilities[{i}]", 1, None)
        for i, entry in enumerate(entries)
    ]
    found = CapabilityMap(roots=roots, origin=origin)
    _index(fields, found)
    return found


def _capability(
    fields: Fields, entry: object, place: str, level: int, parent: Capability | None
) -> Capability:
    if level > MAX_LEVEL:
        raise fields.error(
            place, f"a level {level} capability; a map has at most {MAX_LEVEL} levels"
        )
    data = fields.mapping(
        entry,
        place,
        allowed=("name", "id", "description", "children"),
        required=("name",),
    )
    node = Capability(
        name=fields.text(data["name"], f"{place}.name"),
        id=fields.text(data["id"], f"{place}.id") if "id" in data else None,
        description=(
            fields.text(data["description"], f"{place}.description")
            if data.get("description") is not None
            else ""
        ),
        level=level,
        place=place,
        parent=parent,
    )
    if data.get("children") is not None:
        node.children = [
            _capability(fields, child, f"{place}.children[{i}]", level + 1, node)
            for i, child in enumerate(
                fields.sequence(data["children"], f"{place}.children")
            )
        ]
    return node


def _index(fields: Fields, found: CapabilityMap) -> None:
    """Fill ``found.refs``, refusing what would make a claim ambiguous."""
    every = found.all()
    ids: dict[str, Capability] = {}
    for node in every:
        if node.id is None:
            continue
        key = ref_key(node.id)
        if key in ids:
            raise fields.error(
                f"{node.place}.id",
                f'"{node.id}" is also the id of {ids[key].place}; ids must differ',
            )
        ids[key] = node
    names: dict[str, list[Capability]] = {}
    for node in every:
        names.setdefault(ref_key(node.name), []).append(node)
    for node in every:
        if node.id is not None:
            continue
        key = ref_key(node.name)
        other = ids.get(key)
        if other is not None and other is not node:
            raise fields.error(
                node.place,
                f'its name "{node.name}" is the id of {other.place}; give it an id',
            )
        twins = [n for n in names[key] if n is not node]
        if twins:
            raise fields.error(
                node.place,
                f'"{node.name}" is also the name of {twins[0].place}; '
                "give one of them an id, so a claim can say which",
            )
    found.refs.update(ids)
    for key, nodes in names.items():
        if key in ids:
            continue
        if len(nodes) == 1:
            found.refs[key] = nodes[0]
        else:
            found.ambiguous.add(key)
