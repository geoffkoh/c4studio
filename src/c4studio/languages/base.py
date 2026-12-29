"""What every input language answers (PP-359).

The CLI and the Studio never ask which language a file is in. They ask
:mod:`c4studio.sources` for its :class:`Language` and put their question to
that, so adding a language is a package beside the others and one line in
:mod:`c4studio.languages.registry`.

Only four things have to be written: ``name``, ``title``,
:meth:`Language.load` and :meth:`Language.check`, with a way to be
recognised (``suffixes`` or :meth:`Language.recognises`). Everything else
has an answer that means "this language does not do that".
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Callable, Collection, Mapping, Sequence
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

from c4studio.diagnostics import Diagnostic
from c4studio.models import Workspace


class SourceError(Exception):
    """A source that cannot be read as its language."""


class ExportError(Exception):
    """An export was asked for something the workspace does not have."""


@dataclass(frozen=True)
class Checked:
    """What checking some text found.

    Attributes:
        diagnostics: The problems, errors and warnings.
        workspace: The model, when checking built one.
    """

    diagnostics: list[Diagnostic]
    workspace: Workspace | None = None


@dataclass(frozen=True)
class Exported:
    """A workspace written in a language.

    Attributes:
        text: The document.
        warnings: What the language could not hold, one line each.
    """

    text: str
    warnings: list[str] = field(default_factory=list)


class Refusal(Enum):
    """Why a restyling was refused."""

    INVALID = "invalid"
    """The request asks for something that is never possible."""
    UNAVAILABLE = "unavailable"
    """This source, as it stands, cannot be restyled that way."""
    LOCKED = "locked"
    """The source says it is not to be written."""
    MISSING = "missing"
    """The element is not in the model."""


class StyleRefusedError(Exception):
    """A restyling that cannot be done, and why."""

    def __init__(self, refusal: Refusal, message: str) -> None:
        super().__init__(message)
        self.refusal = refusal


@dataclass(frozen=True)
class StyleRequest:
    """One recolouring from the Studio's details card.

    Paths given to and taken from the callables are relative to ``root``,
    written with ``/``.

    Attributes:
        path: The workspace's source.
        root: The folder the Studio serves; nothing outside it is edited.
        workspace: The loaded model.
        kind: ``element`` or ``relationship``.
        property: The style property to set.
        value: Its value, or ``None`` to remove it.
        tag: Restyle everything with this tag, or
        element: this element alone.
        text_of: A file's text, unsaved edits included; ``None`` when there
            is no such file.
        unsaved: The files with unsaved edits.
        icon_for: An icon's value as the named file must spell it.
    """

    path: Path
    root: Path
    workspace: Workspace
    kind: str
    property: str
    value: str | None
    tag: str | None
    element: str | None
    text_of: Callable[[str], str | None]
    unsaved: Collection[str]
    icon_for: Callable[[str, str], str]


@dataclass(frozen=True)
class StylePlan:
    """The text edits that make a restyling. Nothing has been written.

    Attributes:
        files: Each changed file and its new text, in the order to save.
        tag: The tag whose rule was changed.
        new_tag: Whether the tag was made for this edit.
        theme: The theme file the rule is in, for a language that keeps
            its styles in one.
    """

    files: list[tuple[str, str]]
    tag: str
    new_tag: bool = False
    theme: str | None = None


#: A style rule: its kind, its tag, and the file and line it is written on.
StyleLocation = tuple[str, str, Path, int]


def is_theme(data: Any) -> bool:
    """Whether parsed JSON is a Structurizr theme, which any language may
    name: rules for ``elements`` or ``relationships``, each with a ``tag``."""
    if not isinstance(data, dict):
        return False
    rules = [
        rule
        for key in ("elements", "relationships")
        if isinstance(data.get(key), list)
        for rule in data[key]
    ]
    return bool(rules) and all(isinstance(r, dict) and "tag" in r for r in rules)


@dataclass(frozen=True)
class Moment:
    """One architecture in a :class:`Timeline`.

    Attributes:
        key: Its id in the timeline.
        name: What it is called.
        path: The architecture's file.
        since: When it became, or becomes, true, as written; or empty.
    """

    key: str
    name: str
    path: Path
    since: str = ""


@dataclass(frozen=True)
class Timeline:
    """Architectures of one thing at different moments, each its own file.

    Attributes:
        title: What the timeline is called.
        moments: In the order the file lists them.
        current: The key of the moment that is true now; else the last.
        view: The key of the view it asks to show each moment in, or empty.
    """

    title: str
    moments: tuple[Moment, ...]
    current: str
    view: str = ""


class Language(ABC):
    """One language an architecture can be written in."""

    #: What the API and the file list call it.
    name: str
    #: What a person calls it.
    title: str
    #: Suffixes that are always this language, whatever is in the file. A
    #: JSON language has none and is recognised by its contents.
    suffixes: tuple[str, ...] = ()
    #: Whether the Studio can recolour it, and one element of it alone.
    styles_editable: bool = False
    element_styles_editable: bool = False
    #: Whether a source can say it is not to be written (``lock_reason``).
    can_lock: bool = False
    #: Its name for ``c4 export --format``, or ``None`` with no writer.
    export_format: str | None = None
    #: Whether an export holds one deployment environment, to be chosen.
    exports_one_environment: bool = False
    #: Whether a source already in the language is exported as it is,
    #: rather than read and written again.
    exports_own_source_unchanged: bool = False

    # -- recognising -------------------------------------------------------

    def recognises(self, data: Any) -> bool:
        """Whether parsed JSON is a workspace in this language."""
        return False

    #: What :meth:`recognises` looks for, to say when nothing matched.
    json_sign: str | None = None

    def describe(self, data: dict[str, Any]) -> str | None:
        """Say what a JSON document of this language that is not a
        workspace is, such as a schema; ``None`` when it is not one."""
        return None

    def timeline(self, data: Any, path: Path) -> Timeline | None:
        """The timeline parsed JSON describes, or ``None`` when it is none.

        Raises:
            SourceError: It is one, and cannot be used.
        """
        return None

    def is_fragment(self, head: str) -> bool:
        """Whether a file starting with ``head`` is only part of a workspace.

        Asked of files with one of ``suffixes``.
        """
        return False

    # -- reading -----------------------------------------------------------

    @abstractmethod
    def load(self, path: Path) -> Workspace:
        """The workspace in ``path``.

        Raises:
            SourceError: It is not valid; ``ValueError`` means the same.
            OSError: It cannot be read.
        """

    @abstractmethod
    def check(
        self,
        text: str,
        path: Path | None,
        overlay: Mapping[Path, str] | None = None,
    ) -> Checked:
        """Find the problems in some text, as it is typed.

        Args:
            text: The text, saved or not.
            path: The file it belongs to, which relative names resolve
                against and diagnostics name.
            overlay: Unsaved text of other files, by path.
        """

    def check_fully(self, text: str | None, path: Path | None) -> list[Diagnostic]:
        """Every problem ``c4 check`` reports. ``text`` is ``None`` to read
        ``path``."""
        if text is None:
            assert path is not None
            text = path.read_text(encoding="utf-8")
        return self.check(text, path).diagnostics

    def check_proposal(self, text: str) -> list[Diagnostic]:
        """Problems to tell the assistant about in a file it proposes.

        None by default: the file is checked when it is saved.
        """
        return []

    def watched_files(self, path: Path) -> list[Path]:
        """The files the workspace in ``path`` is read from, itself first."""
        return [path]

    # -- the source beside the diagram -------------------------------------

    def editor_files(
        self, path: Path, watched: Sequence[Path], root: Path
    ) -> list[Path]:
        """Which of the ``watched`` files the Studio's editor offers."""
        return [file for file in watched if file == path]

    def element_locations(self, path: Path) -> dict[str, tuple[Path, int]]:
        """Where each element is defined: ``{element_id: (file, line)}``."""
        return {}

    def style_locations(self, path: Path, root: Path) -> list[StyleLocation]:
        """Every style rule in files under ``root``, in the order they apply."""
        return []

    # -- editing -----------------------------------------------------------

    def lock_reason(self, text: str) -> str | None:
        """Why a source must not be written by the Studio, or ``None``.

        Asked only with ``can_lock``, since asking means reading the file.
        """
        return None

    def plan_style(self, request: StyleRequest) -> StylePlan:
        """Work out the text edits that recolour an element or a line.

        Raises:
            StyleRefusedError: It cannot be done.
        """
        raise StyleRefusedError(Refusal.UNAVAILABLE, RESTYLE_UNSUPPORTED)

    # -- writing -----------------------------------------------------------

    def export(self, workspace: Workspace, environment: str | None = None) -> Exported:
        """Write a workspace in this language. Only with ``export_format``.

        Raises:
            ExportError: ``environment`` is not in the workspace.
        """
        raise NotImplementedError(f"{self.title} has no writer")


#: What the Studio says of a source whose colours it cannot change.
RESTYLE_UNSUPPORTED = "Only a DSL workspace can be restyled"
