"""What happens to the text before it is tokenised.

``workspace extends`` and ``!include`` are spliced in, ``!script`` bodies
are dropped and constants are substituted, with a source map kept so a
problem is still reported in the file the user has to edit.
"""

from __future__ import annotations

import bisect
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from c4studio.languages.shared.docs import (
    markdown_files,
)
from c4studio.languages.structurizr.dsl.errors import ParseError
from c4studio.languages.structurizr.dsl.sourcemap import SourceMap
from c4studio.languages.structurizr.dsl.tokens import text_block

SourceOverlay = Mapping[Path, str]
"""Resolved absolute paths mapped to text standing in for the file on disk.

The seam an editor needs: a fragment is not a valid workspace on its own,
so checking an unsaved buffer means parsing its *root* with the buffer
substituted for one of the files the root includes. Diagnostics still come
back attributed to the fragment, because ``SourceMap`` already maps
flattened lines to their origin file.

A first, narrow increment of the ``SourceResolver`` idea in
``docs/roadmap.md``: enough to type-check a buffer, without committing to
a full read-through-a-protocol rewrite of include handling.
"""

_INCLUDE_RE = re.compile(
    r'^[ \t]*!include[ \t]+(?P<target>"[^"]+"|\S+)[ \t]*$', re.MULTILINE
)

#: `!docs <path> [importer]`, `!adrs` and `!decisions` likewise, with an
#: optional `{` opening an `exclude` block (PP-330).
DOCS_RE = re.compile(
    r'^[ \t]*!(?P<kind>docs|adrs|decisions)[ \t]+(?P<target>"[^"]+"|[^\s{]+)'
    r"(?:[ \t]+(?P<importer>[^\s{]+))?[ \t]*(?P<brace>\{)?[ \t]*$",
    re.MULTILINE | re.IGNORECASE,
)

#: `workspace extends <file|url> {` — the brace on the same line, as every
#: example upstream writes it.
_EXTENDS_RE = re.compile(
    r'^[ \t]*workspace[ \t]+extends[ \t]+(?P<target>"[^"]+"|[^\s{]+)[ \t]*\{[ \t]*$',
    re.IGNORECASE | re.MULTILINE,
)

#: The first `workspace` statement, extending or not.
_WORKSPACE_RE = re.compile(r"^[ \t]*workspace\b", re.IGNORECASE | re.MULTILINE)


@dataclass(frozen=True)
class Extends:
    """How a ``workspace extends`` source was spliced (PP-210).

    Attributes:
        boundary: First flattened line of the extending file's own body;
            everything before it came from the base workspace (or its own
            base, for a chain).
        parts: ``(first flattened line, workspace file directory)`` per
            spliced workspace, in order, for resolving relative paths.
    """

    boundary: int
    parts: tuple[tuple[int, Path], ...]

    def dir_for(self, line: int) -> Path:
        starts = [start for start, _ in self.parts]
        index = max(bisect.bisect_right(starts, line) - 1, 0)
        return self.parts[index][1]


def splice_extends(
    source: str,
    base_dir: Path | None,
    origin: Path | None,
    source_map: SourceMap,
    warnings_out: list[tuple[int, str, str]],
    overlay: SourceOverlay | None = None,
    stack: tuple[Path, ...] = (),
) -> tuple[str, Extends | None]:
    """Expand includes, splicing in the base of a ``workspace extends``.

    Upstream parses the base workspace and then carries on parsing the
    extending file into it, with the base's identifiers and constants in
    scope. A line-based splice gets the same from one parser: the base's
    flattened text with its closing brace removed, then the extending
    file's with its header blanked, so one workspace block holds both and
    the source map still names the right file for every line.

    Only a local DSL base is spliced. A URL is not fetched — opening a
    model must not make this machine call a host the file names — and a
    JSON base is not read; either is reported, and the extending file is
    parsed on its own.

    Returns:
        The flattened text, and how it was spliced (``None`` when the
        source extends nothing).

    Raises:
        ParseError: If there is no file context, the base does not exist,
            or the bases form a cycle.
    """
    source = _clean(source)
    lines = source.split("\n")
    first = _WORKSPACE_RE.search(source)
    header = _EXTENDS_RE.match(source, first.start()) if first is not None else None
    if header is None:
        flat, _ = _expand_includes(
            source,
            base_dir,
            stack,
            origin=origin,
            source_map=source_map,
            overlay=overlay,
        )
        return flat, None

    index = source.count("\n", 0, header.start())
    target = header.group("target").strip('"')

    def standalone(message: str) -> tuple[str, None]:
        warnings_out.append((index + 1, message, "unsupported-extends"))
        lines[index] = "workspace {"
        flat, _ = _expand_includes(
            "\n".join(lines),
            base_dir,
            stack,
            origin=origin,
            source_map=source_map,
            overlay=overlay,
        )
        return flat, None

    if re.match(r"https?://", target, re.IGNORECASE):
        return standalone(
            f"workspace extends {target}: a base workspace is not fetched from a "
            "URL; parsed without it"
        )
    if target.lower().endswith(".json"):
        return standalone(
            f"workspace extends {target}: extending a JSON workspace is not "
            "supported; parsed without it"
        )
    if base_dir is None:
        raise ParseError(
            f"workspace extends {target!r} requires a file context; "
            "parse from a file instead of a string",
            line=index + 1,
            path=origin,
        )
    base = (base_dir / target).resolve()
    if base in stack or base == origin:
        chain = " -> ".join(str(p) for p in (*stack, origin, base) if p is not None)
        raise ParseError(
            f"Circular workspace extends: {chain}", line=index + 1, path=origin
        )
    text = overlay.get(base) if overlay is not None else None
    if text is None:
        if not base.is_file():
            raise ParseError(
                f"workspace extends target not found: {base}",
                line=index + 1,
                path=origin,
            )
        text = read_source(base)

    ancestry = (*stack, *((origin,) if origin is not None else ()))
    base_flat, inner = splice_extends(
        text, base.parent, base, source_map, warnings_out, overlay, ancestry
    )
    # The base's own closing brace would end the workspace before the
    # extension's body; the extending file's closes it instead.
    close = base_flat.rfind("}")
    if close >= 0:
        base_flat = base_flat[:close] + " " + base_flat[close + 1 :]
    start = base_flat.count("\n") + 2
    lines[index] = ""
    ext_flat, _ = _expand_includes(
        "\n".join(lines),
        base_dir,
        stack,
        origin=origin,
        source_map=source_map,
        flat_line=start,
        overlay=overlay,
    )
    parts = (inner.parts if inner is not None else ((1, base.parent),)) + (
        (start, base_dir),
    )
    boundary = inner.boundary if inner is not None else start
    return base_flat + "\n" + ext_flat, Extends(boundary, parts)


def _expand_includes(
    source: str,
    base_dir: Path | None,
    stack: tuple[Path, ...],
    origin: Path | None = None,
    source_map: SourceMap | None = None,
    flat_line: int = 1,
    overlay: SourceOverlay | None = None,
) -> tuple[str, int]:
    """Replace ``!include <path>`` lines with the referenced file contents.

    Paths are resolved relative to the including file's directory and may
    themselves contain further includes. Used before tokenising so the
    parser only ever sees a single flattened source.

    Expansion is line-based so ``source_map`` can record which file each
    flattened line came from: without that, a problem inside an included
    fragment is reported against a line of the including file.

    Args:
        source: DSL text possibly containing ``!include`` lines.
        base_dir: Directory relative paths resolve against; ``None`` when
            parsing a bare string, in which case any ``!include`` is an
            error.
        stack: Chain of files already being expanded, for cycle detection.
        origin: File ``source`` was read from, recorded in the map.
        source_map: Collects the flattened-line to origin-line runs.
        flat_line: 1-based line the expanded output starts at.
        overlay: Text to use in place of what is on disk, by resolved
            path. Consulted before the filesystem, so an editor can check
            an unsaved buffer — including one for a file that does not
            exist yet.

    Returns:
        The flattened text and the next free flattened line number.

    Raises:
        ParseError: If there is no file context, the target does not exist,
            or the includes form a cycle.
    """
    out: list[str] = []
    lines = _clean(source).split("\n")
    run_open = False

    for index, line in enumerate(lines):
        match = _INCLUDE_RE.match(line)
        if match is None:
            if source_map is not None and not run_open:
                source_map.add(flat_line + len(out), origin, index + 1)
                run_open = True
            out.append(line)
            continue

        # An include splices another file in place of this line, so the
        # current run ends here and a fresh one starts after the splice.
        run_open = False
        target = match.group("target").strip('"')
        if base_dir is None:
            raise ParseError(
                f"!include {target!r} requires a file context; "
                "parse from a file instead of a string",
                line=index + 1,
                path=origin,
            )
        included = (base_dir / target).resolve()
        if included in stack:
            chain = " -> ".join(str(p) for p in (*stack, included))
            raise ParseError(f"Circular !include: {chain}", line=index + 1, path=origin)
        # The overlay wins over the filesystem, and is checked before
        # existence: a fragment the user has typed but not yet saved has
        # no file to find.
        text = overlay.get(included) if overlay is not None else None
        if text is None:
            if not included.is_file():
                raise ParseError(
                    f"!include target not found: {included}",
                    line=index + 1,
                    path=origin,
                )
            text = read_source(included)
        expanded, _ = _expand_includes(
            text,
            included.parent,
            (*stack, included),
            origin=included,
            source_map=source_map,
            flat_line=flat_line + len(out),
            overlay=overlay,
        )
        out.extend(expanded.split("\n"))

    return "\n".join(out), flat_line + len(out)


_SCRIPT_RE = re.compile(r"^[ \t]*!script\b[^\n{]*\{", re.MULTILINE)

_CONST_RE = re.compile(
    r"^[ \t]*!(?P<kind>const|constant|var)[ \t]+"
    r'(?P<name>"[^"]+"|\S+)[ \t]+'
    r'(?P<value>"""[ \t]*\n(?:[^\n]*\n)*?[^\n]*"""|"(?:[^"\\]|\\.)*"|\S+)[ \t]*$',
    re.MULTILINE,
)

_PLACEHOLDER_RE = re.compile(r"\$\{([A-Za-z0-9_.\-]+)\}")

#: What may hide a brace in a script: a string on one line, a triple-quoted
#: one, or a comment. An apostrophe in a comment opens nothing.
_SCRIPT_PART_RE = re.compile(
    r"//[^\n]*|/\*.*?\*/|"
    r'"""(?:[^\\]|\\.)*?"""|\'\'\'(?:[^\\]|\\.)*?\'\'\'|'
    r'"(?:[^"\\\n]|\\.)*"|'
    r"'(?:[^'\\\n]|\\.)*'|"
    r"(?P<open>\{)|(?P<close>\})",
    re.DOTALL,
)

#: Upstream ends an inline script at a line holding nothing but a brace.
_SCRIPT_END_RE = re.compile(r"^[ \t]*\}[ \t]*$", re.MULTILINE)


def _script_end(source: str, start: int) -> int:
    """Where the script whose body begins at ``start`` ends, brace included."""
    depth = 1
    for part in _SCRIPT_PART_RE.finditer(source, start):
        if part.lastgroup == "open":
            depth += 1
        elif part.lastgroup == "close":
            depth -= 1
            if depth == 0:
                return part.end()
    # The braces do not balance, so read it as upstream would.
    end = _SCRIPT_END_RE.search(source, start)
    return end.end() if end is not None else len(source)


def strip_scripts(source: str, warnings_out: list[tuple[int, str, str]]) -> str:
    """Remove ``!script <lang> { ... }`` blocks, recording a warning each.

    Script bodies are foreign syntax (Groovy/Kotlin/JS) whose strings may
    contain unbalanced braces, so they are removed textually, before
    tokenising, by a brace counter that knows strings and comments.
    """
    result = source
    while True:
        match = _SCRIPT_RE.search(result)
        if match is None:
            return result
        pos = _script_end(result, match.end())
        line = result.count("\n", 0, match.start()) + 1
        warnings_out.append(
            (
                line,
                "unsupported directive '!script' ignored (body skipped)",
                "unsupported-directive",
            )
        )
        # Replace the block with as many blank lines as it occupied: every
        # later line number (and the include source map) depends on the
        # preprocessing passes not shifting anything.
        removed = result[match.start() : pos]
        result = result[: match.start()] + "\n" * removed.count("\n") + result[pos:]


def apply_constants(source: str) -> str:
    """Collect ``!const``/``!var`` definitions and substitute ``${NAME}``.

    In the order written, as structurizr-java does: a definition may use
    the names before it, and a variable given a second value has the first
    one up to that line. A constant cannot be redefined, nor share a name
    with a variable. An unknown ``${...}`` is left as it is, except that a
    name only defined further down is accepted, which upstream does not do.

    Raises:
        ParseError: If a constant is redefined; it carries the line.
    """
    values: dict[str, str] = {}
    constants: set[str] = set()

    def substitute(text: str) -> str:
        return _PLACEHOLDER_RE.sub(lambda m: values.get(m.group(1), m.group(0)), text)

    out: list[str] = []
    done = 0
    for match in _CONST_RE.finditer(source):
        out.append(substitute(source[done : match.start()]))
        done = match.end()
        kind = match.group("kind")
        name = match.group("name").strip('"')
        raw = match.group("value")
        if raw.startswith('"""'):
            value = text_block(raw)
        elif raw.startswith('"') and len(raw) > 1:
            # Escapes stay: the value goes back between quotes.
            value = raw[1:-1]
        else:
            value = raw
        line = source.count("\n", 0, match.start("kind")) + 1
        is_const = kind in ("const", "constant")
        if name in constants:
            raise ParseError(f"Cannot redefine constant {name!r} (!{kind})", line=line)
        if is_const and name in values:
            raise ParseError(
                f"Cannot define constant {name!r}: a variable with that name exists",
                line=line,
            )
        values[name] = substitute(value)
        if is_const:
            constants.add(name)
        # A text block spans lines; keep them, or every diagnostic below
        # the definition would point a few lines too high.
        out.append("\n" * raw.count("\n"))
    if not values:
        return source
    out.append(substitute(source[done:]))
    return substitute("".join(out))


def _clean(text: str) -> str:
    """Text as the parser reads it: no byte order mark, and ``\\n`` line ends."""
    return text.removeprefix("\ufeff").replace("\r\n", "\n")


def read_source(path: Path) -> str:
    """Read a DSL file.

    Raises:
        ParseError: If it is not UTF-8 text.
    """
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise ParseError(f"not a utf-8 text file: {error}", path=path) from error


def collect_source_files(path: str | Path) -> list[Path]:
    """Return ``path`` plus every file it (transitively) ``!include``s.

    Best-effort: unreadable targets are skipped, a file that is not UTF-8
    is read as far as it can be, and cycles are ignored, so
    this is safe to call on sources that would fail to parse. Used by the
    web app to know which files to watch for live-reload.

    A target that is *declared but does not exist yet* is returned too,
    even though there is nothing to recurse into. Creating it is precisely
    what fixes the parse, and a caller watching mtimes cannot notice a file
    it was never told about — so omitting it makes "add the include, then
    create the fragment" a dead end.
    """
    root = Path(path).resolve()
    seen: set[Path] = set()
    ordered: list[Path] = []

    def visit(current: Path, workspace_dir: Path) -> None:
        if current in seen:
            return
        seen.add(current)
        ordered.append(current)
        try:
            text = current.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return
        # A base workspace is a file the model is built from, so editing it
        # must reload too; its own paths resolve from where it lives.
        extends = _EXTENDS_RE.search(text)
        if extends is not None:
            target = extends.group("target").strip('"')
            if not re.match(r"https?://", target, re.IGNORECASE):
                base = (current.parent / target).resolve()
                visit(base, base.parent)
        for match in _INCLUDE_RE.finditer(text):
            target = match.group("target").strip('"')
            included = (current.parent / target).resolve()
            if included.is_file():
                visit(included, workspace_dir)
            elif not included.exists() and included not in seen:
                seen.add(included)
                ordered.append(included)
        for match in DOCS_RE.finditer(text):
            target = match.group("target").strip('"')
            directory = (workspace_dir / target).resolve()
            for doc in markdown_files(directory):
                if doc not in seen:
                    seen.add(doc)
                    ordered.append(doc)

    visit(root, root.parent)
    return ordered
