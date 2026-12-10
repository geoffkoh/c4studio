"""A model schema: house rules for a workspace, as data (PP-280).

JSON Schema checks a JSON document's shape. A Structurizr model needs more
than shape — "every edge leaving a firewall carries ``fw.ruleId``" relates
two elements — so the rules here are matched against the parsed model
(:mod:`c4studio.lint_model`) and reported through ``c4 lint``, like every
other model standard.

A schema is a JSON file::

    {
      "namespaces": {"fw": ["defaultPolicy", "ruleset", "ruleId"]},
      "rules": [
        {
          "id": "firewall-policy",
          "description": "a firewall states its default policy",
          "severity": "error",
          "match": {"kind": "infrastructureNode", "tags": ["Firewall"]},
          "require": {"properties": {"fw.defaultPolicy": {"enum": ["deny"]}}}
        },
        {
          "id": "firewall-rule-id",
          "match": {"relationship": {"from": {"tags": ["Firewall"]}}},
          "require": {"properties": {"fw.ruleId": {"pattern": "^[A-Z]+-\\\\d+$"}}}
        }
      ]
    }

A workspace names its schema with the ``c4studio.schema`` property, a path
relative to the workspace file; ``c4 lint --schema`` overrides it.

:func:`check_schema` checks a workspace against it (PP-281). Every mistake in it — an
unknown key, a bad regex, a duplicate rule id — is a :class:`SchemaError`
naming where it is (``rules[1].require.properties["fw.ruleId"].pattern``),
because a typo in a schema that silently checks nothing is worse than no
schema at all.
"""

from __future__ import annotations

import ipaddress
import json
import re
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from c4studio.diagnostics import Severity
from c4studio.lint_model import (
    ELEMENT_KINDS,
    ModelElement,
    ModelIndex,
    ModelRelationship,
)
from c4studio.models import Workspace

#: The workspace property that names the schema file.
SCHEMA_PROPERTY = "c4studio.schema"

#: The JSON Schema for a schema file, shipped beside this module and
#: published on the project site, so an editor can complete and check one
#: that names it with ``"$schema"`` (PP-283). It describes the shape;
#: :func:`parse_schema` stays the authority, and the suite holds the two
#: to the same keys.
JSON_SCHEMA_FILE = Path(__file__).with_name("model-schema.json")
JSON_SCHEMA_URL = "https://geoffkoh.github.io/c4studio/model-schema.json"

#: Formats a property value can be required to have.
FORMATS: tuple[str, ...] = ("integer", "port", "ipv4", "cidr", "url")

_RULE_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


class SchemaError(ValueError):
    """A schema file that cannot be used, and where the problem is."""


@dataclass(frozen=True)
class ValueTest:
    """What a property's value must be. Every test given must hold.

    Attributes:
        equals: Exactly this value.
        enum: One of these values.
        pattern: Matches this regex (searched, so anchor it for a whole match).
        format: One of :data:`FORMATS`.
    """

    equals: str | None = None
    enum: tuple[str, ...] | None = None
    pattern: re.Pattern[str] | None = None
    format: str | None = None


@dataclass(frozen=True)
class ElementMatch:
    """Which elements a rule applies to. Every condition given must hold.

    Attributes:
        kinds: The element is one of these kinds (any kind when empty).
        tags: The element carries every one of these tags.
        properties: Each named property is present and passes its test.
        environment: A deployment element in this environment.
        inside: Some ancestor of the element matches this.
    """

    kinds: tuple[str, ...] = ()
    tags: tuple[str, ...] = ()
    properties: dict[str, ValueTest] = field(default_factory=dict)
    environment: str | None = None
    inside: ElementMatch | None = None


@dataclass(frozen=True)
class RelationshipMatch:
    """Which relationships a rule applies to.

    Attributes:
        source: The relationship starts at an element matching this.
        destination: It ends at an element matching this.
        tags: It carries every one of these tags.
        properties: Each named property is present and passes its test.
        derived: Also match relationships made from others (implied, or
            copied onto instances). Off by default: a rule about
            relationships is about the ones someone wrote.
    """

    source: ElementMatch | None = None
    destination: ElementMatch | None = None
    tags: tuple[str, ...] = ()
    properties: dict[str, ValueTest] = field(default_factory=dict)
    derived: bool = False


@dataclass(frozen=True)
class RelationshipRequirement:
    """Relationships an element must have, counted in one direction.

    Attributes:
        other: The element at the far end matches this.
        tags: The relationship carries every one of these tags.
        properties: The relationship's properties pass these tests.
        minimum: At least this many such relationships (default 1).
    """

    other: ElementMatch | None = None
    tags: tuple[str, ...] = ()
    properties: dict[str, ValueTest] = field(default_factory=dict)
    minimum: int = 1


@dataclass(frozen=True)
class Requirement:
    """What a matched element or relationship must have.

    Attributes:
        properties: Properties that must be present and pass their tests.
        tags: Tags it must carry.
        description: It must have a non-empty description.
        technology: It must have a non-empty technology.
        incoming: Relationships into an element it must have.
        outgoing: Relationships out of an element it must have.
    """

    properties: dict[str, ValueTest] = field(default_factory=dict)
    tags: tuple[str, ...] = ()
    description: bool = False
    technology: bool = False
    incoming: tuple[RelationshipRequirement, ...] = ()
    outgoing: tuple[RelationshipRequirement, ...] = ()


@dataclass(frozen=True)
class SchemaRule:
    """One rule: what it applies to, what must hold, and how much it matters.

    Exactly one of ``elements`` and ``relationships`` is set.
    """

    id: str
    require: Requirement
    elements: ElementMatch | None = None
    relationships: RelationshipMatch | None = None
    description: str = ""
    severity: Severity = Severity.WARNING


@dataclass(frozen=True)
class Namespace:
    """A closed property prefix: ``fw.*`` keys must be among ``keys``."""

    prefix: str
    keys: frozenset[str]
    severity: Severity = Severity.WARNING


@dataclass(frozen=True)
class Schema:
    """A loaded schema."""

    rules: tuple[SchemaRule, ...] = ()
    namespaces: tuple[Namespace, ...] = ()
    path: Path | None = None


# ---------------------------------------------------------------------------
# Reading
# ---------------------------------------------------------------------------


def _fail(where: str, message: str) -> SchemaError:
    return SchemaError(f"{where}: {message}" if where else message)


def _object(value: Any, where: str, allowed: set[str]) -> dict[str, Any]:
    if not isinstance(value, dict):
        raise _fail(where, "expected an object")
    unknown = sorted(set(value) - allowed)
    if unknown:
        known = ", ".join(sorted(allowed))
        raise _fail(where, f"unknown key {unknown[0]!r} (expected one of: {known})")
    return value


def _string(value: Any, where: str) -> str:
    if not isinstance(value, str) or not value:
        raise _fail(where, "expected a non-empty string")
    return value


def _strings(value: Any, where: str) -> tuple[str, ...]:
    if isinstance(value, str):
        return (_string(value, where),)
    if not isinstance(value, list):
        raise _fail(where, "expected a string or a list of strings")
    return tuple(_string(item, f"{where}[{i}]") for i, item in enumerate(value))


def _bool(value: Any, where: str) -> bool:
    if not isinstance(value, bool):
        raise _fail(where, "expected true or false")
    return value


def _severity(value: Any, where: str) -> Severity:
    if value not in ("warning", "error"):
        raise _fail(where, 'expected "warning" or "error"')
    return Severity(value)


def _value_test(value: Any, where: str) -> ValueTest:
    # Shorthands: true means "present", a string means "equals".
    if value is True:
        return ValueTest()
    if isinstance(value, str):
        return ValueTest(equals=value)
    spec = _object(value, where, {"equals", "enum", "pattern", "format"})
    pattern = None
    if "pattern" in spec:
        source = _string(spec["pattern"], f"{where}.pattern")
        try:
            pattern = re.compile(source)
        except re.error as error:
            raise _fail(f"{where}.pattern", f"invalid regex: {error}") from error
    fmt = None
    if "format" in spec:
        fmt = _string(spec["format"], f"{where}.format")
        if fmt not in FORMATS:
            raise _fail(f"{where}.format", f"expected one of: {', '.join(FORMATS)}")
    enum = None
    if "enum" in spec:
        enum = _strings(spec["enum"], f"{where}.enum")
        if not enum:
            raise _fail(f"{where}.enum", "expected at least one value")
    return ValueTest(
        equals=_string(spec["equals"], f"{where}.equals") if "equals" in spec else None,
        enum=enum,
        pattern=pattern,
        format=fmt,
    )


def _value_tests(value: Any, where: str) -> dict[str, ValueTest]:
    if not isinstance(value, dict):
        raise _fail(where, "expected an object of property name to test")
    return {
        _string(key, where): _value_test(test, f'{where}["{key}"]')
        for key, test in value.items()
    }


def _element_match(value: Any, where: str) -> ElementMatch:
    spec = _object(
        value, where, {"kind", "tags", "properties", "environment", "inside"}
    )
    kinds = _strings(spec["kind"], f"{where}.kind") if "kind" in spec else ()
    for i, kind in enumerate(kinds):
        if kind not in ELEMENT_KINDS:
            at = (
                f"{where}.kind"
                if isinstance(spec["kind"], str)
                else f"{where}.kind[{i}]"
            )
            raise _fail(at, f"{kind!r} is not one of: {', '.join(ELEMENT_KINDS)}")
    return ElementMatch(
        kinds=kinds,
        tags=_strings(spec["tags"], f"{where}.tags") if "tags" in spec else (),
        properties=(
            _value_tests(spec["properties"], f"{where}.properties")
            if "properties" in spec
            else {}
        ),
        environment=(
            _string(spec["environment"], f"{where}.environment")
            if "environment" in spec
            else None
        ),
        inside=(
            _element_match(spec["inside"], f"{where}.inside")
            if "inside" in spec
            else None
        ),
    )


def _relationship_match(value: Any, where: str) -> RelationshipMatch:
    spec = _object(value, where, {"from", "to", "tags", "properties", "derived"})
    return RelationshipMatch(
        source=_element_match(spec["from"], f"{where}.from")
        if "from" in spec
        else None,
        destination=_element_match(spec["to"], f"{where}.to") if "to" in spec else None,
        tags=_strings(spec["tags"], f"{where}.tags") if "tags" in spec else (),
        properties=(
            _value_tests(spec["properties"], f"{where}.properties")
            if "properties" in spec
            else {}
        ),
        derived=_bool(spec["derived"], f"{where}.derived")
        if "derived" in spec
        else False,
    )


def _relationship_requirements(
    value: Any, where: str, far_end: str
) -> tuple[RelationshipRequirement, ...]:
    items = value if isinstance(value, list) else [value]
    if not items:
        raise _fail(where, "expected at least one requirement")
    out: list[RelationshipRequirement] = []
    for i, item in enumerate(items):
        at = f"{where}[{i}]" if isinstance(value, list) else where
        spec = _object(item, at, {far_end, "tags", "properties", "min"})
        minimum = spec.get("min", 1)
        if not isinstance(minimum, int) or isinstance(minimum, bool) or minimum < 1:
            raise _fail(f"{at}.min", "expected a whole number of at least 1")
        out.append(
            RelationshipRequirement(
                other=(
                    _element_match(spec[far_end], f"{at}.{far_end}")
                    if far_end in spec
                    else None
                ),
                tags=_strings(spec["tags"], f"{at}.tags") if "tags" in spec else (),
                properties=(
                    _value_tests(spec["properties"], f"{at}.properties")
                    if "properties" in spec
                    else {}
                ),
                minimum=minimum,
            )
        )
    return tuple(out)


def _requirement(value: Any, where: str, for_relationships: bool) -> Requirement:
    allowed = {"properties", "tags", "description", "technology"}
    if not for_relationships:
        allowed |= {"incoming", "outgoing"}
    spec = _object(value, where, allowed)
    if not spec:
        raise _fail(where, "requires nothing")
    return Requirement(
        properties=(
            _value_tests(spec["properties"], f"{where}.properties")
            if "properties" in spec
            else {}
        ),
        tags=_strings(spec["tags"], f"{where}.tags") if "tags" in spec else (),
        description=(
            _bool(spec["description"], f"{where}.description")
            if "description" in spec
            else False
        ),
        technology=(
            _bool(spec["technology"], f"{where}.technology")
            if "technology" in spec
            else False
        ),
        incoming=(
            _relationship_requirements(spec["incoming"], f"{where}.incoming", "from")
            if "incoming" in spec
            else ()
        ),
        outgoing=(
            _relationship_requirements(spec["outgoing"], f"{where}.outgoing", "to")
            if "outgoing" in spec
            else ()
        ),
    )


def _rule(value: Any, where: str) -> SchemaRule:
    spec = _object(value, where, {"id", "description", "severity", "match", "require"})
    for key in ("id", "match", "require"):
        if key not in spec:
            raise _fail(where, f"missing {key!r}")
    rule_id = _string(spec["id"], f"{where}.id")
    if not _RULE_ID.fullmatch(rule_id):
        raise _fail(
            f"{where}.id",
            "use letters, digits, '.', '_' and '-' (e.g. firewall-policy)",
        )
    match = spec["match"]
    relationships = None
    elements = None
    if isinstance(match, dict) and "relationship" in match:
        if len(match) > 1:
            raise _fail(
                f"{where}.match", "'relationship' cannot be combined with other keys"
            )
        relationships = _relationship_match(
            match["relationship"], f"{where}.match.relationship"
        )
    else:
        elements = _element_match(match, f"{where}.match")
    return SchemaRule(
        id=rule_id,
        description=(
            _string(spec["description"], f"{where}.description")
            if "description" in spec
            else ""
        ),
        severity=(
            _severity(spec["severity"], f"{where}.severity")
            if "severity" in spec
            else Severity.WARNING
        ),
        elements=elements,
        relationships=relationships,
        require=_requirement(
            spec["require"], f"{where}.require", relationships is not None
        ),
    )


def _namespace(prefix: str, value: Any, where: str) -> Namespace:
    if not prefix or "." in prefix:
        raise _fail(where, "a namespace is a prefix without dots, such as 'fw'")
    if isinstance(value, list):
        return Namespace(prefix, frozenset(_strings(value, where)))
    spec = _object(value, where, {"keys", "severity"})
    if "keys" not in spec:
        raise _fail(where, "missing 'keys'")
    return Namespace(
        prefix,
        frozenset(_strings(spec["keys"], f"{where}.keys")),
        _severity(spec["severity"], f"{where}.severity")
        if "severity" in spec
        else Severity.WARNING,
    )


def parse_schema(data: Any, path: Path | None = None) -> Schema:
    """Check and convert a schema's parsed JSON.

    Args:
        data: The JSON document, already parsed.
        path: Where it came from, kept on the result.

    Returns:
        The schema.

    Raises:
        SchemaError: Naming the first problem and where it is.
    """
    spec = _object(data, "", {"$schema", "rules", "namespaces"})
    rules_data = spec.get("rules", [])
    if not isinstance(rules_data, list):
        raise _fail("rules", "expected a list")
    rules = tuple(_rule(item, f"rules[{i}]") for i, item in enumerate(rules_data))
    seen: set[str] = set()
    for i, rule in enumerate(rules):
        if rule.id in seen:
            raise _fail(f"rules[{i}].id", f"{rule.id!r} is used by an earlier rule")
        seen.add(rule.id)
    namespaces_data = spec.get("namespaces", {})
    if not isinstance(namespaces_data, dict):
        raise _fail("namespaces", "expected an object of prefix to keys")
    namespaces = tuple(
        _namespace(prefix, value, f'namespaces["{prefix}"]')
        for prefix, value in namespaces_data.items()
    )
    return Schema(rules=rules, namespaces=namespaces, path=path)


def load_schema(path: Path) -> Schema:
    """Read a schema file.

    Raises:
        SchemaError: The file is missing, is not JSON, or is not a schema.
    """
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise SchemaError(f"cannot read the schema: {error.strerror}") from error
    try:
        data = json.loads(text)
    except json.JSONDecodeError as error:
        raise SchemaError(
            f"line {error.lineno}, column {error.colno}: not valid JSON ({error.msg})"
        ) from error
    return parse_schema(data, path)


def schema_path(workspace: Workspace, source: Path) -> Path | None:
    """The schema a workspace names with ``c4studio.schema``, if any.

    A relative path is taken from the folder of the workspace file, so a
    schema can sit beside the model or be shared from a folder above it.
    """
    value = workspace.properties.get(SCHEMA_PROPERTY, "").strip()
    if not value:
        return None
    named = Path(value).expanduser()
    return named if named.is_absolute() else source.parent / named


# ---------------------------------------------------------------------------
# Checking a model (PP-281)
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SchemaFinding:
    """One way the model breaks the schema.

    Attributes:
        code: ``schema:<rule id>``, or ``schema:namespace-<prefix>``, so
            ``c4 lint --ignore``/``--select`` and ``c4studio.lint.json``
            can switch a schema rule off like any other.
        message: What is wrong, naming the element or relationship.
        severity: The rule's severity.
        element_id: The element the finding is about — for a relationship,
            the one it starts at — so it can be located and marked.
    """

    code: str
    message: str
    severity: Severity
    element_id: str


def _format_ok(fmt: str, value: str) -> bool:
    if fmt == "integer":
        return re.fullmatch(r"-?\d+", value.strip()) is not None
    if fmt == "port":
        text = value.strip()
        return text.isdigit() and 1 <= int(text) <= 65535
    if fmt == "ipv4":
        try:
            ipaddress.IPv4Address(value.strip())
        except ValueError:
            return False
        return True
    if fmt == "cidr":
        text = value.strip()
        if "/" not in text:
            return False
        try:
            ipaddress.ip_network(text, strict=False)
        except ValueError:
            return False
        return True
    if fmt == "url":
        parsed = urlparse(value.strip())
        return parsed.scheme in ("http", "https") and bool(parsed.netloc)
    return False


def _value_problem(key: str, value: str, test: ValueTest) -> str | None:
    """Why ``value`` fails ``test``, or None when it passes."""
    if test.equals is not None and value != test.equals:
        return f"property {key!r} is {value!r}, expected {test.equals!r}"
    if test.enum is not None and value not in test.enum:
        allowed = ", ".join(repr(v) for v in test.enum)
        return f"property {key!r} is {value!r}, expected one of {allowed}"
    if test.pattern is not None and not test.pattern.search(value):
        return f"property {key!r} is {value!r}, which does not match {test.pattern.pattern!r}"
    if test.format is not None and not _format_ok(test.format, value):
        return f"property {key!r} is {value!r}, which is not a valid {test.format}"
    return None


def _properties_pass(
    properties: Mapping[str, str], tests: dict[str, ValueTest]
) -> bool:
    return all(
        key in properties and _value_problem(key, properties[key], test) is None
        for key, test in tests.items()
    )


def _element_matches(
    index: ModelIndex, element: ModelElement, match: ElementMatch
) -> bool:
    if match.kinds and element.kind not in match.kinds:
        return False
    if not set(match.tags) <= element.all_tags:
        return False
    if not _properties_pass(element.properties, match.properties):
        return False
    if match.environment is not None and element.environment != match.environment:
        return False
    if match.inside is not None:
        inside = match.inside
        return any(
            _element_matches(index, ancestor, inside)
            for ancestor in index.ancestors(element.id)
        )
    return True


def _relationship_matches(
    index: ModelIndex, relationship: ModelRelationship, match: RelationshipMatch
) -> bool:
    if relationship.derived and not match.derived:
        return False
    if not set(match.tags) <= relationship.all_tags:
        return False
    if not _properties_pass(relationship.properties, match.properties):
        return False
    for end_id, end_match in (
        (relationship.source_id, match.source),
        (relationship.destination_id, match.destination),
    ):
        if end_match is None:
            continue
        end = index.by_id.get(end_id)
        if end is None or not _element_matches(index, end, end_match):
            return False
    return True


def describe_match(match: ElementMatch | None) -> str:
    """A matcher in words, for messages: ``an infrastructureNode tagged 'Firewall'``."""
    if match is None:
        return "any element"
    kinds = " or ".join(match.kinds) if match.kinds else "element"
    article = "an" if kinds[0] in "aeiou" else "a"
    words = [f"{article} {kinds}"]
    if match.tags:
        words.append("tagged " + " and ".join(repr(t) for t in match.tags))
    if match.properties:
        words.append("with " + ", ".join(repr(k) for k in match.properties))
    if match.environment is not None:
        words.append(f"in {match.environment!r}")
    if match.inside is not None:
        words.append(f"inside {describe_match(match.inside)}")
    return " ".join(words)


def _common_problems(
    properties: Mapping[str, str],
    tags: frozenset[str],
    description: str,
    technology: str,
    require: Requirement,
) -> Iterator[str]:
    for key, test in require.properties.items():
        if key not in properties:
            yield f"no property {key!r}"
            continue
        problem = _value_problem(key, properties[key], test)
        if problem is not None:
            yield problem
    for tag in require.tags:
        if tag not in tags:
            yield f"not tagged {tag!r}"
    if require.description and not description.strip():
        yield "no description"
    if require.technology and not technology.strip():
        yield "no technology"


def _relationship_problems(
    index: ModelIndex,
    element: ModelElement,
    requirements: tuple[RelationshipRequirement, ...],
    incoming: bool,
) -> Iterator[str]:
    relationships = (
        index.incoming(element.id) if incoming else index.outgoing(element.id)
    )
    for requirement in requirements:
        count = 0
        for relationship in relationships:
            other_id = (
                relationship.source_id if incoming else relationship.destination_id
            )
            other = index.by_id.get(other_id)
            if requirement.other is not None and (
                other is None or not _element_matches(index, other, requirement.other)
            ):
                continue
            if not set(requirement.tags) <= relationship.all_tags:
                continue
            if not _properties_pass(relationship.properties, requirement.properties):
                continue
            count += 1
        if count >= requirement.minimum:
            continue
        direction = "incoming" if incoming else "outgoing"
        preposition = "from" if incoming else "to"
        tagged = "".join(f"{tag!r} " for tag in requirement.tags)
        plural = "" if requirement.minimum == 1 else "s"
        what = f"{direction} {tagged}relationship{plural}"
        if requirement.properties:
            what += " with " + ", ".join(repr(k) for k in requirement.properties)
        what += f" {preposition} {describe_match(requirement.other)}"
        if requirement.minimum == 1:
            yield f"no {what}"
        else:
            yield f"{count} of the {requirement.minimum} {what} it needs"


def _label(rule: SchemaRule) -> str:
    return f"{rule.id}: {rule.description}" if rule.description else rule.id


def _relationship_name(index: ModelIndex, relationship: ModelRelationship) -> str:
    def name(element_id: str) -> str:
        element = index.by_id.get(element_id)
        return element.name if element is not None else element_id

    arrow = f"{name(relationship.source_id)} -> {name(relationship.destination_id)}"
    if relationship.description:
        arrow += f" {relationship.description!r}"
    return f"relationship {arrow}"


def _unknown_keys(namespace: Namespace, properties: Mapping[str, str]) -> list[str]:
    """Keys in a closed namespace that it does not list."""
    start = f"{namespace.prefix}."
    return [
        key
        for key in properties
        if key.startswith(start) and key[len(start) :] not in namespace.keys
    ]


def check_schema(workspace: Workspace, schema: Schema) -> list[SchemaFinding]:
    """Check a workspace against a schema.

    Rules run in schema order, each over the model in declaration order;
    the closed namespaces are checked last.

    Returns:
        Every finding; an element breaking one rule several ways has a
        finding for each.
    """
    index = ModelIndex(workspace)
    found: list[SchemaFinding] = []
    for rule in schema.rules:
        code = f"schema:{rule.id}"
        if rule.elements is not None:
            for element in index.elements:
                if not _element_matches(index, element, rule.elements):
                    continue
                problems = list(
                    _common_problems(
                        element.properties,
                        element.all_tags,
                        element.description,
                        element.technology,
                        rule.require,
                    )
                )
                problems += _relationship_problems(
                    index, element, rule.require.incoming, True
                )
                problems += _relationship_problems(
                    index, element, rule.require.outgoing, False
                )
                for problem in problems:
                    message = (
                        f"{element.kind} {element.name!r}: {problem} ({_label(rule)})"
                    )
                    found.append(
                        SchemaFinding(code, message, rule.severity, element.id)
                    )
        if rule.relationships is not None:
            for relationship in index.relationships:
                if not _relationship_matches(index, relationship, rule.relationships):
                    continue
                for problem in _common_problems(
                    relationship.properties,
                    relationship.all_tags,
                    relationship.description,
                    relationship.technology,
                    rule.require,
                ):
                    message = f"{_relationship_name(index, relationship)}: {problem} ({_label(rule)})"
                    found.append(
                        SchemaFinding(
                            code, message, rule.severity, relationship.source_id
                        )
                    )

    for namespace in schema.namespaces:
        code = f"schema:namespace-{namespace.prefix}"
        known = ", ".join(sorted(namespace.keys))
        for element in index.elements:
            for key in _unknown_keys(namespace, element.properties):
                message = (
                    f"{element.kind} {element.name!r}: {key!r} is not a known "
                    f"{namespace.prefix}.* property (known: {known})"
                )
                found.append(
                    SchemaFinding(code, message, namespace.severity, element.id)
                )
        for relationship in index.relationships:
            if relationship.derived:
                continue
            for key in _unknown_keys(namespace, relationship.properties):
                message = (
                    f"{_relationship_name(index, relationship)}: {key!r} is not a "
                    f"known {namespace.prefix}.* property (known: {known})"
                )
                found.append(
                    SchemaFinding(
                        code, message, namespace.severity, relationship.source_id
                    )
                )
    return found
