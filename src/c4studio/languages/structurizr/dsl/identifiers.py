"""Element ids: giving them out, and finding what one names."""

from __future__ import annotations

from collections.abc import Callable

from c4studio.languages.structurizr.dsl.base import ParserBase
from c4studio.languages.structurizr.dsl.tokens import Token
from c4studio.models import (
    Container,
    DeploymentNode,
    Relationship,
    SoftwareSystem,
    Workspace,
)


def _element_ids(ws: Workspace) -> set[str]:
    """Every element id in ``ws``: model elements, deployment nodes and instances."""
    ids: set[str] = {p.id for p in ws.people}
    ids.update(e.id for e in ws.model.custom_elements)
    for system in ws.software_systems:
        ids.add(system.id)
        for container in system.containers:
            ids.add(container.id)
            ids.update(component.id for component in container.components)
    stack = list(ws.deployment_nodes)
    while stack:
        node = stack.pop()
        ids.add(node.id)
        ids.update(n.id for n in node.infrastructure_nodes)
        ids.update(i.id for i in node.software_system_instances)
        ids.update(i.id for i in node.container_instances)
        stack.extend(node.children)
    return ids


def _search_deployment_nodes(
    nodes: list[DeploymentNode], target_id: str
) -> DeploymentNode | None:
    for node in nodes:
        if node.id == target_id:
            return node
        found = _search_deployment_nodes(node.children, target_id)
        if found is not None:
            return found
    return None


class Identifiers(ParserBase):
    """Identifiers, ids and the elements they stand for."""

    def _resolve_id(self, ref: str) -> str:
        return self._id_map.get(ref, ref)

    def _lookup(
        self,
        ref: str,
        scopes: tuple[str, ...] | None = None,
        env: str | None = None,
        accept: Callable[[str], bool] | None = None,
    ) -> str:
        """Resolve identifier ``ref`` to an element id, as upstream does.

        In hierarchical mode a reference inside an element's block is tried
        as a child of each enclosing element, innermost first; outside any
        element but inside a deployment environment, as a child of the
        environment. Either way it falls back to the identifier as written,
        which is all that flat mode does. ``scopes`` and ``env`` default to
        where the parser is now; ``accept``, when given, passes over a
        scoped match of the wrong kind, as upstream's type check does (an
        instance of `ss` inside a deployment node also called `ss`).
        """
        if self._hierarchical and ref:
            chain = tuple(self._scope_keys) if scopes is None else scopes
            environment = self._env_key if env is None else env
            prefixes = [*reversed(chain)] or ([environment] if environment else [])
            for key in prefixes:
                hit = self._id_map.get(f"{key}.{ref}")
                if hit is not None and (accept is None or accept(hit)):
                    return hit
        return self._id_map.get(ref, ref)

    def _qualify(self, alias: str | None, deployment_node: bool = False) -> str | None:
        """The identifier ``alias`` is registered under.

        Flat mode registers it as written. Hierarchical mode prefixes it
        with the enclosing element's identifier, or, for a top-level
        deployment node, its environment's (structurizr-java's
        `IdentifiersRegister.calculateHierarchicalIdentifier`).
        """
        if not alias or not self._hierarchical:
            return alias
        if self._scope_keys:
            return f"{self._scope_keys[-1]}.{alias}"
        if deployment_node and self._env_key:
            return f"{self._env_key}.{alias}"
        return alias

    def _claim_id(self, alias: str | None, name: str, at: Token) -> str:
        """The id of a new element: its alias, or a slug of its name.

        Names repeat (two systems may each have a "Database"), and an id
        may not (PP-343). The first keeps the plain id, so models without
        a repeat keep the ids they always had; a later one is prefixed
        with the id of what encloses it, as a hierarchical identifier is,
        and numbered if that is taken too.

        ``locations.element_locations`` follows the same rule.
        """
        base = alias or name.replace(" ", "_").lower()
        claimed = base
        if base in self._taken_ids:
            if alias and self._id_map.get(alias) == alias:
                self._warn(
                    f"identifier '{alias}' is already in use; "
                    "references to it now mean this element",
                    line=at.line,
                    column=at.column,
                    end_column=at.end_column,
                    code="duplicate-identifier",
                )
            scope = self._scope_keys[-1] if self._scope_keys else self._env_key
            if scope and not base.startswith(f"{scope}."):
                claimed = f"{scope}.{base}"
            claimed = self._unique_id(claimed)
        self._taken_ids.add(claimed)
        return claimed

    def _unique_id(self, base: str) -> str:
        """Return ``base`` or a numbered variant not yet used as an id."""
        taken = self._taken_ids | set(self._id_map.values())
        if base not in taken:
            return base
        n = 2
        while f"{base}_{n}" in taken:
            n += 1
        return f"{base}_{n}"

    def _ensure_rel_id(self, ws: Workspace, rel: Relationship) -> str:
        """Return the relationship's id, assigning the next free one if unset."""
        if not rel.id:
            taken = {r.id for r in ws.relationships if r.id}
            n = 1
            while str(n) in taken:
                n += 1
            rel.id = str(n)
        return rel.id

    def _report_unknown_ends(self, ws: Workspace) -> None:
        """Warn about a relationship end that names no element (PP-329).

        Upstream stops with an error; here the relationship is kept, as it
        always was, and drawn nowhere, but no longer silently. Under
        ``!identifiers hierarchical`` a bare name that is the last part of
        a dotted identifier is what a file written for flat mode says, so
        the warning names the dotted one.
        """
        known = _element_ids(ws)
        for rel in self._rel_buffer:
            tokens = self._rel_tokens.get(id(rel))
            if tokens is None:
                continue
            for end, tok in (
                (rel.source_id, tokens[0]),
                (rel.destination_id, tokens[1]),
            ):
                if tok is None or not end or end in known:
                    continue
                message = f"relationship end {end!r} names no element"
                if self._hierarchical:
                    near = sorted(k for k in self._id_map if k.endswith(f".{end}"))
                    if near:
                        message += f"; did you mean {' or '.join(near[:3])}?"
                self._warn(
                    message,
                    line=tok.line,
                    column=tok.column,
                    end_column=tok.end_column,
                    code="unknown-identifier",
                )

    def _find_deployment_node(
        self, ws: Workspace, parent_id: str | None
    ) -> DeploymentNode | None:
        if parent_id is None:
            return None
        return _search_deployment_nodes(ws.deployment_nodes, parent_id)

    def _find_system(
        self, ws: Workspace, parent_id: str | None
    ) -> SoftwareSystem | None:
        if parent_id is None:
            return None
        for s in ws.software_systems:
            if s.id == parent_id:
                return s
        return None

    def _find_container(self, ws: Workspace, parent_id: str | None) -> Container | None:
        if parent_id is None:
            return None
        for s in ws.software_systems:
            for c in s.containers:
                if c.id == parent_id:
                    return c
        return None
