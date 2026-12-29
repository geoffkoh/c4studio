"""FINOS CALM, as the rest of c4studio asks about it."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from c4studio.diagnostics import Diagnostic
from c4studio.languages.base import (
    Checked,
    Exported,
    ExportError,
    Language,
    StyleLocation,
    StylePlan,
    StyleRequest,
    Timeline,
    is_theme,
)
from c4studio.languages.calm import (
    LOCKED_REASON,
    CalmLoadError,
    calm_locked,
    calm_watched_files,
    load_calm,
    project_calm,
    read_calm,
    theme_edit,
    theme_references,
)
from c4studio.languages.calm.locations import calm_locations
from c4studio.languages.calm.style_plan import plan_style
from c4studio.languages.calm.timeline import is_timeline, read_timeline
from c4studio.languages.calm.writer import CalmExportError, export_calm
from c4studio.models import Workspace


class Calm(Language):
    """A FINOS CALM architecture.

    The Studio edits it as text, like DSL, unless its metadata locks it
    (PP-322). It has no tags, so its colours are in a theme file and one
    element cannot be recoloured alone (PP-324).
    """

    name = "calm"
    title = "CALM"
    json_sign = "CALM `nodes`"
    styles_editable = True
    can_lock = True
    export_format = "calm"
    exports_one_environment = True
    # Written back as it was: reading it into the model and out again
    # would lose what c4studio does not model.
    exports_own_source_unchanged = True

    def recognises(self, data: Any) -> bool:
        """A ``nodes`` or ``relationships`` array.

        ``$schema`` is never trusted on its own: a CALM *pattern* names the
        CALM meta-schema too, and an architecture generated from a pattern
        often names the pattern. A theme file has ``relationships`` too, and
        is told apart by its rules' tags.
        """
        return (
            isinstance(data, dict)
            and not is_theme(data)
            and (
                isinstance(data.get("nodes"), list)
                or isinstance(data.get("relationships"), list)
            )
        )

    def describe(self, data: dict[str, Any]) -> str | None:
        if "calm.finos.org" not in str(data.get("$schema", "")):
            return None
        if is_timeline(data):
            return (
                "it is a CALM timeline, which `c4 render` and `c4 publish` "
                "draw, one panel a moment"
            )
        if "transitions" in data:
            return "it is a CALM flow document, which belongs to an architecture"
        if any(key in data for key in ("properties", "prefixItems", "allOf")):
            return (
                "it is a CALM pattern, a schema for architectures, not an "
                "architecture itself"
            )
        if "node-types" in data:
            return "it is a CALM C4 mapping"
        return "it names a CALM schema, but has no nodes or relationships"

    def timeline(self, data: Any, path: Path) -> Timeline | None:
        return read_timeline(data, path) if is_timeline(data) else None

    def load(self, path: Path) -> Workspace:
        return load_calm(path)

    def check(
        self,
        text: str,
        path: Path | None,
        overlay: Mapping[Path, str] | None = None,
    ) -> Checked:
        """The reader's structural checks, which build no model."""
        return Checked(read_calm(text, path=path).diagnostics)

    def check_fully(self, text: str | None, path: Path | None) -> list[Diagnostic]:
        """The whole projection, not only the reader: a C4 mapping that
        cannot be used, or what the projection leaves out, is a finding."""
        if text is None:
            assert path is not None
            text = path.read_text(encoding="utf-8")
        read = read_calm(text, path=path)
        if not read.ok:
            return read.diagnostics
        try:
            return project_calm(text, path=path).workspace.diagnostics
        except CalmLoadError as exc:
            return exc.diagnostics

    def check_proposal(self, text: str) -> list[Diagnostic]:
        return read_calm(text).diagnostics

    def watched_files(self, path: Path) -> list[Path]:
        """The file, its C4 mapping chain, its themes and the Markdown it
        names (PP-292)."""
        return calm_watched_files(path)

    def editor_files(
        self, path: Path, watched: Sequence[Path], root: Path
    ) -> list[Path]:
        """Its theme and mapping files too: they are part of what it is
        drawn from, and recolouring edits the theme (PP-324)."""
        return [
            f
            for f in watched
            if f == path or (f.suffix.lower() == ".json" and f.is_relative_to(root))
        ]

    def element_locations(self, path: Path) -> dict[str, tuple[Path, int]]:
        """Each node's line, which its instances and deployment node share
        (PP-288)."""
        return calm_locations(path)

    def style_locations(self, path: Path, root: Path) -> list[StyleLocation]:
        """The theme files' rules, in the order they are named (PP-324)."""
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return []
        found: list[StyleLocation] = []
        for reference in theme_references(text):
            theme = (path.parent / reference).resolve()
            if not theme.is_relative_to(root) or not theme.is_file():
                continue
            try:
                theme_text = theme.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            found.extend(
                (kind, tag, theme, line)
                for kind, tag, line in theme_edit.rule_locations(theme_text)
            )
        return found

    def lock_reason(self, text: str) -> str | None:
        return LOCKED_REASON if calm_locked(text) else None

    def plan_style(self, request: StyleRequest) -> StylePlan:
        return plan_style(request)

    def export(self, workspace: Workspace, environment: str | None = None) -> Exported:
        try:
            result = export_calm(workspace, environment=environment)
        except CalmExportError as exc:
            raise ExportError(str(exc)) from exc
        return Exported(
            result.to_json(),
            [f"{found.message} [{found.code}]" for found in result.diagnostics],
        )


CALM = Calm()
