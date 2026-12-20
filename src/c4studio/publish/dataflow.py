"""What data moves where: the facts ``data-flow`` and ``data-lineage`` read (PP-310).

Three conventions in the model, and one optional file:

- the relationship property ``"data" "Order, Fill"`` names the data
  concepts a relationship carries. Write the relationship in the
  direction the data moves;
- the element property ``"data.owns" "Order"`` marks the element as the
  system of record for those concepts;
- dynamic views with ``"c4studio.publish.dataFlow" "true"`` are data
  flows worth a page of their own;
- ``data-concepts.yaml`` (a glossary) describes concepts and classifies
  them, such as ``PII``.

Concepts are matched ignoring case and runs of spaces; a concept is
spelled as the glossary spells it, else as it is first written.

The diagrams are drawn from **views built in memory** over a **derived
workspace**: a copy whose relationships are exactly the ones a diagram
should draw, labelled as it should label them. The real workspace is
never changed, and an in-memory view has a key no declared view can have
and is drawn without a layout file (plan risk: in-memory views and
layout files).
"""

from __future__ import annotations

import copy
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path

from c4studio.lint_model import ModelIndex
from c4studio.models import Relationship, View, Workspace
from c4studio.models.enums import ViewType
from c4studio.publish.yamlfile import Fields, TemplateError, load_yaml_file

#: The relationship property naming the data concepts it carries.
DATA_PROPERTY = "data"

#: The element property naming the concepts it is the system of record for.
OWNS_PROPERTY = "data.owns"

#: The dynamic view property that gives the view a page in a data-flow tab.
DATA_FLOW_VIEW_PROPERTY = "c4studio.publish.dataFlow"

#: Element kinds a data diagram can draw.
DRAWN_KINDS = frozenset({"person", "softwareSystem", "container", "component"})

#: At each ``data-flow`` level, the kinds an end is lifted to.
LEVEL_KINDS = {
    "system": frozenset({"person", "softwareSystem"}),
    "container": frozenset({"person", "softwareSystem", "container"}),
}

#: The prefix of every in-memory view's key, which a declared view's key
#: (letters, digits, ``_`` and ``-``) can never be mistaken for once the
#: ``:`` follows.
VIEW_KEY_PREFIX = "c4studio:publish:"


def concept_key(name: str) -> str:
    """How a concept is matched: ignoring case and runs of spaces."""
    return " ".join(name.split()).casefold()


def split_concepts(value: str) -> list[str]:
    """The concept names in a ``data`` or ``data.owns`` value."""
    return [" ".join(part.split()) for part in value.split(",") if part.strip()]


@dataclass
class Concept:
    """One data concept.

    Attributes:
        name: Its name, as the glossary spells it or as first written.
        description: What it is, from the glossary.
        classification: Its classification, such as ``PII``, from the
            glossary.
        in_glossary: Whether the glossary lists it.
        owners: The elements that are its system of record.
    """

    name: str
    description: str = ""
    classification: str = ""
    in_glossary: bool = False
    owners: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Flow:
    """A relationship that carries data, as the model writes it.

    Attributes:
        source_id: The element the data leaves.
        destination_id: The element it reaches.
        concepts: The keys of the concepts it carries.
        description: The relationship's description.
        technology: The relationship's technology.
    """

    source_id: str
    destination_id: str
    concepts: tuple[str, ...]
    description: str = ""
    technology: str = ""


@dataclass
class DataModel:
    """Every data flow and concept in a workspace.

    Attributes:
        flows: Every relationship that carries data, in model order.
        concepts: Concept key → concept: the glossary's in its order, then
            the rest by name.
    """

    flows: list[Flow]
    concepts: dict[str, Concept]

    def carrying(self, key: str) -> list[Flow]:
        """The flows that carry the concept ``key``."""
        return [flow for flow in self.flows if key in flow.concepts]


def load_glossary(path: Path) -> list[Concept]:
    """Read the data concepts file at ``path``.

    .. code-block:: yaml

        concepts:
          - name: Order
            description: A client's instruction to buy or sell.
            classification: Confidential

    Raises:
        TemplateError: It cannot be read as written, or lists a concept
            twice.
    """
    if not path.is_file():
        raise TemplateError(f"{path}: a glossary is a YAML file")
    fields = Fields(str(path))
    data = fields.mapping(
        load_yaml_file(path), "", allowed=("concepts",), required=("concepts",)
    )
    found: list[Concept] = []
    seen: dict[str, int] = {}
    for i, entry in enumerate(fields.sequence(data["concepts"], "concepts")):
        place = f"concepts[{i}]"
        item = fields.mapping(
            entry,
            place,
            allowed=("name", "description", "classification"),
            required=("name",),
        )
        name = " ".join(fields.text(item["name"], f"{place}.name").split())
        key = concept_key(name)
        if key in seen:
            raise fields.error(
                f"{place}.name", f'"{name}" is also concepts[{seen[key]}]'
            )
        seen[key] = i
        found.append(
            Concept(
                name=name,
                description=_optional(fields, item, "description", place),
                classification=_optional(fields, item, "classification", place),
                in_glossary=True,
            )
        )
    return found


def _optional(fields: Fields, item: dict[str, object], key: str, place: str) -> str:
    value = item.get(key)
    return "" if value is None else fields.text(value, f"{place}.{key}")


def read_data(index: ModelIndex, glossary: Iterable[Concept] = ()) -> DataModel:
    """The data flows and concepts of the model ``index`` flattens.

    Relationships derived from others (implied, or copied onto deployment
    instances) are left out: the one they come from carries the data.
    """
    concepts: dict[str, Concept] = {concept_key(c.name): c for c in glossary}
    named: dict[str, Concept] = {}

    def concept(name: str) -> str:
        key = concept_key(name)
        if key not in concepts and key not in named:
            named[key] = Concept(name=name)
        return key

    flows: list[Flow] = []
    for rel in index.relationships:
        value = rel.properties.get(DATA_PROPERTY, "")
        if rel.derived or not value.strip():
            continue
        if not (_drawn(index, rel.source_id) and _drawn(index, rel.destination_id)):
            continue
        keys = tuple(dict.fromkeys(concept(n) for n in split_concepts(value)))
        flows.append(
            Flow(
                source_id=rel.source_id,
                destination_id=rel.destination_id,
                concepts=keys,
                description=rel.description,
                technology=rel.technology,
            )
        )
    for element in index.elements:
        if index.by_id.get(element.id) is not element:
            continue  # a duplicate id: the first declaration counts
        for name in split_concepts(element.properties.get(OWNS_PROPERTY, "")):
            key = concept(name)
            owner = (concepts.get(key) or named[key]).owners
            if element.id not in owner:
                owner.append(element.id)
    for key in sorted(named, key=lambda k: named[k].name.casefold()):
        concepts[key] = named[key]
    return DataModel(flows=flows, concepts=concepts)


def _drawn(index: ModelIndex, element_id: str) -> bool:
    element = index.by_id.get(element_id)
    return element is not None and element.kind in DRAWN_KINDS


def at_level(index: ModelIndex, element_id: str, level: str) -> str | None:
    """The element ``element_id`` is drawn as at ``level``: itself, or the
    nearest element containing it of a kind that level draws."""
    kinds = LEVEL_KINDS[level]
    for candidate in [index.by_id.get(element_id), *index.ancestors(element_id)]:
        if candidate is not None and candidate.kind in kinds:
            return candidate.id
    return None


def lift_to_outermost(index: ModelIndex, ids: Iterable[str]) -> dict[str, str]:
    """For a set of elements, each one → the outermost of its ancestors
    also in the set, or itself: one box per element, never a box drawn
    beside the box of what contains it."""
    chosen = set(ids)
    lifted: dict[str, str] = {}
    for element_id in chosen:
        outer = element_id
        for ancestor in index.ancestors(element_id):
            if ancestor.id in chosen:
                outer = ancestor.id
        lifted[element_id] = outer
    return lifted


@dataclass(frozen=True)
class Edge:
    """One line of a data diagram.

    Attributes:
        source_id: Where it starts, as drawn.
        destination_id: Where it ends, as drawn.
        label: What it says.
        technology: Its technology, or technologies joined.
    """

    source_id: str
    destination_id: str
    label: str
    technology: str = ""


def derived_view(
    workspace: Workspace,
    index: ModelIndex,
    key: str,
    title: str,
    edges: list[Edge],
    extra_ids: Iterable[str] = (),
) -> tuple[Workspace, View]:
    """A workspace copy holding exactly ``edges``, and a view drawing them.

    The copy shares the real workspace's elements and styles, except that
    two boxes with one name are renamed after what contains them, so
    "API" and "API" read as "Billing: API" and "Shop: API". Its
    relationships are ``edges`` only, and it has no enterprise boundary:
    a data diagram's boxes are whatever level it draws at.

    Args:
        workspace: The real workspace.
        index: Its flattened model.
        key: What makes the view's key unique among in-memory views.
        title: The view's title.
        edges: The lines to draw.
        extra_ids: Elements to draw even with no line, such as an owner
            nothing reads from.
    """
    ids = list(
        dict.fromkeys(
            [e for edge in edges for e in (edge.source_id, edge.destination_id)]
            + list(extra_ids)
        )
    )
    derived = copy.copy(workspace)
    derived.model = copy.deepcopy(workspace.model)
    derived.model.enterprise = None
    derived.model.relationships = [
        Relationship(
            source_id=edge.source_id,
            destination_id=edge.destination_id,
            description=edge.label,
            technology=edge.technology,
        )
        for edge in edges
    ]
    _disambiguate(derived, index, ids)
    view = View(
        type=ViewType.SYSTEM_LANDSCAPE,
        key=f"{VIEW_KEY_PREFIX}{key}",
        title=title,
        included_ids=ids,
        enterprise_boundary_visible=False,
    )
    return derived, view


def _disambiguate(derived: Workspace, index: ModelIndex, ids: list[str]) -> None:
    names: dict[str, list[str]] = {}
    for element_id in ids:
        element = index.by_id.get(element_id)
        if element is not None:
            names.setdefault(element.name.casefold(), []).append(element_id)
    for same in names.values():
        if len(same) < 2:
            continue
        for element_id in same:
            parent = index.by_id[element_id].parent_id
            box = derived.model.find_element(element_id)
            if parent is None or box is None:
                continue
            box.name = f"{index.by_id[parent].name}: {box.name}"


def is_data_flow_view(view: View) -> bool:
    """Whether a dynamic view asks for a page in a data-flow tab."""
    return (
        view.type == ViewType.DYNAMIC
        and view.properties.get(DATA_FLOW_VIEW_PROPERTY, "").strip().lower() == "true"
    )
