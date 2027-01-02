"""Structurizr's two languages, as the rest of c4studio asks about them."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from c4studio.diagnostics import Diagnostic
from c4studio.languages.base import (
    RESTYLE_UNSUPPORTED,
    Checked,
    Exported,
    Language,
    Refusal,
    StyleLocation,
    StylePlan,
    StyleRefusedError,
    StyleRequest,
    is_theme,
)
from c4studio.languages.structurizr import locations
from c4studio.languages.structurizr.dsl import (
    ParseError,
    collect_source_files,
    parse_dsl,
    parse_dsl_file,
)
from c4studio.languages.structurizr.json_reader import parse_json
from c4studio.languages.structurizr.json_writer import (
    export_json,
    unsupported_relationships,
)
from c4studio.languages.structurizr.style_plan import plan_style
from c4studio.models import Workspace

_WORKSPACE_RE = re.compile(r"^\s*workspace\b", re.MULTILINE)


class StructurizrDsl(Language):
    """The Structurizr DSL: a root file and the fragments it includes."""

    name = "dsl"
    title = "Structurizr DSL"
    # A file without a suffix is DSL too.
    suffixes = (".dsl", ".structurizr", "")
    styles_editable = True
    element_styles_editable = True

    def is_fragment(self, head: str) -> bool:
        return _WORKSPACE_RE.search(head) is None

    def load(self, path: Path) -> Workspace:
        return parse_dsl_file(path)

    def check(
        self,
        text: str,
        path: Path | None,
        overlay: Mapping[Path, str] | None = None,
    ) -> Checked:
        resolved = path.resolve() if path is not None else None
        try:
            workspace = parse_dsl(
                text,
                base_dir=resolved.parent if resolved is not None else None,
                path=resolved,
                overlay=dict(overlay) if overlay is not None else None,
            )
        except ParseError as error:
            # Every problem found, not just the one that stopped parsing.
            return Checked(list(error.diagnostics))
        return Checked(list(workspace.diagnostics), workspace)

    def check_fully(self, text: str | None, path: Path | None) -> list[Diagnostic]:
        if text is not None:
            return self.check(text, path).diagnostics
        assert path is not None
        try:
            return list(parse_dsl_file(path).diagnostics)
        except ParseError as error:
            return list(error.diagnostics)

    def watched_files(self, path: Path) -> list[Path]:
        """The file and every transitive ``!include``."""
        return collect_source_files(path)

    def editor_files(
        self, path: Path, watched: Sequence[Path], root: Path
    ) -> list[Path]:
        """The fragments too, wherever they are."""
        return [f for f in watched if f == path or _is_dsl(f)]

    def element_locations(self, path: Path) -> dict[str, tuple[Path, int]]:
        return locations.element_locations(path)

    def style_locations(self, path: Path, root: Path) -> list[StyleLocation]:
        return locations.style_locations(path)

    def plan_style(self, request: StyleRequest) -> StylePlan:
        if not _is_dsl(request.path):
            raise StyleRefusedError(Refusal.UNAVAILABLE, RESTYLE_UNSUPPORTED)
        return plan_style(request)


def _is_dsl(path: Path) -> bool:
    """Whether a file's suffix says DSL, which having none does not."""
    return path.suffix.lower() in {".dsl", ".structurizr"}


class StructurizrJson(Language):
    """Structurizr workspace JSON, as Structurizr exports it."""

    name = "structurizr-json"
    title = "Structurizr JSON"
    json_sign = "a Structurizr `model`"
    export_format = "structurizr"

    def recognises(self, data: Any) -> bool:
        """``model`` or ``views``, bare or inside a ``workspace`` object."""
        if not isinstance(data, dict):
            return False
        inner = data.get("workspace")
        return any(
            isinstance(candidate.get("model"), dict)
            or isinstance(candidate.get("views"), dict)
            for candidate in (data, inner if isinstance(inner, dict) else {})
        )

    def describe(self, data: dict[str, Any]) -> str | None:
        if is_theme(data):
            return "it is a theme, a set of styles for a workspace to name"
        return None

    def load(self, path: Path) -> Workspace:
        return parse_json(path.read_text(encoding="utf-8"))

    def check(
        self,
        text: str,
        path: Path | None,
        overlay: Mapping[Path, str] | None = None,
    ) -> Checked:
        try:
            workspace = parse_json(text)
        except (ValueError, KeyError, TypeError) as exc:
            return Checked(
                [Diagnostic(message=str(exc), path=path, code="invalid-workspace")]
            )
        found = [replace(item, path=path) for item in workspace.diagnostics]
        return Checked(found, workspace)

    def export(self, workspace: Workspace, environment: str | None = None) -> Exported:
        warnings = [
            f"relationship {relationship.id or '(unnamed)'} "
            f"({relationship.source_id} -> {relationship.destination_id}) ends at "
            "a group, which Structurizr JSON cannot hold; left out"
            for relationship in unsupported_relationships(workspace)
        ]
        return Exported(export_json(workspace), warnings)


DSL = StructurizrDsl()
STRUCTURIZR_JSON = StructurizrJson()
