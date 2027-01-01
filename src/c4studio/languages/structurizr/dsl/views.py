"""The ``views`` block."""

from __future__ import annotations

from c4studio.languages.structurizr.dsl.expressions import (
    evaluate as evaluate_expression,
)
from c4studio.languages.structurizr.dsl.expressions import (
    is_expression_term,
    parse_terms,
)
from c4studio.languages.structurizr.dsl.identifiers import Identifiers
from c4studio.languages.structurizr.dsl.styles import StylesParser
from c4studio.languages.structurizr.dsl.tokens import (
    ARROW,
    BANG,
    EOF,
    IDENT,
    LBRACE,
    NUMBER,
    RBRACE,
    STRING,
    WILDCARD,
)
from c4studio.models import (
    Animation,
    AutomaticLayout,
    FilterMode,
    PaperSize,
    RankDirection,
    Relationship,
    RelationshipView,
    View,
    ViewType,
    Workspace,
)
from c4studio.models.replication import (
    InstanceRelationship,
    replicated_relationships,
)

#: `paperSize <size>` values, matched case-insensitively.
_PAPER_SIZES = {size.value.lower(): size for size in PaperSize}

_RANK_DIRECTION_MAP = {
    "tb": RankDirection.TOP_BOTTOM,
    "bt": RankDirection.BOTTOM_TOP,
    "lr": RankDirection.LEFT_RIGHT,
    "rl": RankDirection.RIGHT_LEFT,
    "topbottom": RankDirection.TOP_BOTTOM,
    "bottomtop": RankDirection.BOTTOM_TOP,
    "leftright": RankDirection.LEFT_RIGHT,
    "rightleft": RankDirection.RIGHT_LEFT,
}


class ViewsParser(Identifiers, StylesParser):
    """Views of every type, and what each includes."""

    def _parse_views(self, ws: Workspace) -> None:
        self._advance()  # consume 'views'
        self._expect(LBRACE)
        while not self._match(RBRACE, EOF):
            self._guard(lambda: self._parse_views_item(ws))
        self._expect(RBRACE)

    def _parse_views_item(self, ws: Workspace) -> None:
        """Parse one statement of the ``views`` block."""
        tok = self._peek()
        if tok.type == BANG:
            self._parse_directive("views")
            return
        if tok.type != IDENT:
            self._advance()
            return
        kw = tok.value.lower()
        if kw == "systemlandscape":
            ws.views.append(self._parse_view(ViewType.SYSTEM_LANDSCAPE))
        elif kw == "systemcontext":
            ws.views.append(self._parse_view(ViewType.SYSTEM_CONTEXT))
        elif kw == "container":
            ws.views.append(self._parse_view(ViewType.CONTAINER))
        elif kw == "component":
            ws.views.append(self._parse_view(ViewType.COMPONENT))
        elif kw == "dynamic":
            ws.views.append(self._parse_view(ViewType.DYNAMIC))
        elif kw == "deployment":
            ws.views.append(self._parse_view(ViewType.DEPLOYMENT))
        elif kw == "custom":
            ws.views.append(self._parse_view(ViewType.CUSTOM))
        elif kw == "image":
            ws.views.append(self._parse_image_view())
        elif kw == "styles":
            self._parse_styles(ws)
        elif kw in ("theme", "themes"):
            self._parse_themes(ws)
        elif kw == "filtered":
            ws.views.append(self._parse_filtered_view())
        elif kw == "branding":
            self._advance()
            self._parse_branding(ws)
        elif kw == "terminology":
            self._advance()
            self._parse_terminology(ws)
        elif kw == "properties":
            # This is what upstream routes to the views configuration
            # (`PropertiesDslContext(workspace.getViews().getConfiguration())`).
            # It used to be skipped as an unsupported block, while
            # *workspace*-level properties were written here instead —
            # the two were the wrong way round.
            self._advance()
            ws.views.configuration.properties.update(self._parse_properties_block())
        else:
            self._skip_unknown("views")

    def _parse_view(self, view_type: ViewType) -> View:
        self._advance()  # consume keyword
        element_id = ""
        if view_type in (ViewType.SYSTEM_LANDSCAPE, ViewType.CUSTOM):
            pass  # unscoped views; the first token is the key
        elif self._match(WILDCARD):
            self._advance()  # deployment scope "*" means unscoped
        elif self._match(IDENT):
            raw_id = self._advance().value
            element_id = self._id_map.get(raw_id, raw_id)
        environment = ""
        if view_type == ViewType.DEPLOYMENT:
            # deployment <scope> <environment> [key] [title] [description]
            if self._match(STRING):
                environment = self._advance().text
            elif self._match(IDENT):
                environment = self._advance().value
                # An identifier here may name a deploymentEnvironment
                # rather than be the environment's own name, which is how
                # upstream resolves it too.
                environment = self._env_aliases.get(environment, environment)
        key = ""
        if self._match(IDENT):
            key = self._advance().value
        elif self._match(STRING):
            key = self._advance().text
        title = self._optional_string()
        description = self._optional_string()
        view = View(
            type=view_type,
            key=key or element_id or environment,
            element_id=element_id,
            title=title,
            description=description,
            environment=environment,
        )
        if self._match(LBRACE):
            self._expect(LBRACE)
            self._step_order = 0
            self._parallel_order = None
            while not self._match(RBRACE, EOF):
                self._guard(lambda: self._parse_view_item(view))
            self._expect(RBRACE)
        return view

    def _parse_image_view(self) -> View:
        """Parse ``image <*|element> [key] { <source keywords> }``.

        Body keywords: ``plantuml``/``mermaid``/``image`` with a
        source, ``kroki <format> <source>``, and ``title``. A source that is
        a file path must be quoted.
        """
        token = self._advance()  # consume 'image'
        element_id = ""
        if self._match(WILDCARD):
            self._advance()
        elif self._match(IDENT):
            raw_id = self._advance().value
            element_id = self._id_map.get(raw_id, raw_id)
        key = ""
        if self._match(IDENT):
            key = self._advance().value
        elif self._match(STRING):
            key = self._advance().text
        view = View(
            type=ViewType.IMAGE,
            key=key or element_id or "image",
            element_id=element_id,
        )
        self._warn(
            f"image view {view.key!r} is read and exported, but not drawn",
            line=token.line,
            column=token.column,
            end_column=token.end_column,
            code="view-not-drawn",
        )
        if self._match(LBRACE):
            self._expect(LBRACE)
            while not self._match(RBRACE, EOF):
                if not self._match(IDENT):
                    self._advance()
                    continue
                kw = self._advance().value.lower()
                if kw in ("plantuml", "mermaid", "image"):
                    view.content = self._optional_string()
                    view.content_type = kw
                elif kw == "kroki":
                    fmt = self._optional_ident()
                    view.content = self._optional_string()
                    view.content_type = f"kroki/{fmt}" if fmt else "kroki"
                elif kw == "title":
                    view.title = self._optional_string()
            self._expect(RBRACE)
        return view

    def _parse_filtered_view(self) -> View:
        """Parse ``filtered <baseKey> <include|exclude> <tags> [key] [title]``.

        Tags may be a single identifier or a quoted comma-separated list.
        """
        self._advance()  # consume 'filtered'
        base_key = ""
        if self._match(IDENT):
            base_key = self._advance().value
        elif self._match(STRING):
            base_key = self._advance().text

        mode = FilterMode.INCLUDE
        if self._match(IDENT):
            raw_mode = self._advance().value.lower()
            if raw_mode == "exclude":
                mode = FilterMode.EXCLUDE

        tags: list[str] = []
        if self._match(STRING):
            raw_tags = self._advance().text
            tags = [t.strip() for t in raw_tags.split(",") if t.strip()]
        elif self._match(IDENT):
            tags = [self._advance().value]

        key = ""
        if self._match(IDENT):
            key = self._advance().value
        elif self._match(STRING):
            key = self._advance().text
        title = self._optional_string()
        description = self._optional_string()
        if self._match(LBRACE):
            self._skip_block()

        return View(
            type=ViewType.FILTERED,
            key=key or f"{base_key}_{mode.value.lower()}",
            title=title,
            description=description,
            base_view_key=base_key,
            filter_mode=mode,
            filter_tags=tags,
        )

    def _parse_view_item(self, view: View) -> None:
        tok = self._peek()
        if tok.type == BANG:
            self._parse_directive("view")
            return
        # Dynamic views list ordered interaction steps: `a -> b "description"`.
        # Steps are stored as RelationshipViews whose id encodes the
        # endpoints (`src__dst`) and whose order is the 1-based step number.
        if (
            view.type == ViewType.DYNAMIC
            and tok.type == IDENT
            and self._lookahead_is_arrow()
        ):
            raw_src = self._advance().value
            self._expect(ARROW)
            raw_dst = self._expect(IDENT).value
            description = self._optional_string()
            self._optional_string()  # optional technology, not stored
            if self._match(LBRACE):
                self._skip_block()  # step metadata block, not stored
            src = self._id_map.get(raw_src, raw_src)
            dst = self._id_map.get(raw_dst, raw_dst)
            if self._parallel_order is None:
                self._step_order += 1
                order = self._step_order
            else:
                order = self._parallel_order
            view.relationship_views.append(
                RelationshipView(
                    id=f"{src}__{dst}",
                    description=description,
                    order=str(order),
                )
            )
            return
        if tok.type == IDENT:
            kw = tok.value.lower()
            if kw == "include":
                line = self._advance().line
                if self._capture_expression_line(view, "include", line):
                    return
                # Any mix on one line, as upstream: `include * extra`.
                while self._peek().line == line:
                    if self._match(WILDCARD):
                        self._advance()
                        view.include_all = True
                    elif self._match(IDENT):
                        ids = self._idents_on_line(line)
                        view.included_ids.extend(ids)
                        if view.type == ViewType.CUSTOM:
                            self._check_custom(ids, line)
                    else:
                        break
                return
            if kw == "exclude":
                line = self._advance().line
                if self._capture_expression_line(view, "exclude", line):
                    return
                view.excluded_ids.extend(self._idents_on_line(line))
                return
            if kw == "autolayout":
                # autoLayout [direction] [rankSeparation] [nodeSeparation]
                line = self._advance().line
                direction_str = ""
                if self._match(IDENT) and self._peek().line == line:
                    direction_str = self._advance().value.lower()
                rank_dir = _RANK_DIRECTION_MAP.get(
                    direction_str, RankDirection.TOP_BOTTOM
                )
                layout = AutomaticLayout(rank_direction=rank_dir)
                if self._match(NUMBER) and self._peek().line == line:
                    layout.rank_separation = int(self._advance().value)
                if self._match(NUMBER) and self._peek().line == line:
                    layout.node_separation = int(self._advance().value)
                view.auto_layout = layout
                return
            if kw == "title":
                self._advance()
                view.title = self._optional_string()
                return
            if kw == "description":
                self._advance()
                view.description = self._optional_string()
                return
            if kw == "default":
                self._advance()
                self._default_view_key = view.key
                return
            if kw == "properties":
                self._advance()
                view.properties.update(self._parse_properties_block())
                return
            if kw == "animation":
                self._advance()
                if self._match(LBRACE):
                    self._parse_animation(view)
                return
            if kw == "parallel" and view.type == ViewType.DYNAMIC:
                self._advance()
                self._parse_parallel(view)
                return
            if kw == "papersize":
                token = self._advance()
                raw = self._style_value()
                size = _PAPER_SIZES.get(raw.lower())
                if size is None:
                    self._warn(
                        f"unknown paperSize {raw!r}; ignored",
                        line=token.line,
                        column=token.column,
                        end_column=token.end_column,
                        code="unknown-paper-size",
                    )
                else:
                    view.paper_size = size
                return
        # Never a bare `advance()`: an unknown *block* dropped token by
        # token leaves its closing brace to be read as the end of this
        # view, taking every statement after it with it. That is what
        # `parallel` used to do (PP-186).
        self._skip_unknown(f"{view.type.value} view")

    def _check_custom(self, ids: list[str], line: int) -> None:
        """Say so when a custom view names what it cannot hold."""
        if self._ws is None:
            return
        custom = {element.id for element in self._ws.model.custom_elements}
        for eid in ids:
            element = self._ws.find_element(eid)
            if element is not None and eid not in custom:
                self._warn(
                    f"{getattr(element, 'name', eid)!r} is left out: a custom "
                    "view holds custom elements only",
                    line=line,
                    code="not-in-custom-view",
                )

    def _parse_parallel(self, view: View) -> None:
        """Parse ``parallel { … }``: every step inside shares one number.

        Upstream's dynamic views number a parallel block's steps alike, so
        the viewer shows them as one moment in the sequence rather than
        several.
        """
        if not self._match(LBRACE):
            return
        self._expect(LBRACE)
        self._step_order += 1
        self._parallel_order = self._step_order
        while not self._match(RBRACE, EOF):
            self._parse_view_item(view)
        self._expect(RBRACE)
        self._parallel_order = None

    def _parse_animation(self, view: View) -> None:
        """Parse ``animation { <ids...> ... }`` — one step per line."""
        self._expect(LBRACE)
        while not self._match(RBRACE, EOF):
            if self._match(IDENT):
                ids = self._idents_on_line(self._peek().line)
                if ids:
                    view.animations.append(
                        Animation(order=len(view.animations) + 1, element_ids=ids)
                    )
            else:
                self._advance()
        self._expect(RBRACE)

    def _capture_expression_line(self, view: View, mode: str, line: int) -> bool:
        """Defer an include/exclude line to the expression engine if needed.

        Returns True (and consumes the line) when it contains expression
        syntax; plain identifier lists return False and take the fast path.
        """
        i = self._pos
        collected: list[tuple[str, str]] = []
        while i < len(self._tokens):
            tok = self._tokens[i]
            if tok.line != line or tok.type in (LBRACE, RBRACE, EOF):
                break
            collected.append((tok.type, tok.value))
            i += 1
        if not collected or not is_expression_term(collected):
            return False
        self._pos = i
        text = " ".join(value for _, value in collected)
        if mode == "include":
            view.include_expressions.append(text)
        else:
            view.exclude_expressions.append(text)
        self._pending_expressions.append((view, mode, collected))
        return True

    def _resolve_pending_expressions(self, ws: Workspace) -> None:
        """Resolve deferred include/exclude expression lines against the model."""
        replicated: dict[str, list[InstanceRelationship]] = {}
        for view, mode, tokens in self._pending_expressions:
            candidates = ws.relationships
            stand_ins: dict[int, InstanceRelationship] = {}
            if view.type == ViewType.DEPLOYMENT:
                # Upstream's deployment view selects among the relationships
                # replicated onto instances, not the container-level ones,
                # so `exclude "webInst->apiInst"` must find one to match.
                env = view.environment
                if env not in replicated:
                    replicated[env] = list(replicated_relationships(ws, env))
                extra: list[Relationship] = []
                for copy in replicated[env]:
                    stand_in = copy.as_relationship()
                    stand_ins[id(stand_in)] = copy
                    extra.append(stand_in)
                candidates = [*ws.relationships, *extra]
            outcome = evaluate_expression(
                parse_terms(tokens), ws, candidates, self._resolve_id
            )
            if mode != "include":
                for rel in outcome.relationships:
                    inst_rel = stand_ins.get(id(rel))
                    if inst_rel is not None and (
                        inst_rel.pair not in view.excluded_instance_pairs
                    ):
                        view.excluded_instance_pairs.append(inst_rel.pair)
                outcome.relationships = [
                    r for r in outcome.relationships if id(r) not in stand_ins
                ]
            if mode == "include":
                for eid in sorted(outcome.element_ids):
                    if eid not in view.included_ids:
                        view.included_ids.append(eid)
            else:
                for eid in sorted(outcome.element_ids):
                    if eid not in view.excluded_ids:
                        view.excluded_ids.append(eid)
                for rel in outcome.relationships:
                    rel_id = self._ensure_rel_id(ws, rel)
                    if rel_id not in view.excluded_relationship_ids:
                        view.excluded_relationship_ids.append(rel_id)
