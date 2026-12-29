"""Model standards, checked the way a compiler checks code (PP-187).

`c4 check` answers "does this parse?". This answers "is this a good
model?" — orphaned elements, missing descriptions, duplicated
relationships, styles that match nothing. They are the review comments a
person would otherwise have to make every time, which is the point: a
rule enforces a standard without a review bottleneck.

Rules are small classes with a code, a summary and a `check`. They report
:class:`Diagnostic`, the same type the parser produces, so the webapp's
problems list and the VS Code Problems panel understand a lint finding
without knowing what linting is.

The built-in rules are **warnings**, never errors: a model that breaks a
house style still parses, still renders, and is still worth looking at.
The exit code is what makes CI care. A model schema (PP-280, PP-281)
adds the team's own rules, and those may be errors: a rule someone
marked ``error`` fails ``c4 lint`` even under ``--exit-zero``.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Protocol

from c4studio.diagnostics import Diagnostic, Severity
from c4studio.graph.highlight import unmatched
from c4studio.graph.notation import (
    BADGES,
    ELEMENT_MARKS,
    ELEMENT_STYLE,
    HIGHLIGHT,
    RELATIONSHIP_MARKS,
    RELATIONSHIP_STYLE,
    TAGS_PROTECTED,
    TAGS_SHOW,
    VIEW_SETTINGS,
    WORKSPACE_SETTINGS,
    problems,
    read_settings,
    tags_shown,
)
from c4studio.graph.panels import panel_sets
from c4studio.graph.titles import unset_names
from c4studio.graph.view_graph import (
    BADGE_COLOUR_PROPERTY,
    HEX_COLOUR,
    ICON_TINT_PROPERTY,
    LAYOUT_ENGINE_PROPERTY,
    LAYOUT_ENGINES,
    WORKSPACE_ICON_TAG,
    build_view_graph,
    group_wildcard_matches,
    icon_tint_is_valid,
)
from c4studio.lint.model import ModelElement, ModelIndex
from c4studio.lint.schema import Schema, check_schema
from c4studio.models import (
    Component,
    Container,
    Person,
    SoftwareSystem,
    Workspace,
)

#: Implicit tag per element type, as Structurizr applies them. Styles match
#: on these as readily as on an author's own tags, so a rule about unused
#: styles has to know them or it reports every default style as dead.
IMPLICIT_TAGS: dict[type, str] = {
    Person: "Person",
    SoftwareSystem: "Software System",
    Container: "Container",
    Component: "Component",
}


@dataclass(frozen=True)
class DependencyConfig:
    """What ``unbacked-dependency`` goes by (PP-414).

    Attributes:
        in_scope: The tag of what the change is about.
        planned: The tag of what does not exist yet.
        badges: How the badges that say it is known start.
    """

    in_scope: str = "In scope"
    planned: str = "planned"
    badges: tuple[str, ...] = ("ASM-", "RSK-")


@dataclass
class LintConfig:
    """What to check, and how strictly.

    Attributes:
        ignore: Rule codes to skip entirely.
        select: When non-empty, the only rule codes to run.
        naming: Regex per element keyword (``softwareSystem``,
            ``container``, …) that element names must match. Rules with no
            pattern configured do not run — a naming convention nobody
            wrote down is not a standard.
        dependency: The tags and badges ``unbacked-dependency`` reads.
    """

    ignore: set[str] = field(default_factory=set)
    select: set[str] = field(default_factory=set)
    naming: dict[str, str] = field(default_factory=dict)
    dependency: DependencyConfig = DependencyConfig()

    def wants(self, code: str) -> bool:
        """Whether a rule should run under this configuration."""
        if code in self.ignore:
            return False
        return not self.select or code in self.select


def _dependency_config(written: Any) -> DependencyConfig:
    """The ``unbacked-dependency`` object of a lint configuration."""
    if written is None:
        return DependencyConfig()
    where = "unbacked-dependency"
    if not isinstance(written, dict):
        raise ValueError(f"{where} must be an object")
    unknown = written.keys() - {"inScope", "planned", "badges"}
    if unknown:
        names = ", ".join(sorted(map(repr, unknown)))
        raise ValueError(f"{where} has inScope, planned and badges, not {names}")

    def tag(name: str, default: str) -> str:
        value = written.get(name, default)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{where}: {name} must be a tag")
        return value.strip()

    badges = written.get("badges", list(DependencyConfig.badges))
    if (
        not isinstance(badges, list)
        or not badges
        or not all(isinstance(b, str) and b.strip() for b in badges)
    ):
        raise ValueError(f'{where}: badges must be a list, such as ["ASM-", "RSK-"]')
    return DependencyConfig(
        in_scope=tag("inScope", DependencyConfig.in_scope),
        planned=tag("planned", DependencyConfig.planned),
        badges=tuple(b.strip() for b in badges),
    )


def load_config(path: Path) -> LintConfig:
    """Read a lint configuration from JSON.

    Args:
        path: File holding ``{"ignore": [...], "select": [...],
            "naming": {"container": "^[A-Z]"}, "unbacked-dependency":
            {"inScope": …, "planned": …, "badges": [...]}}``. Missing keys
            are defaults; a file that is not an object is treated as empty.

    Returns:
        The configuration.

    Raises:
        ValueError: If the file is not valid JSON, or its
            ``unbacked-dependency`` cannot be used.
    """
    data: Any = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        return LintConfig()
    return LintConfig(
        ignore={str(code) for code in data.get("ignore", [])},
        select={str(code) for code in data.get("select", [])},
        naming={str(k): str(v) for k, v in (data.get("naming") or {}).items()},
        dependency=_dependency_config(data.get(UnbackedDependency.code)),
    )


@dataclass(frozen=True)
class Element:
    """One element of the model, flattened for the rules.

    Attributes:
        id: The element's id — the DSL alias where it had one.
        name: Its name.
        kind: The DSL keyword that declared it.
        description: Its description, possibly empty.
        technology: Its technology, empty for people and systems.
        tags: Its own tags, without the implicit ones.
        parent: The name of the element it lives in, if any.
    """

    id: str
    name: str
    kind: str
    description: str
    technology: str
    tags: tuple[str, ...]
    parent: str | None = None


def elements(workspace: Workspace) -> Iterator[Element]:
    """Every person, system, container and component, in declaration order."""
    for person in workspace.model.people:
        yield Element(
            person.id, person.name, "person", person.description, "", tuple(person.tags)
        )
    for system in workspace.model.software_systems:
        yield Element(
            system.id,
            system.name,
            "softwareSystem",
            system.description,
            "",
            tuple(system.tags),
        )
        for container in system.containers:
            yield Element(
                container.id,
                container.name,
                "container",
                container.description,
                container.technology,
                tuple(container.tags),
                system.name,
            )
            for component in container.components:
                yield Element(
                    component.id,
                    component.name,
                    "component",
                    component.description,
                    component.technology,
                    tuple(component.tags),
                    container.name,
                )


class Rule(Protocol):
    """A model standard that can be checked."""

    code: str
    summary: str

    def check(self, workspace: Workspace) -> Iterable[tuple[str, str]]:
        """Yield ``(element id, message)`` for everything that breaks it."""


class OrphanElement:
    """An element nothing relates to, in either direction.

    Usually a leftover from a rename or a deletion. Occasionally
    deliberate — a system recorded for completeness — which is why this
    is a warning and why the rule can be switched off.

    **A parent counts as related when a child is.** Relationships are
    routinely declared at container level while the diagram people look
    at is the system context, and a view lifts them to the nearest
    visible ancestor for exactly that reason. Reporting the parent as an
    orphan would flag every well-modelled system in the samples — which
    is how a linter teaches people to turn it off.
    """

    code = "orphan-element"
    summary = "element has no relationships"

    def check(self, workspace: Workspace) -> Iterable[tuple[str, str]]:
        touched: set[str] = set()
        for relationship in workspace.relationships:
            touched.add(relationship.source_id)
            touched.add(relationship.destination_id)

        def connected(element_id: str, descendants: Iterable[str]) -> bool:
            return element_id in touched or any(d in touched for d in descendants)

        for person in workspace.model.people:
            if not connected(person.id, ()):
                yield person.id, f"person {person.name!r} has no relationships"
        for system in workspace.model.software_systems:
            component_ids = [
                component.id
                for container in system.containers
                for component in container.components
            ]
            container_ids = [container.id for container in system.containers]
            if not connected(system.id, container_ids + component_ids):
                yield (
                    system.id,
                    f"softwareSystem {system.name!r} has no relationships",
                )
                continue
            for container in system.containers:
                ids = [component.id for component in container.components]
                if not connected(container.id, ids):
                    yield (
                        container.id,
                        f"container {container.name!r} has no relationships",
                    )
                    continue
                for component in container.components:
                    if not connected(component.id, ()):
                        yield (
                            component.id,
                            f"component {component.name!r} has no relationships",
                        )


class MissingDescription:
    """An element with no description.

    The description is what a diagram shows under the name, and what a
    reader who did not build the system needs most.
    """

    code = "missing-description"
    summary = "element has no description"

    def check(self, workspace: Workspace) -> Iterable[tuple[str, str]]:
        for element in elements(workspace):
            if not element.description.strip():
                yield element.id, f"{element.kind} {element.name!r} has no description"


class MissingTechnology:
    """A container or component with no technology.

    People and software systems have none by design; containers and
    components are the level where "what is it built with" is the
    question being asked.
    """

    code = "missing-technology"
    summary = "container or component has no technology"

    def check(self, workspace: Workspace) -> Iterable[tuple[str, str]]:
        for element in elements(workspace):
            if element.kind in ("container", "component") and not (
                element.technology.strip()
            ):
                yield element.id, f"{element.kind} {element.name!r} has no technology"


class DuplicateRelationship:
    """The same relationship declared twice.

    Same source, same destination, same description — which draws one
    edge and leaves the reader wondering which line they are looking at.
    Two relationships between the same pair with *different* descriptions
    are ordinary and are not reported.
    """

    code = "duplicate-relationship"
    summary = "relationship declared more than once"

    def check(self, workspace: Workspace) -> Iterable[tuple[str, str]]:
        seen: set[tuple[str, str, str]] = set()
        for relationship in workspace.relationships:
            if relationship.linked_relationship_id:
                continue  # implied, not written by anyone
            key = (
                relationship.source_id,
                relationship.destination_id,
                relationship.description,
            )
            if key in seen:
                message = (
                    f"{relationship.source_id} -> {relationship.destination_id} "
                    f"{relationship.description!r} is declared more than once"
                )
                yield relationship.source_id, message
            seen.add(key)


def _boundary_tags(workspace: Workspace) -> set[str]:
    """Every tag a boundary in some view could be styled by."""
    tags: set[str] = set()
    if workspace.enterprise is not None:
        tags |= {"Boundary", "Boundary:Enterprise"}
    systems = workspace.model.software_systems
    if any(system.containers for system in systems):
        tags |= {"Boundary", "Boundary:SoftwareSystem"}
    containers = [c for system in systems for c in system.containers]
    if any(container.components for container in containers):
        tags |= {"Boundary", "Boundary:Container"}
    for element in elements(workspace):
        found = workspace.find_element(element.id)
        path = str(getattr(found, "group", "") or "")
        names = path.split("/") if path else []
        for depth, name in enumerate(names, start=1):
            tags |= {"Group", f"Group:{name}", f"Group:{'/'.join(names[:depth])}"}
    return tags


class UnusedStyle:
    """A style whose tag nothing carries.

    Silent by construction: the legend only lists styles in use, so a
    style that matches nothing simply never appears, and the author is
    left believing they styled something.
    """

    code = "unused-style"
    summary = "style matches no element or relationship"

    def check(self, workspace: Workspace) -> Iterable[tuple[str, str]]:
        element_tags: set[str] = {"Element"}
        for person in workspace.model.people:
            element_tags.update(person.tags)
            element_tags.add("Person")
        for system in workspace.model.software_systems:
            element_tags.update(system.tags)
            element_tags.add("Software System")
            for container in system.containers:
                element_tags.update(container.tags)
                element_tags.add("Container")
                for component in container.components:
                    element_tags.update(component.tags)
                    element_tags.add("Component")
        # Deployment elements carry their kind's tag as well (PP-256).
        nodes = list(workspace.model.deployment_nodes)
        while nodes:
            node = nodes.pop()
            element_tags.update(node.tags)
            element_tags.add("Deployment Node")
            for infrastructure in node.infrastructure_nodes:
                element_tags.update(infrastructure.tags)
                element_tags.add("Infrastructure Node")
            for system_instance in node.software_system_instances:
                element_tags.update(system_instance.tags)
                element_tags.add("Software System Instance")
            for container_instance in node.container_instances:
                element_tags.update(container_instance.tags)
                element_tags.add("Container Instance")
            nodes.extend(node.children)

        # And what boundaries go by (PP-364).
        element_tags.update(_boundary_tags(workspace))

        relationship_tags: set[str] = {"Relationship"}
        for relationship in workspace.relationships:
            relationship_tags.update(relationship.tags)

        styles = workspace.views.configuration.styles
        for style in styles.element_styles:
            # A `Perspective:` style is matched by perspective name, not by
            # a tag any element carries, so it is never "unused" here.
            if style.tag.startswith("Perspective:"):
                continue
            # Nor is the workspace logo's: it is read for its icon (PP-237).
            if style.tag == WORKSPACE_ICON_TAG:
                continue
            if style.tag not in element_tags and not any(
                group_wildcard_matches(style.tag, tag) for tag in element_tags
            ):
                yield "", f"element style {style.tag!r} matches no element"
        for rel_style in styles.relationship_styles:
            if rel_style.tag.startswith("Perspective:"):
                continue
            if rel_style.tag not in relationship_tags:
                yield (
                    "",
                    f"relationship style {rel_style.tag!r} matches no relationship",
                )


class InvalidBadgeColour:
    """A ``c4studio.badge`` style colour that is not a hex colour.

    The diagram ignores it and keeps the automatic colour, so without this
    a typo looks like a setting that does nothing (PP-208).
    """

    code = "invalid-badge-colour"
    summary = "c4studio.badge is not a #rgb or #rrggbb colour"

    def check(self, workspace: Workspace) -> Iterable[tuple[str, str]]:
        for style in workspace.views.configuration.styles.element_styles:
            value = style.properties.get(BADGE_COLOUR_PROPERTY)
            if value is not None and not HEX_COLOUR.fullmatch(value):
                message = (
                    f"element style {style.tag!r}: {BADGE_COLOUR_PROPERTY} "
                    f"{value!r} is not a #rgb or #rrggbb colour"
                )
                yield "", message


class InvalidIconTint:
    """An icon tint that is not ``true``, ``false`` or a hex colour.

    Ignored when drawn, so without this a typo would look like a setting
    that does nothing (PP-234).
    """

    code = "invalid-icon-tint"
    summary = "c4studio.iconTint is not true, false or a #rgb/#rrggbb colour"

    def check(self, workspace: Workspace) -> Iterable[tuple[str, str]]:
        for style in workspace.views.configuration.styles.element_styles:
            value = style.properties.get(ICON_TINT_PROPERTY)
            if value is not None and not icon_tint_is_valid(value):
                message = (
                    f"element style {style.tag!r}: {ICON_TINT_PROPERTY} "
                    f"{value!r} is not true, false or a #rgb/#rrggbb colour"
                )
                yield "", message


class InvalidLayoutEngine:
    """A ``c4studio.layout.engine`` that names no layout engine.

    The diagram falls back to the default engine, so without this a typo (``"elkk"``)
    would look like a setting that does nothing (PP-277).
    """

    code = "invalid-layout-engine"
    summary = "c4studio.layout.engine is not one of: " + ", ".join(LAYOUT_ENGINES)

    def check(self, workspace: Workspace) -> Iterable[tuple[str, str]]:
        allowed = ", ".join(LAYOUT_ENGINES)
        value = workspace.properties.get(LAYOUT_ENGINE_PROPERTY)
        if value is not None and value.strip().lower() not in LAYOUT_ENGINES:
            yield (
                "",
                f"workspace: {LAYOUT_ENGINE_PROPERTY} {value!r} is not one of {allowed}",
            )
        for view in workspace.views:
            value = view.properties.get(LAYOUT_ENGINE_PROPERTY)
            if value is not None and value.strip().lower() not in LAYOUT_ENGINES:
                message = (
                    f"view {view.key!r}: {LAYOUT_ENGINE_PROPERTY} {value!r} "
                    f"is not one of {allowed}"
                )
                yield "", message


class InvalidNotation:
    """A drawing setting whose value c4studio cannot use (PP-363).

    ``graph/notation.py`` lists them. An unusable value is ignored when the
    diagram is drawn, so without this a typo looks like a setting that does
    nothing. Theme files are checked with the workspace's own styles: they
    are usually the same team's.
    """

    code = "invalid-notation"
    summary = "a c4studio.* drawing setting has a value c4studio cannot use"

    def check(self, workspace: Workspace) -> Iterable[tuple[str, str]]:
        configuration = workspace.views.configuration
        for styles in (configuration.theme_file_styles, configuration.styles):
            for style in styles.element_styles:
                for problem in problems(ELEMENT_STYLE, style.properties):
                    yield "", f"element style {style.tag!r}: {problem}"
            for line in styles.relationship_styles:
                for problem in problems(RELATIONSHIP_STYLE, line.properties):
                    yield "", f"relationship style {line.tag!r}: {problem}"
        whole = (*VIEW_SETTINGS, *WORKSPACE_SETTINGS)
        for problem in problems(whole, workspace.properties):
            yield "", f"workspace: {problem}"
        for panels in panel_sets(workspace):
            for key in panels.unknown:
                yield (
                    "",
                    f"panels {panels.name!r}: {key!r} is not a view that can be drawn",
                )
        for view in workspace.views:
            for problem in problems(VIEW_SETTINGS, view.properties):
                yield "", f"view {view.key!r}: {problem}"
            asked = read_settings((HIGHLIGHT,), view.properties)
            if asked.get(HIGHLIGHT.field):
                drawn = build_view_graph(workspace, view)
                for term in unmatched(workspace, drawn, asked[HIGHLIGHT.field]):
                    message = f"{HIGHLIGHT.key}: {term!r} is nothing in the view"
                    yield "", f"view {view.key!r}: {message}"
            for name in unset_names(workspace, view):
                message = f"its title has ${{{name}}}, which no property sets"
                yield "", f"view {view.key!r}: {message}"
        settings = read_settings(WORKSPACE_SETTINGS, workspace.properties)
        protected = settings.get(TAGS_PROTECTED.field, [])
        model = ModelIndex(workspace)
        for element in model.elements:
            for problem in problems(ELEMENT_MARKS, element.properties):
                yield element.id, f"{element.name}: {problem}"
            asked = read_settings((TAGS_SHOW,), element.properties)
            _, usable = tags_shown(asked.get(TAGS_SHOW.field, []), (), protected)
            if not usable:
                written = element.properties[TAGS_SHOW.key]
                message = f"{TAGS_SHOW.key} {written!r} is not {TAGS_SHOW.expects}"
                yield element.id, f"{element.name}: {message}"
        for relationship in model.relationships:
            if relationship.derived:
                continue
            for problem in problems(RELATIONSHIP_MARKS, relationship.properties):
                ends = f"{relationship.source_id} -> {relationship.destination_id}"
                yield relationship.source_id, f"{ends}: {problem}"


class NamingConvention:
    """Element names that do not match a configured pattern.

    Does nothing until a pattern is configured: a convention nobody wrote
    down is not a standard, and guessing one would make the linter's
    first run a wall of noise.
    """

    code = "naming-convention"
    summary = "element name does not match the configured pattern"

    def __init__(self, patterns: dict[str, str]) -> None:
        self._patterns = {
            kind.lower(): re.compile(pattern) for kind, pattern in patterns.items()
        }

    def check(self, workspace: Workspace) -> Iterable[tuple[str, str]]:
        if not self._patterns:
            return
        for element in elements(workspace):
            pattern = self._patterns.get(element.kind.lower())
            if pattern is not None and not pattern.search(element.name):
                message = (
                    f"{element.kind} {element.name!r} does not match "
                    f"{pattern.pattern!r}"
                )
                yield element.id, message


class UnbackedDependency:
    """In-scope work that relies on something planned, and does not say so.

    What the change is about may depend on what another project has yet to
    deliver, as long as somebody wrote that down: a badge for the assumption
    or the risk, on the line or on what it leads to (PP-414).

    Something inside an in-scope element is in scope, and inside a planned
    one is planned; a badge on that planned one counts for what it holds.
    Tags are compared in any case. A model without the two tags has no
    findings.
    """

    code = "unbacked-dependency"
    summary = "in-scope element depends on a planned one with no assumption or risk"

    def __init__(self, config: DependencyConfig) -> None:
        self._config = config

    def _backed(self, properties: Mapping[str, str]) -> bool:
        badges = read_settings((BADGES,), properties).get(BADGES.field, [])
        return any(str(badge).startswith(self._config.badges) for badge in badges)

    def check(self, workspace: Workspace) -> Iterable[tuple[str, str]]:
        model = ModelIndex(workspace)

        def tagged(element_id: str, tag: str) -> list[ModelElement]:
            """The element and what holds it, up to the one with the tag."""
            element = model.by_id.get(element_id)
            chain = [element, *model.ancestors(element_id)] if element else []
            wanted = tag.casefold()
            for depth, at in enumerate(chain, start=1):
                if any(wanted == own.casefold() for own in at.tags):
                    return chain[:depth]
            return []

        for relationship in model.relationships:
            if relationship.derived:
                continue
            source = tagged(relationship.source_id, self._config.in_scope)
            target = tagged(relationship.destination_id, self._config.planned)
            if not source or not target:
                continue
            if self._backed(relationship.properties) or any(
                self._backed(element.properties) for element in target
            ):
                continue
            wanted = " or ".join(self._config.badges)
            article = "an" if wanted[0] in "AEIOU" else "a"
            message = (
                f"{source[0].name!r} depends on {target[0].name!r}, which is "
                f"{self._config.planned}: neither it nor the relationship has "
                f"{article} {wanted} badge"
            )
            yield relationship.source_id, message


def default_rules(config: LintConfig) -> list[Rule]:
    """Every rule, in report order, honouring ``config``."""
    rules: list[Rule] = [
        MissingDescription(),
        MissingTechnology(),
        OrphanElement(),
        DuplicateRelationship(),
        UnusedStyle(),
        InvalidBadgeColour(),
        InvalidIconTint(),
        InvalidLayoutEngine(),
        InvalidNotation(),
        NamingConvention(config.naming),
        UnbackedDependency(config.dependency),
    ]
    return [rule for rule in rules if config.wants(rule.code)]


def lint(
    workspace: Workspace,
    config: LintConfig | None = None,
    locations: dict[str, tuple[Path, int]] | None = None,
    schema: Schema | None = None,
) -> list[Diagnostic]:
    """Check ``workspace`` against the model standards, and its schema.

    Args:
        workspace: The parsed workspace.
        config: Which rules to run; all of them by default. Schema rules
            are switched on and off by their ``schema:<id>`` codes.
        locations: Element id → definition site, from
            :func:`c4studio.sources.element_locations`. When
            given, a finding points at the line that declares the element
            rather than at the file as a whole.
        schema: A model schema (PP-281), checked after the built-in rules.

    Returns:
        One :class:`Diagnostic` per finding, rule by rule, in declaration
        order within each rule. Built-in rules report warnings; a schema
        rule reports at its own severity.
    """
    settings = config or LintConfig()
    found: list[Diagnostic] = []

    def add(message: str, severity: Severity, code: str, element_id: str) -> None:
        path, line = (locations or {}).get(element_id, (None, None))
        found.append(
            Diagnostic(
                message=message,
                severity=severity,
                path=path,
                line=line,
                code=code,
                element_id=element_id or None,
            )
        )

    for rule in default_rules(settings):
        for element_id, message in rule.check(workspace):
            add(message, Severity.WARNING, rule.code, element_id)
    if schema is not None:
        for finding in check_schema(workspace, schema):
            if settings.wants(finding.code):
                add(finding.message, finding.severity, finding.code, finding.element_id)
    return found
