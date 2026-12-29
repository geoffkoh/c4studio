"""Styles, themes, branding and terminology."""

from __future__ import annotations

from c4studio.graph.notation import (
    ELEMENT_STYLE,
    LABEL_POSITION,
    SHAPE,
    SIZED_SHAPES,
    read_settings,
)
from c4studio.icons.images import MAX_ICON_BYTES, file_data_uri
from c4studio.languages.structurizr.dsl.bodies import Bodies
from c4studio.languages.structurizr.dsl.tokens import (
    DOT,
    EOF,
    IDENT,
    LBRACE,
    NUMBER,
    RBRACE,
    STRING,
    Token,
)
from c4studio.models import (
    Border,
    Branding,
    ColorScheme,
    ElementStyle,
    Font,
    IconPosition,
    LineStyle,
    RelationshipStyle,
    Routing,
    Shape,
    Workspace,
)
from c4studio.themes import ThemeLoadError, load_theme_file

_SHAPE_MAP = {shape.value.lower(): shape for shape in Shape}

_BORDER_MAP = {border.value.lower(): border for border in Border}

_LINE_STYLE_MAP = {line_style.value.lower(): line_style for line_style in LineStyle}

_ROUTING_MAP = {routing.value.lower(): routing for routing in Routing}

_ICON_POSITION_MAP = {pos.value.lower(): pos for pos in IconPosition}

#: Every element style property this parser recognises. A name outside this
#: set is a typo or a Structurizr feature we have not met, and either way the
#: author deserves to be told rather than have it vanish (PP-108).
_ELEMENT_STYLE_PROPS = frozenset(
    {
        "background",
        "color",
        "colour",
        "stroke",
        "strokewidth",
        "shape",
        "border",
        "icon",
        "iconposition",
        "fontsize",
        "opacity",
        "width",
        "height",
        "metadata",
        "description",
        "properties",
    }
)

#: Recognised, stored, and round-tripped through JSON export — but no
#: renderer draws them. Setting one has no visible effect, so it warns.
_UNPAINTED_ELEMENT_STYLE_PROPS = frozenset({"fontsize", "iconposition"})

#: Drawn only by a style whose shape keeps the size it is given.
_SIZE_PROPS = frozenset({"width", "height"})


def _keeps_its_size(style: ElementStyle) -> bool:
    drawn = read_settings(ELEMENT_STYLE, style.properties)
    shape = drawn.get(SHAPE.field) or (style.shape and style.shape.value)
    return shape in SIZED_SHAPES or drawn.get(LABEL_POSITION.field) == "below"


# terminology keyword → Terminology attribute
_TERMINOLOGY_FIELDS = {
    "enterprise": "enterprise",
    "person": "person",
    "softwaresystem": "software_system",
    "container": "container",
    "component": "component",
    "code": "code",
    "deploymentnode": "deployment_node",
    "infrastructurenode": "infrastructure_node",
    "relationship": "relationship",
}


class StylesParser(Bodies):
    """How things are drawn: the ``styles`` block and what sits beside it."""

    # structurizr-java resolves the name "default" to this URL
    # (ThemeParser.DEFAULT_THEME_URL); it is the only built-in alias, as
    # every other name is a runtime-installed theme, which has no
    # equivalent here.
    _DEFAULT_THEME_NAME = "default"

    _DEFAULT_THEME_URL = "https://static.structurizr.com/themes/default/theme.json"

    def _parse_themes(self, ws: Workspace) -> None:
        """Parse ``theme <name|url|file>`` / ``themes <name|url|file> ...``.

        A bare name is a valid alias, and ``default`` is the one
        structurizr-java defines. A quoted value that is not a URL is a
        theme file, inlined where it is declared (PP-199).
        """
        keyword = self._advance()
        themes = ws.views.configuration.themes
        # Bounded to the keyword's own line: an unquoted name is an IDENT,
        # and without this the next statement would be swallowed as a theme.
        while self._match(STRING, IDENT) and self._peek().line == keyword.line:
            token = self._advance()
            value = token.text
            if not value:
                continue
            if token.type == IDENT:
                if value.lower() == self._DEFAULT_THEME_NAME:
                    themes.append(self._DEFAULT_THEME_URL)
                else:
                    self._warn(
                        f"unknown theme name {value!r}; only 'default' and "
                        "URLs are supported",
                        line=token.line,
                        column=token.column,
                        end_column=token.end_column,
                        code="unknown-theme",
                    )
                continue
            if "://" in value:
                themes.append(value)
            else:
                self._inline_file_theme(ws, value, token)

    def _inline_file_theme(self, ws: Workspace, target: str, token: Token) -> None:
        """Copy a theme file's styles into the workspace, as upstream does.

        structurizr-java inlines a file theme rather than referencing it
        (``ThemeUtils.inlineAllStylesFromTheme``): its styles join the
        workspace's own, and every relative icon becomes a ``data:`` URI.
        The result needs no network and no file server, and a JSON export
        carries the styles rather than a path nothing else can resolve.

        One deliberate difference: upstream merges at the point the
        ``theme`` line appears, so order decides who wins. Here a file
        theme is held apart (``Configuration.theme_file_styles``) and
        applied like a fetched one — before the workspace's own styles,
        which always win — so URL and file themes follow one rule, and
        lint does not report a theme's unused tags as the author's.

        Upstream throws on a missing or broken file. Here it fails soft,
        like every other construct this parser cannot use: a diagnostic,
        and the diagram renders without the theme.
        """
        where = {
            "line": token.line,
            "column": token.column,
            "end_column": token.end_column,
        }
        if self._base_dir is None:
            self._warn(
                f"theme file {target!r} needs a file context; parse from a "
                "file instead of a string",
                code="theme-not-found",
                **where,
            )
            return
        path = ((self._dir_for(token.line) or self._base_dir) / target).resolve()
        try:
            styles = load_theme_file(path)
        except OSError:
            self._warn(
                f"theme file not found: {target!r} ({path})",
                code="theme-not-found",
                **where,
            )
            return
        except ThemeLoadError as exc:
            self._warn(
                f"theme file {target!r} is not a valid theme: {exc}",
                code="invalid-theme",
                **where,
            )
            return
        inlined = ws.views.configuration.theme_file_styles
        inlined.element_styles.extend(styles.element_styles)
        inlined.relationship_styles.extend(styles.relationship_styles)

    def _style_icon(self, value: str, token: Token) -> str:
        """An element style's ``icon``, with a file embedded (PP-232).

        As upstream's ``ElementStyleParser.parseIcon``: a URL or ``data:``
        URI stands as written, and anything else is a file relative to the
        one the style is written in (an ``!include``-d fragment included),
        read into a ``data:`` URI so every surface can draw it with no file
        server. Upstream throws on a missing file; here it is a warning and
        the box draws without the icon.
        """
        if not value or value.startswith(("http://", "https://", "data:")):
            return value
        where = {
            "line": token.line,
            "column": token.column,
            "end_column": token.end_column,
        }
        origin, _ = self._source_map.resolve(token.line)
        directory = origin.parent if origin is not None else self._dir_for(token.line)
        if directory is None:
            self._warn(
                f"icon file {value!r} needs a file context; parse from a file "
                "instead of a string",
                code="icon-not-found",
                **where,
            )
            return ""
        path = (directory / value).resolve()
        if not path.is_file():
            self._warn(
                f"icon file not found: {value!r} ({path})",
                code="icon-not-found",
                **where,
            )
            return ""
        embedded = file_data_uri(path)
        if embedded is None:
            self._warn(
                f"icon file {value!r} is not a supported image (PNG, JPEG, "
                f"GIF, SVG or WebP, up to {MAX_ICON_BYTES // 1024} KB)",
                code="icon-not-found",
                **where,
            )
            return ""
        return embedded

    def _parse_branding(self, ws: Workspace) -> None:
        """Parse ``branding { logo <url> font <name> [url] }``."""
        if not self._match(LBRACE):
            return
        self._expect(LBRACE)
        branding = ws.views.configuration.branding or Branding()
        while not self._match(RBRACE, EOF):
            if not self._match(IDENT):
                self._advance()
                continue
            kw = self._advance().value.lower()
            if kw == "logo":
                branding.logo = self._optional_string()
            elif kw == "font":
                branding.font = Font(
                    name=self._optional_string(), url=self._optional_string()
                )
        self._expect(RBRACE)
        ws.views.configuration.branding = branding

    def _parse_terminology(self, ws: Workspace) -> None:
        """Parse ``terminology { <element kind> <label> ... }``."""
        if not self._match(LBRACE):
            return
        self._expect(LBRACE)
        terminology = ws.views.configuration.terminology
        while not self._match(RBRACE, EOF):
            if not self._match(IDENT):
                self._advance()
                continue
            kw = self._advance().value.lower()
            attr = _TERMINOLOGY_FIELDS.get(kw)
            value = self._optional_string()
            if attr and value:
                setattr(terminology, attr, value)
        self._expect(RBRACE)

    def _parse_styles(self, ws: Workspace) -> None:
        """Parse a views-level ``styles`` block into the view configuration.

        Supports ``element "Tag" { ... }`` and ``relationship "Tag" { ... }``
        rules; unknown rule kinds and properties are skipped.
        """
        self._advance()  # consume 'styles'
        if not self._match(LBRACE):
            return
        self._expect(LBRACE)
        styles = ws.views.configuration.styles
        while not self._match(RBRACE, EOF):
            kw = self._peek_value().lower() if self._match(IDENT) else ""
            if kw == "element":
                self._advance()
                style = ElementStyle(tag=self._optional_string())
                variants = self._parse_element_style_body(style)
                styles.element_styles.append(style)
                styles.element_styles.extend(variants)
            elif kw == "relationship":
                self._advance()
                rel_style = RelationshipStyle(tag=self._optional_string())
                rel_variants = self._parse_relationship_style_body(rel_style)
                styles.relationship_styles.append(rel_style)
                styles.relationship_styles.extend(rel_variants)
            else:
                self._advance()
        self._expect(RBRACE)

    def _is_whole(self, value: str, prop: Token, tag: str, instead: str) -> bool:
        """Whether a width is one the language takes; a fraction is not.

        ``1.5`` was read as ``1`` without a word (PP-363): the tokeniser
        splits it, and the rest was skipped. Structurizr refuses it.
        """
        fraction = value
        if self._match(DOT):
            self._advance()
            rest = self._advance().value if self._match(NUMBER) else ""
            fraction = f"{value}.{rest}"
        if fraction.isdigit():
            return True
        self._warn(
            f"{prop.value} {fraction!r} on tag {tag!r} is not a whole number; "
            f"ignored. For a fraction set the {instead!r} property",
            line=prop.line,
            code="fractional-width",
            column=prop.column,
            end_column=prop.end_column,
        )
        return False

    def _parse_element_style_body(self, style: ElementStyle) -> list[ElementStyle]:
        """Parse an element style block; returns light/dark variant styles."""
        variants: list[ElementStyle] = []
        sizes: list[Token] = []
        if not self._match(LBRACE):
            return variants
        self._expect(LBRACE)
        while not self._match(RBRACE, EOF):
            if not self._match(IDENT):
                self._advance()
                continue
            prop_token = self._advance()
            prop = prop_token.value.lower()
            if prop == "properties" and self._match(LBRACE):
                # A style is a PropertyHolder upstream (`AbstractStyle`), so
                # this is the documented place for anything the language
                # itself has no keyword for — see `c4studio.legend`.
                style.properties.update(self._parse_properties_block())
                continue
            if prop in ("light", "dark") and self._match(LBRACE):
                variant = ElementStyle(
                    tag=style.tag,
                    color_scheme=(
                        ColorScheme.LIGHT if prop == "light" else ColorScheme.DARK
                    ),
                )
                variants.append(variant)
                variants.extend(self._parse_element_style_body(variant))
                continue
            value = self._style_value()
            if prop == "background":
                style.background = value
            elif prop in ("color", "colour"):
                style.color = value
            elif prop == "stroke":
                style.stroke = value
            elif prop == "strokewidth" and self._is_whole(
                value, prop_token, style.tag, "c4studio.strokeWidth"
            ):
                style.stroke_width = int(value)
            elif prop == "shape":
                style.shape = _SHAPE_MAP.get(value.lower())
            elif prop == "border":
                style.border = _BORDER_MAP.get(value.lower())
            elif prop == "icon":
                style.icon_source = value
                style.icon = self._style_icon(value, prop_token)
            elif prop == "iconposition":
                style.icon_position = _ICON_POSITION_MAP.get(value.lower())
            elif prop == "fontsize" and value.isdigit():
                style.font_size = int(value)
            elif prop == "opacity" and value.isdigit():
                style.opacity = int(value)
            elif prop == "width" and value.isdigit():
                style.width = int(value)
            elif prop == "height" and value.isdigit():
                style.height = int(value)
            elif prop == "metadata":
                style.metadata = value.lower() == "true"
            elif prop == "description":
                style.description = value.lower() == "true"
            # The value token has been consumed either way; what is left is
            # deciding whether to say something about the property name.
            if prop not in _ELEMENT_STYLE_PROPS:
                self._warn(
                    f"unknown element style property {prop!r} "
                    f"on tag {style.tag!r}; ignored",
                    line=prop_token.line,
                    code="unknown-style-property",
                    column=prop_token.column,
                    end_column=prop_token.end_column,
                )
            elif prop in _SIZE_PROPS:
                sizes.append(prop_token)
            elif prop in _UNPAINTED_ELEMENT_STYLE_PROPS:
                self._warn(
                    f"element style property {prop!r} on tag {style.tag!r} "
                    "is parsed and exported but not drawn by any renderer",
                    line=prop_token.line,
                    code="ignored-style-property",
                    column=prop_token.column,
                    end_column=prop_token.end_column,
                )
        for size in () if _keeps_its_size(style) else sizes:
            self._warn(
                f"element style property {size.value.lower()!r} on tag "
                f"{style.tag!r} is only drawn for a Circle, Ellipse or Diamond, or with "
                f"{LABEL_POSITION.key} below: other boxes follow their text",
                line=size.line,
                code="ignored-style-property",
                column=size.column,
                end_column=size.end_column,
            )
        self._expect(RBRACE)
        return variants

    def _parse_relationship_style_body(
        self, style: RelationshipStyle
    ) -> list[RelationshipStyle]:
        """Parse a relationship style block; returns light/dark variants."""
        variants: list[RelationshipStyle] = []
        if not self._match(LBRACE):
            return variants
        self._expect(LBRACE)
        while not self._match(RBRACE, EOF):
            if not self._match(IDENT):
                self._advance()
                continue
            prop_token = self._advance()
            prop = prop_token.value.lower()
            if prop == "properties" and self._match(LBRACE):
                style.properties.update(self._parse_properties_block())
                continue
            if prop in ("light", "dark") and self._match(LBRACE):
                variant = RelationshipStyle(
                    tag=style.tag,
                    color_scheme=(
                        ColorScheme.LIGHT if prop == "light" else ColorScheme.DARK
                    ),
                )
                variants.append(variant)
                variants.extend(self._parse_relationship_style_body(variant))
                continue
            value = self._style_value()
            if prop in ("color", "colour"):
                style.color = value
            elif prop == "thickness" and self._is_whole(
                value, prop_token, style.tag, "c4studio.thickness"
            ):
                style.thickness = int(value)
            elif prop == "width" and value.isdigit():
                style.width = int(value)
            elif prop == "fontsize" and value.isdigit():
                style.font_size = int(value)
            elif prop == "dashed":
                style.dashed = value.lower() == "true"
            elif prop == "style":
                style.style = _LINE_STYLE_MAP.get(value.lower())
            elif prop == "routing":
                style.routing = _ROUTING_MAP.get(value.lower())
            elif prop == "jump":
                style.jump = value.lower() == "true"
            elif prop == "position" and value.isdigit():
                style.position = int(value)
            elif prop == "opacity" and value.isdigit():
                style.opacity = int(value)
            elif prop == "metadata":
                style.metadata = value.lower() == "true"
            elif prop == "description":
                style.description = value.lower() == "true"
        self._expect(RBRACE)
        return variants
