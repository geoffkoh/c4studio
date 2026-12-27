"""The ``model`` block: elements, relationships and deployment."""

from __future__ import annotations

from typing import Any

from c4studio.languages.structurizr.dsl.bodies import Bodies
from c4studio.languages.structurizr.dsl.errors import ParseError
from c4studio.languages.structurizr.dsl.identifiers import Identifiers
from c4studio.languages.structurizr.dsl.tokens import (
    ARROW,
    BANG,
    EOF,
    EQUALS,
    IDENT,
    LBRACE,
    NUMBER,
    RBRACE,
    STRING,
    Token,
)
from c4studio.models import (
    Component,
    Container,
    ContainerInstance,
    CustomElement,
    DeploymentNode,
    Enterprise,
    InfrastructureNode,
    Location,
    Person,
    Relationship,
    SoftwareSystem,
    SoftwareSystemInstance,
    Workspace,
)

# Everything :meth:`ModelParser._parse_element` knows how to build. Named once
# so the aliased and unaliased statement paths cannot drift apart — which
# is how an aliased block came to be parsed as an element and leak its
# enclosing scope (PP-138).
_ELEMENT_KEYWORDS = frozenset(
    {
        "person",
        "softwaresystem",
        "container",
        "component",
        "deploymentnode",
        "infrastructurenode",
        "softwaresysteminstance",
        "containerinstance",
        "deploymentgroup",
        "element",
    }
)

# Child-element keywords allowed inside each element kind's body.
_CHILD_KEYWORDS: dict[str, tuple[str, ...]] = {
    "softwaresystem": ("container",),
    "container": ("component",),
    "deploymentnode": (
        "deploymentnode",
        "infrastructurenode",
        "softwaresysteminstance",
        "containerinstance",
    ),
}


class ModelParser(Identifiers, Bodies):
    """Elements of every kind, their bodies and their relationships."""

    @property
    def _current_group(self) -> str:
        return "/".join(g for g in self._group_stack if g)

    def _parse_model(self, ws: Workspace) -> None:
        self._advance()  # consume 'model'
        self._expect(LBRACE)
        while not self._match(RBRACE, EOF):
            self._guard(lambda: self._parse_model_item(ws, parent_id=None))
        self._expect(RBRACE)

    def _parse_model_item(self, ws: Workspace, parent_id: str | None) -> None:
        tok = self._peek()

        if tok.type == BANG:
            self._parse_directive("model")
            return

        # relationship: source -> dest ...
        if tok.type == IDENT and self._lookahead_is_arrow():
            self._parse_relationship()
            return

        # assignment: identifier = element_type ... or identifier = a -> b
        if tok.type == IDENT and self._lookahead_is_equals():
            alias = self._advance().value
            self._expect(EQUALS)
            if self._peek().type == IDENT and self._lookahead_is_arrow():
                self._parse_relationship()
                self._rel_aliases[alias] = self._rel_buffer[-1]
                return
            # `prod = deploymentEnvironment "..." { ... }` is not an
            # element and cannot go through _parse_element: that path would
            # read the name, meet the `{` it does not expect, and skip a
            # single token — leaving the body to be parsed as model
            # statements and the closing brace to end `model` early.
            # Upstream accepts the alias (StructurizrDslParser registers a
            # DeploymentEnvironment identifier for it), so accept it here
            # and remember what it points at.
            if (
                self._peek().type == IDENT
                and self._peek().value.lower() == "deploymentenvironment"
            ):
                env_name = self._parse_deployment_environment(ws, alias)
                if env_name:
                    self._env_aliases[alias] = env_name
                return
            # Anything else aliased that is not an element keyword — an
            # aliased `group`, a stray `enterprise`, some future block —
            # must be skipped *whole*. _parse_element would read a name,
            # meet the `{` it does not expect and drop one token, leaving
            # the body to be parsed as model statements and the closing
            # brace to end `model` early.
            following = self._peek()
            if (
                following.type != IDENT
                or following.value.lower() not in _ELEMENT_KEYWORDS
            ):
                self._skip_construct("model")
                return
            self._parse_element(ws, alias, parent_id)
            return

        # keyword elements without alias
        if tok.type == IDENT:
            kw = tok.value.lower()
            if kw in _ELEMENT_KEYWORDS:
                self._parse_element(ws, alias=None, parent_id=parent_id)
                return
            if kw == "enterprise":
                self._parse_enterprise(ws)
                return
            if kw == "group":
                self._parse_group(ws, parent_id)
                return
            if kw == "deploymentenvironment":
                self._parse_deployment_environment(ws)
                return
            if kw == "properties":
                self._advance()
                ws.model.properties.update(self._parse_properties_block())
                return

        self._skip_unknown("model")

    def _require_name(self, keyword: str, kw_tok: Token) -> str:
        """Read an element's name, which the DSL requires.

        Treating it as optional means a typo produces a nameless element
        rather than a complaint, and the author only finds out when the
        diagram is missing something.
        """
        name = self._optional_string()
        if not name:
            raise ParseError(
                f"{keyword} requires a name",
                line=kw_tok.line,
                column=kw_tok.column,
                end_column=kw_tok.end_column,
                code="missing-name",
            )
        return name

    def _existing_element(
        self, ws: Workspace, kw: str, name: str, parent_id: str | None
    ) -> Person | SoftwareSystem | Container | Component | None:
        """The element of this kind and name the base workspace declared.

        People and software systems are found in the model, containers in
        their system and components in their container — the scopes
        upstream searches. Other kinds are always declared afresh.
        """
        found: list[Person] | list[SoftwareSystem] | list[Container] | list[Component]
        if kw == "person":
            found = ws.people
        elif kw == "softwaresystem":
            found = ws.software_systems
        elif kw == "container":
            system = self._find_system(ws, parent_id)
            found = system.containers if system is not None else []
        elif kw == "component":
            container = self._find_container(ws, parent_id)
            found = container.components if container is not None else []
        else:
            return None
        return next((e for e in found if e.name == name), None)

    def _parse_element(
        self, ws: Workspace, alias: str | None, parent_id: str | None
    ) -> None:
        kw_tok = self._advance()
        kw = kw_tok.value.lower()
        alias = self._qualify(alias, deployment_node=kw == "deploymentnode")
        if kw in ("softwaresysteminstance", "containerinstance"):
            self._parse_instance(ws, kw, alias, parent_id, kw_tok)
            return
        name = self._require_name(kw_tok.value, kw_tok)
        # element <name> [metadata] [description] [tags] — custom elements
        # take a metadata string before the description.
        metadata = self._optional_string() if kw == "element" else ""
        description = self._optional_string()
        technology = (
            self._optional_string()
            if kw in ("container", "component", "deploymentnode", "infrastructurenode")
            else ""
        )
        tags_str = self._optional_string()
        tags = [t.strip() for t in tags_str.split(",")] if tags_str else []

        # deploymentNode <name> [description] [technology] [tags] [instances]
        instances = "1"
        if kw == "deploymentnode":
            # Either a bare count or a quoted expression; both are kept
            # verbatim so range syntax such as "0..N" survives.
            if self._match(NUMBER):
                instances = self._advance().value
            elif self._match(STRING):
                instances = self._advance().text or "1"

        # Extending a workspace, a declaration naming an element the base
        # already has means that element, as upstream's parsers look it up
        # by name before adding one (PP-210). Its alias, if any, now names
        # it too. Unlike upstream, an argument left out keeps the base's
        # value rather than resetting it: `softwareSystem "Shop" { … }` is
        # how an extension adds containers, not how it clears a description.
        if self._extending(kw_tok.line):
            existing = self._existing_element(ws, kw, name, parent_id)
            if existing is not None:
                if description:
                    existing.description = description
                if technology and hasattr(existing, "technology"):
                    existing.technology = technology
                existing.tags.extend(t for t in tags if t not in existing.tags)
                if alias:
                    self._id_map[alias] = existing.id
                if self._match(LBRACE):
                    self._parse_element_body(ws, existing, kw)
                return

        elem_id = "" if kw == "deploymentgroup" else self._claim_id(alias, name, kw_tok)

        if kw == "person":
            location = Location.EXTERNAL if "External" in tags else Location.UNSPECIFIED
            elem = Person(
                id=elem_id,
                name=name,
                description=description,
                tags=tags,
                location=location,
                group=self._current_group,
            )
            ws.people.append(elem)
            if alias:
                self._id_map[alias] = elem_id
            if self._match(LBRACE):
                self._parse_element_body(ws, elem, "person")
        elif kw == "softwaresystem":
            location = Location.EXTERNAL if "External" in tags else Location.UNSPECIFIED
            sys_elem = SoftwareSystem(
                id=elem_id,
                name=name,
                description=description,
                tags=tags,
                location=location,
                group=self._current_group,
            )
            ws.software_systems.append(sys_elem)
            if alias:
                self._id_map[alias] = elem_id
            if self._match(LBRACE):
                self._parse_element_body(ws, sys_elem, "softwaresystem")
        elif kw == "container":
            system = self._find_system(ws, parent_id)
            if system is not None:
                c = Container(
                    id=elem_id,
                    name=name,
                    description=description,
                    technology=technology,
                    tags=tags,
                    parent_id=system.id,
                    group=self._current_group,
                )
                system.containers.append(c)
                if alias:
                    self._id_map[alias] = elem_id
                if self._match(LBRACE):
                    self._parse_element_body(ws, c, "container")
        elif kw == "component":
            container = self._find_container(ws, parent_id)
            if container is not None:
                comp = Component(
                    id=elem_id,
                    name=name,
                    description=description,
                    technology=technology,
                    tags=tags,
                    parent_id=container.id,
                    group=self._current_group,
                )
                container.components.append(comp)
                if alias:
                    self._id_map[alias] = elem_id
                if self._match(LBRACE):
                    self._parse_element_body(ws, comp, "component")
        elif kw == "deploymentnode":
            parent_node = self._find_deployment_node(ws, parent_id)
            node = DeploymentNode(
                id=elem_id,
                name=name,
                description=description,
                technology=technology,
                instances=instances,
                tags=tags,
                environment=self._current_environment,
                parent_id=parent_node.id if parent_node is not None else "",
                group=self._current_group,
            )
            if parent_node is not None:
                parent_node.children.append(node)
            else:
                ws.deployment_nodes.append(node)
            if alias:
                self._id_map[alias] = elem_id
            if self._match(LBRACE):
                self._parse_element_body(ws, node, "deploymentnode")
        elif kw == "infrastructurenode":
            parent_node = self._find_deployment_node(ws, parent_id)
            infra = InfrastructureNode(
                id=elem_id,
                name=name,
                description=description,
                technology=technology,
                tags=tags,
                parent_id=parent_node.id if parent_node is not None else "",
                group=self._current_group,
            )
            if parent_node is not None:
                parent_node.infrastructure_nodes.append(infra)
            if alias:
                self._id_map[alias] = elem_id
            if self._match(LBRACE):
                self._parse_element_body(ws, infra, "infrastructurenode")
        elif kw == "deploymentgroup":
            # deploymentGroup declarations only feed the parser registry;
            # membership is recorded on instances, not the workspace.
            if name:
                self._deployment_groups[name] = name
                if alias:
                    self._deployment_groups[alias] = name
        elif kw == "element":
            custom = CustomElement(
                id=elem_id,
                name=name,
                metadata=metadata,
                description=description,
                tags=tags,
                group=self._current_group,
            )
            ws.model.custom_elements.append(custom)
            if alias:
                self._id_map[alias] = elem_id
            if self._match(LBRACE):
                self._parse_element_body(ws, custom, "element")

    def _parse_instance(
        self,
        ws: Workspace,
        kw: str,
        alias: str | None,
        parent_id: str | None,
        kw_tok: Token,
    ) -> None:
        """Parse ``softwareSystemInstance``/``containerInstance``.

        Syntax: ``<keyword> <identifier> [deploymentGroups] [tags]`` — a
        positional argument whose comma-separated items all name declared
        deployment groups is the group list; anything else is tags.
        """
        line = kw_tok.line
        ref = ""
        if self._match(IDENT) and self._peek().line == line:
            ref = self._advance().value
        elif self._match(STRING) and self._peek().line == line:
            ref = self._advance().text

        deployment_groups: list[str] = []
        tags: list[str] = []
        while self._match(STRING, IDENT) and self._peek().line == line:
            raw = self._advance().text
            items = [t.strip() for t in raw.split(",") if t.strip()]
            if items and all(item in self._deployment_groups for item in items):
                deployment_groups.extend(self._deployment_groups[i] for i in items)
            else:
                tags.extend(items)

        wanted = SoftwareSystem if kw == "softwaresysteminstance" else Container
        target_id = self._lookup(
            ref, accept=lambda eid: isinstance(ws.find_element(eid), wanted)
        )
        inst_id = (
            self._claim_id(alias, alias, kw_tok)
            if alias
            else self._unique_id(f"{target_id}_instance")
        )
        self._taken_ids.add(inst_id)
        parent_node = self._find_deployment_node(ws, parent_id)
        if kw == "softwaresysteminstance":
            inst = SoftwareSystemInstance(
                id=inst_id,
                software_system_id=target_id,
                environment=self._current_environment,
                deployment_groups=deployment_groups,
                tags=tags,
            )
            if parent_node is not None:
                parent_node.software_system_instances.append(inst)
            self._id_map[alias or inst_id] = inst_id
            if self._match(LBRACE):
                self._parse_element_body(ws, inst, kw)
        else:
            cont_inst = ContainerInstance(
                id=inst_id,
                container_id=target_id,
                environment=self._current_environment,
                deployment_groups=deployment_groups,
                tags=tags,
            )
            if parent_node is not None:
                parent_node.container_instances.append(cont_inst)
            self._id_map[alias or inst_id] = inst_id
            if self._match(LBRACE):
                self._parse_element_body(ws, cont_inst, kw)

    def _parse_element_body(self, ws: Workspace, element: Any, kind: str) -> None:
        """Parse the ``{ ... }`` body shared by every element kind.

        Handles the metadata keywords common to all elements, relationships,
        directives, ``group`` blocks, and the child-element keywords valid
        for ``kind``; anything else is skipped.
        """
        self._expect(LBRACE)
        children = _CHILD_KEYWORDS.get(kind, ())
        # Group context does not cross parent boundaries: a container of a
        # grouped system is not itself in the group (structurizr-java).
        saved_groups = self._group_stack
        self._group_stack = []
        self._scope_keys.append(element.id)
        try:
            while not self._match(RBRACE, EOF):
                before = self._pos
                self._guard(
                    lambda: self._parse_element_body_item(ws, element, kind, children)
                )
                # A guard that recovered without consuming anything would spin.
                if self._pos == before:
                    self._advance()
            self._expect(RBRACE)
        finally:
            self._scope_keys.pop()
            self._group_stack = saved_groups

    def _parse_element_body_item(
        self, ws: Workspace, element: Any, kind: str, children: tuple[str, ...]
    ) -> None:
        """Parse one statement of an element body."""
        tok = self._peek()
        if tok.type == BANG:
            previous = self._element_scope
            self._element_scope = element
            try:
                self._parse_directive("element")
            finally:
                self._element_scope = previous
            return
        if tok.type == ARROW or (tok.type == IDENT and self._lookahead_is_arrow()):
            self._parse_relationship(this_id=element.id)
            return
        if tok.type == IDENT and self._lookahead_is_equals():
            alias = self._advance().value
            self._expect(EQUALS)
            # `rel = user -> this` inside an element (upstream's
            # identifiers.dsl): an aliased relationship, not a child.
            if self._match(ARROW) or (
                self._match(IDENT) and self._lookahead_is_arrow()
            ):
                self._parse_relationship(this_id=element.id)
                self._rel_aliases[alias] = self._rel_buffer[-1]
                return
            if self._peek().value.lower() in children:
                self._parse_element(ws, alias=alias, parent_id=element.id)
            else:
                wrong = self._advance()
                self._warn(
                    f"{wrong.value!r} is not valid inside {kind}; skipped",
                    line=wrong.line,
                    column=wrong.column,
                    end_column=wrong.end_column,
                    code="unexpected-element",
                )
            return
        if tok.type == IDENT:
            kw = tok.value.lower()
            if kw in children:
                self._parse_element(ws, alias=None, parent_id=element.id)
                return
            if kw == "group":
                self._parse_group(ws, element.id)
                return
            if self._parse_common_element_keyword(element, kw):
                return
        self._skip_unknown(kind)

    def _parse_enterprise(self, ws: Workspace) -> None:
        self._advance()  # consume 'enterprise'
        name = self._optional_string()
        ws.enterprise = Enterprise(name=name)
        if self._match(LBRACE):
            self._expect(LBRACE)
            while not self._match(RBRACE, EOF):
                self._guard(lambda: self._parse_model_item(ws, parent_id=None))
            self._expect(RBRACE)

    def _parse_group(self, ws: Workspace, parent_id: str | None) -> None:
        """Parse ``group "Name" { ... }``; members record the group path.

        Nested group paths join with ``/`` and set the
        ``structurizr.groupSeparator`` model property, matching
        structurizr-java.
        """
        self._advance()  # consume 'group'
        name = self._optional_string()
        self._group_stack.append(name)
        if len(self._group_stack) > 1:
            ws.model.properties.setdefault("structurizr.groupSeparator", "/")
        if self._match(LBRACE):
            self._expect(LBRACE)
            while not self._match(RBRACE, EOF):
                self._guard(lambda: self._parse_model_item(ws, parent_id))
            self._expect(RBRACE)
        self._group_stack.pop()

    def _parse_deployment_environment(
        self, ws: Workspace, alias: str | None = None
    ) -> str:
        """Parse ``deploymentEnvironment "Name" { ... }``.

        Deployment nodes and instances created inside the block are stamped
        with the environment name so deployment views can filter on it.

        Returns:
            The environment name, so an aliased declaration can record what
            its identifier refers to.
        """
        kw_tok = self._advance()  # consume keyword
        env_name = self._optional_string() or self._optional_ident()
        if not env_name:
            raise ParseError(
                "deploymentEnvironment requires a name",
                line=kw_tok.line,
                column=kw_tok.column,
                end_column=kw_tok.end_column,
                code="missing-name",
            )
        if env_name and env_name not in ws.model.deployment_environments:
            ws.model.deployment_environments.append(env_name)
        previous = self._current_environment
        previous_key = self._env_key
        self._current_environment = env_name
        # Upstream gives an unaliased environment a generated identifier,
        # reachable only from inside it; its name serves here.
        self._env_key = alias or env_name.replace(" ", "_")
        if self._match(LBRACE):
            self._expect(LBRACE)
            while not self._match(RBRACE, EOF):
                self._guard(lambda: self._parse_model_item(ws, parent_id=None))
            self._expect(RBRACE)
        self._current_environment = previous
        self._env_key = previous_key
        return env_name

    def _parse_relationship(self, this_id: str | None = None) -> None:
        src_tok: Token | None = None
        if self._match(ARROW):
            # implicit source: `-> dst ...` inside an element body
            self._advance()
            src = this_id or ""
        else:
            src_tok = self._advance()
            src = src_tok.value
            self._expect(ARROW)
        if not self._match(IDENT):
            tok = self._peek()
            raise ParseError(
                f"relationship requires a destination, got {tok.value!r}"
                if tok.type != EOF
                else "relationship requires a destination",
                line=tok.line,
                column=tok.column,
                end_column=tok.end_column,
                code="missing-destination",
            )
        dst_tok = self._advance()
        dst = dst_tok.value
        if this_id is not None:
            if src.lower() == "this":
                src = this_id
            if dst.lower() == "this":
                dst = this_id
        description = self._optional_string()
        technology = self._optional_string()
        # source/destination hold raw DSL identifiers; parse() resolves them
        # once the whole model is known.
        rel = Relationship(
            source_id=src,
            destination_id=dst,
            description=description,
            technology=technology,
        )
        tags_str = self._optional_string()
        if tags_str:
            rel.tags.extend(t.strip() for t in tags_str.split(",") if t.strip())
        if self._match(LBRACE):
            self._parse_relationship_body(rel)
        if self._hierarchical:
            self._rel_context[id(rel)] = (tuple(self._scope_keys), self._env_key)
        # `this` was replaced by the element's own id, which always exists.
        self._rel_tokens[id(rel)] = (
            src_tok
            if src_tok is not None and src_tok.value.lower() != "this"
            else None,
            dst_tok,
        )
        self._rel_buffer.append(rel)

    def _parse_relationship_body(self, rel: Relationship) -> None:
        """Parse a relationship's nested block: tags, url, properties, perspectives.

        Those four are the whole vocabulary, here and upstream: a relationship
        block is a `ModelItemDslContext`, and `StructurizrDslParser` gates
        exactly `tags`/`tag`, `url`, `properties` and `perspectives` on it.
        `technology` and `description` are *not* among them — they are set
        positionally on the `->` line, or in bulk via `!relationships`.

        Anything else is reported rather than dropped. It used to be dropped,
        which is what made `!relationship r { technology "grpc" }` look like
        the directive did nothing at all.
        """
        self._expect(LBRACE)
        while not self._match(RBRACE, EOF):
            if not self._match(IDENT):
                self._advance()
                continue
            kw = self._peek_value().lower()
            if kw in ("tag", "tags"):
                line = self._advance().line
                while self._match(STRING) and self._peek().line == line:
                    raw = self._advance().text
                    rel.tags.extend(t.strip() for t in raw.split(",") if t.strip())
            elif kw == "url":
                self._advance()
                rel.url = self._optional_string()
            elif kw == "properties":
                self._advance()
                rel.properties.update(self._parse_properties_block())
            elif kw == "perspectives":
                self._advance()
                self._parse_perspectives_block(rel.perspectives)
            else:
                token = self._advance()
                hint = ""
                if kw in ("technology", "description"):
                    hint = (
                        f"; {kw} is set on the relationship's own line, "
                        f"or in bulk with !relationships"
                    )
                self._warn(
                    f"unknown relationship property {token.value!r}; ignored{hint}",
                    line=token.line,
                    code="unknown-relationship-property",
                    column=token.column,
                    end_column=token.end_column,
                )
        self._expect(RBRACE)
