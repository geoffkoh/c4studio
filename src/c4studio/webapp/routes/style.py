"""Recolouring from the details card, and the icons and logos it picks."""

from __future__ import annotations

import base64
import binascii
import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, Response

from c4studio.graph.view_graph import (
    WORKSPACE_ICON_TAG,
    workspace_icon,
)
from c4studio.icons import bundled as bundled_icons
from c4studio.icons.images import (
    MAX_ICON_BYTES,
    file_data_uri,
    file_paints_in_current_color,
    image_size,
)
from c4studio.icons.library import ICON_FOLDER, IMAGE_SUFFIXES
from c4studio.icons.library import scan as scan_icons
from c4studio.icons.logos import BRAND_FOLDER, LogoCopyError, plan_copy
from c4studio.icons.logos import scan as scan_logos
from c4studio.languages.base import (
    RESTYLE_UNSUPPORTED,
    Refusal,
    StyleRefusedError,
    StyleRequest,
)
from c4studio.models.enums import ColorScheme
from c4studio.sources import detect_language
from c4studio.webapp.bodies import (
    BundledIconCopyRequest,
    LogoCopyRequest,
    StyleEditRequest,
)
from c4studio.webapp.paths import (
    read_source,
    relative_or_name,
    safe_resolve,
)
from c4studio.webapp.state import (
    AppState,
    get_state,
    require_workspace,
    require_writable,
)

router = APIRouter()


#: How each refusal to restyle is answered.
_REFUSED = {
    Refusal.INVALID: 422,
    Refusal.UNAVAILABLE: 409,
    Refusal.LOCKED: 403,
    Refusal.MISSING: 404,
}


def _icon_for_rule(root: Path, value: str, rule_file: str) -> str:
    """An icon the card picked, as the rule's file must spell it (PP-233).

    The picker names files relative to ``root``; the DSL resolves ``icon``
    against the file the rule is written in, which may be a fragment in
    another folder. A URL stands as it is.

    Raises:
        HTTPException: 422 for a path outside ``root``, or one that is not
            an image file.
    """
    if value.startswith(("http://", "https://", "data:")):
        return value
    path = (root / value).resolve()
    if not path.is_relative_to(root):
        raise HTTPException(status_code=422, detail="The icon is outside the workspace")
    if path.suffix.lower() not in IMAGE_SUFFIXES or not path.is_file():
        raise HTTPException(status_code=422, detail=f"No image file {value!r}")
    rule_dir = (root / rule_file).resolve().parent
    return Path(os.path.relpath(path, rule_dir)).as_posix()


@router.post("/api/style")
def plan_style_edit(
    body: StyleEditRequest, state: AppState = Depends(require_writable)
) -> dict[str, Any]:
    """Work out the text edit that recolours an element or a line (PP-231).

    Writes nothing. The response is each changed file's new text, which
    the client saves through ``PUT /api/source`` — conflict detection,
    diagnostics and the live reload included — or, for a file with
    unsaved edits, puts into the editor's buffer instead.

    ``tag`` edits the last rule for that tag, or adds one after every
    other rule. ``element`` uses a tag only that element carries when a
    rule for it exists; otherwise it gives the element a new tag (its
    own name) and adds a rule for it.
    """
    workspace = require_workspace(state)
    path = state.current_path
    language = detect_language(path) if path is not None else None
    if path is None or language is None:
        raise HTTPException(status_code=409, detail=RESTYLE_UNSUPPORTED)

    def text_of(rel: str) -> str | None:
        if rel in body.buffers:
            return body.buffers[rel]
        target = safe_resolve(state.root, rel)
        return read_source(target)[0] if target.is_file() else None

    try:
        plan = language.plan_style(
            StyleRequest(
                path=path,
                root=state.root,
                workspace=workspace,
                kind=body.kind,
                property=body.property,
                value=body.value,
                tag=body.tag,
                element=body.element,
                text_of=text_of,
                unsaved=body.buffers.keys(),
                icon_for=lambda value, file: _icon_for_rule(state.root, value, file),
            )
        )
    except StyleRefusedError as exc:
        raise HTTPException(status_code=_REFUSED[exc.refusal], detail=str(exc)) from exc
    answer: dict[str, Any] = {
        "files": [{"path": rel, "content": text} for rel, text in plan.files],
        "tag": plan.tag,
        "newTag": plan.new_tag,
    }
    if plan.theme is not None:
        answer["theme"] = plan.theme
    return answer


#: An SVG the Studio serves can carry script; the sandbox keeps it
#: inert even when the URL is opened directly, as ``<img>`` already does.
IMAGE_HEADERS = {
    "Content-Security-Policy": "sandbox; default-src 'none'; style-src 'unsafe-inline'",
    "X-Content-Type-Options": "nosniff",
}


@router.get("/api/icons")
def list_icons(state: AppState = Depends(get_state)) -> dict[str, Any]:
    """The icon library beside the loaded workspace, for the picker (PP-233).

    ``icons/`` next to the workspace file, as downloaded packs are laid
    out (see ``icons.library``). Paths are relative to the root, as every
    other path this API takes. ``used`` marks icons a style already
    names, which the picker offers first; ``tint`` that the diagram will
    paint it in the text colour. A read, so Viewer serves it.
    """
    workspace = require_workspace(state)
    if state.current_path is None:
        raise HTTPException(status_code=409, detail="No workspace loaded")
    folder = state.current_path.parent / ICON_FOLDER
    icons, truncated = scan_icons(folder, state.root)
    # A style's path is relative to its own file, so match on what is
    # left once the climb out of that file's folder is dropped.
    used = {
        Path(style.icon_source).as_posix().lstrip("./")
        for style in workspace.views.configuration.styles.element_styles
        if style.icon_source
        and not style.icon_source.startswith(("http://", "https://", "data:"))
    }
    try:
        shown = folder.relative_to(state.root).as_posix()
    except ValueError:
        shown = ICON_FOLDER
    return {
        "folder": shown,
        "exists": folder.is_dir(),
        "truncated": truncated,
        "icons": [
            {
                "path": icon.path,
                "name": icon.name,
                "pack": icon.pack,
                "used": any(icon.path.endswith(u) for u in used),
                # Previewed as the diagram will draw it (PP-246).
                "tint": file_paints_in_current_color(state.root / icon.path),
            }
            for icon in icons
        ],
    }


@router.get("/api/icons/file")
def icon_file(path: str, state: AppState = Depends(get_state)) -> FileResponse:
    """One image under the root, for the picker's thumbnails (PP-233).

    Only image types, served under ``IMAGE_HEADERS``, since an SVG
    from a downloaded pack can carry script.
    """
    candidate = (state.root / path).resolve()
    if not candidate.is_relative_to(state.root):
        raise HTTPException(status_code=400, detail="Path escapes the root directory")
    if candidate.suffix.lower() not in IMAGE_SUFFIXES or not candidate.is_file():
        raise HTTPException(status_code=404, detail="No such image")
    return FileResponse(
        candidate, headers={**IMAGE_HEADERS, "Cache-Control": "no-cache"}
    )


@router.get("/api/icons/bundled")
def list_bundled_icons() -> dict[str, Any]:
    """The icon packs c4studio ships, for the picker (PP-239).

    Needs no workspace: the packs are the package's. A read, so Viewer
    serves it.
    """
    return {"packs": [bundled_icons.summary(name) for name in bundled_icons.PACKS]}


@router.get("/api/icons/bundled/{pack}/{name}.svg")
def bundled_icon_file(pack: str, name: str) -> Response:
    """One bundled icon, for the picker's thumbnails and preview (PP-239)."""
    try:
        content = bundled_icons.svg(pack, name)
    except bundled_icons.BundledIconError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return Response(
        content,
        media_type="image/svg+xml",
        # The pack changes only with c4studio, which restarts the server.
        headers={**IMAGE_HEADERS, "Cache-Control": "max-age=3600"},
    )


@router.post("/api/icons/bundled/copy")
def copy_bundled_icon(
    body: BundledIconCopyRequest, state: AppState = Depends(require_writable)
) -> dict[str, Any]:
    """Copy a bundled icon into the workspace's ``icons/<pack>/`` (PP-239).

    With the pack's licence beside it. The style then names the copy,
    through ``POST /api/style`` as for any other icon, so the DSL never
    points inside the installed package.
    """
    require_workspace(state)
    if state.current_path is None:
        raise HTTPException(status_code=409, detail="No workspace loaded")
    try:
        target, written = bundled_icons.copy_into(
            state.current_path.parent, body.pack, body.name
        )
    except bundled_icons.BundledIconError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {"path": relative_or_name(target, state.root), "written": written}


@router.get("/api/logos")
def list_logos(state: AppState = Depends(get_state)) -> dict[str, Any]:
    """The images the logo picker offers, and the logo now set (PP-238).

    Every image under the workspace file's folder, suggested ones first
    (see ``icons.logos``). ``current`` is the ``Workspace:Icon`` rule's
    icon as a root-relative path when it is a file in the workspace, or
    as written otherwise; ``fromTheme`` says a theme sets the logo and
    no rule here does. ``branding`` is a ``branding { logo }`` that is
    no longer drawn, offered only while nothing else sets a logo.
    A read, so Viewer serves it.
    """
    workspace = require_workspace(state)
    if state.current_path is None:
        raise HTTPException(status_code=409, detail="No workspace loaded")
    folder = state.current_path.parent
    images, truncated = scan_logos(folder, state.root)

    def as_image(source: str, base: Path) -> str:
        if source.startswith(("http://", "https://", "data:")):
            return source
        path = (base / source).resolve()
        if path.is_relative_to(state.root):
            return path.relative_to(state.root).as_posix()
        return source

    current: str | None = None
    rules = [
        style
        for style in workspace.views.configuration.styles.element_styles
        if style.tag == WORKSPACE_ICON_TAG
        and style.icon_source
        and style.color_scheme != ColorScheme.DARK
    ]
    if rules:
        language = detect_language(state.current_path)
        located = (
            language.style_locations(state.current_path, state.root) if language else []
        )
        files = [
            path
            for kind, tag, path, _ in located
            if kind == "element" and tag == WORKSPACE_ICON_TAG
        ]
        base = files[-1].parent if files else folder
        current = as_image(rules[-1].icon_source, base)
    drawn = bool(workspace_icon(workspace))
    branding = workspace.views.configuration.branding
    stale = branding.logo if branding and branding.logo and not drawn else ""
    return {
        "folder": relative_or_name(folder, state.root),
        "brandFolder": BRAND_FOLDER,
        "maxBytes": MAX_ICON_BYTES,
        "truncated": truncated,
        "current": current,
        "fromTheme": drawn and current is None,
        "branding": as_image(stale, folder) if stale else None,
        "images": [
            {"path": image.path, "size": image.size, "suggested": image.suggested}
            for image in images
        ],
    }


@router.get("/api/logos/aspect")
def logo_aspect(path: str, state: AppState = Depends(get_state)) -> dict[str, Any]:
    """Width over height of one image, for the picker's preview (PP-238).

    The title draws a logo at its proportions, which the browser cannot
    read from an SVG with only a ``viewBox``. ``None`` when the image
    cannot be read, and the title falls back to a square, as it does.
    """
    candidate = (state.root / path).resolve()
    if not candidate.is_relative_to(state.root):
        raise HTTPException(status_code=400, detail="Path escapes the root directory")
    if candidate.suffix.lower() not in IMAGE_SUFFIXES or not candidate.is_file():
        raise HTTPException(status_code=404, detail="No such image")
    uri = file_data_uri(candidate)
    size = image_size(uri) if uri else None
    return {"aspect": round(size[0] / size[1], 4) if size else None}


@router.post("/api/logos/copy")
def copy_logo(
    body: LogoCopyRequest, state: AppState = Depends(require_writable)
) -> dict[str, Any]:
    """Copy a picked file into the workspace's ``brand/`` folder (PP-238).

    The browser can hand over a file's bytes but never its path, and a
    logo outside the repository would not travel with it anyway. A file
    the workspace already holds, by content, is used where it is. With
    ``dry_run`` nothing is written: the answer is what the confirmation
    names. The logo itself is set by ``POST /api/style`` afterwards.
    """
    require_workspace(state)
    if state.current_path is None:
        raise HTTPException(status_code=409, detail="No workspace loaded")
    folder = state.current_path.parent
    try:
        content = base64.b64decode(body.content, validate=True)
    except (binascii.Error, ValueError) as exc:
        raise HTTPException(status_code=422, detail="Not base64") from exc
    images, _ = scan_logos(folder, state.root)
    try:
        target, existing = plan_copy(
            folder,
            body.name,
            content,
            [state.root / image.path for image in images],
        )
    except LogoCopyError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if not target.resolve().is_relative_to(state.root):
        raise HTTPException(status_code=400, detail="Path escapes the root directory")
    written = False
    if not existing and not body.dry_run:
        target.parent.mkdir(parents=True, exist_ok=True)
        # "x": never over a file that appeared since it was planned.
        try:
            with target.open("xb") as handle:
                handle.write(content)
        except FileExistsError as exc:
            raise HTTPException(
                status_code=409, detail=f"{target.name} appeared; try again"
            ) from exc
        written = True
    return {
        "path": target.relative_to(state.root).as_posix(),
        "existing": existing,
        "written": written,
    }
