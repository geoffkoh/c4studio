"""The JSON bodies the API takes."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel


class LoadRequest(BaseModel):
    """Body for ``POST /api/load``."""

    path: str


class LayoutRequest(BaseModel):
    """Body for ``POST /api/views/{key}/layout``."""

    positions: dict[str, tuple[int, int]]
    # Boundary and resized element dimensions, persisted alongside positions.
    sizes: dict[str, tuple[int, int]] = {}
    # Relationship bend points, keyed by edge id. An edge present with an
    # empty list has had its waypoints cleared.
    waypoints: dict[str, list[tuple[int, int]]] = {}
    # Dragged label offsets, keyed by edge id. An edge present with a zero
    # offset has been dragged back to its default place.
    labels: dict[str, tuple[int, int]] = {}
    # Edges re-routed orthogonally (PP-196) or keeping ELK's route (PP-278),
    # keyed by edge id. The whole view's map is sent on every save, so an
    # edge absent here is not re-routed (any other mode string is ignored).
    routing: dict[str, str] = {}
    # Sides a re-routed edge's ends are pinned to (PP-201), keyed by edge
    # id: ``{"source": "top", "target": "left"}``, either end optional.
    # Sent whole, like routing; only re-routed edges keep their pins.
    sides: dict[str, dict[str, str]] = {}
    # Dragged diagram-chrome positions ("title", "legend"), absolute flow
    # coordinates. Only chrome the user actually moved is sent; anything
    # absent returns to its computed placement.
    chrome: dict[str, tuple[int, int]] = {}


class CheckRequest(BaseModel):
    """Body for ``POST /api/check``."""

    # Root-relative path the buffer belongs to.
    path: str
    # The buffer's current text, saved or not.
    content: str
    # Which file to parse as the workspace root. Normally inferred: a
    # buffer that is part of the loaded workspace is checked in its
    # context, anything else on its own.
    root: str | None = None


class StyleEditRequest(BaseModel):
    """Body for ``POST /api/style`` (PP-231).

    Exactly one of ``tag`` (every element or line carrying it) and
    ``element`` (that element alone) names what to recolour.
    """

    kind: str
    property: str
    # ``None`` removes the property from the rule, back to what it inherits.
    value: str | None = None
    tag: str | None = None
    element: str | None = None
    # The editor's unsaved text by path: the edit is made to what the user
    # is looking at, not to the file underneath their changes.
    buffers: dict[str, str] = {}


class LogoCopyRequest(BaseModel):
    """Body for ``POST /api/logos/copy`` (PP-238): a file picked from the machine."""

    # The picked file's name; only its last part is used.
    name: str
    # Its bytes, base64: a logo is at most 256 KB, so JSON is no burden and
    # no multipart parser is needed.
    content: str
    # Say where it would go without writing it, for the confirmation.
    dry_run: bool = False


class BundledIconCopyRequest(BaseModel):
    """Body for ``POST /api/icons/bundled/copy`` (PP-239)."""

    pack: str
    name: str


class SaveSourceRequest(BaseModel):
    """Body for ``PUT /api/source``."""

    path: str
    content: str
    # The file as the client last saw it. ``None`` asserts the file does
    # not exist yet, which is how a new fragment is created — and what
    # makes an accidental create-over-existing a 409 rather than a clobber.
    fingerprint: str | None = None
    # Save anyway, discarding what is on disk. Set by the client only after
    # a person has seen the conflict and chosen.
    force: bool = False


class FolderRequest(BaseModel):
    """Body for ``POST /api/folder``."""

    path: str


class RenameRequest(BaseModel):
    """Body for ``POST /api/rename``."""

    # Both root-relative. `to` must not exist: rename never clobbers.
    path: str
    to: str


class ChatBuffer(BaseModel):
    """An unsaved editor buffer, sent in place of the file on disk."""

    path: str
    content: str


class ChatRequest(BaseModel):
    """Body for ``POST /api/assistant/chat``."""

    # Absent for the first message; the reply names the conversation.
    conversation_id: str | None = None
    # What the person said, in their words.
    message: str
    # Unsaved buffers, so the assistant sees what the person sees.
    buffers: list[ChatBuffer] = []
    # Where they are: the view on screen and the file in the editor.
    view: str | None = None
    editor_path: str | None = None


class ProposalDecision(BaseModel):
    """Body for ``POST /api/assistant/chat/{id}/proposals/{proposal_id}``."""

    decision: Literal["applied", "rejected"]


class SnapshotRequest(BaseModel):
    """Body for ``POST /api/views/{key}/layouts``."""

    # What the person called it. Leading/trailing space is not part of a
    # name, so "Review " and "Review" are the same layout.
    name: str
    # Replace a layout of the same name. Without it that is a 409, so a
    # typo cannot silently overwrite an arrangement someone kept.
    overwrite: bool = False


class SnapshotNameRequest(BaseModel):
    """Body naming one saved layout of a view.

    The name travels in the body rather than the path: a person may call a
    layout "Ops / on-call", and an encoded slash does not survive routing.
    """

    name: str


class LineStyleRequest(BaseModel):
    """Body for ``PUT /api/views/{key}/line-style``."""

    # "bezier", "straight", "step" or "smoothstep"; null forgets the view's
    # choice, so it is drawn in the viewer's own default again.
    style: str | None = None


class ExpansionRequest(BaseModel):
    """Body for ``POST /api/views/{key}/expansion``."""

    # Element ids expanded in place, and group node ids collapsed. Both are
    # complete lists for the view; empty means none.
    expanded: list[str] = []
    collapsed: list[str] = []
