"""c4studio CLI entry point."""

from __future__ import annotations

import re
import sys
import tempfile
import warnings
from collections import Counter
from collections.abc import Iterable
from pathlib import Path

import click

from c4studio import templates
from c4studio.diagnostics import Diagnostic, Severity
from c4studio.generators.flowchart import FlowchartGenerator
from c4studio.generators.mermaid import MermaidGenerator
from c4studio.graph.panels import PanelSet, panel_set, panel_sets
from c4studio.graph.react_flow import is_supported, views_index
from c4studio.graph.view_graph import LAYOUT_ENGINES, perspective_names
from c4studio.languages.base import Timeline
from c4studio.languages.registry import EXPORT_FORMATS
from c4studio.languages.structurizr.dsl import UnsupportedFeatureWarning
from c4studio.models import Workspace
from c4studio.moments import moment_panels
from c4studio.render import Panel, RenderError, render_panels, render_view
from c4studio.sources import (
    WorkspaceLoadError,
    load_timeline,
    load_workspace,
)


def _read_stdin_text() -> str:
    """Read the whole of stdin as UTF-8.

    DSL is read from disk as UTF-8 everywhere else (`parse_dsl_file` and the
    `!include` resolver both pass `encoding="utf-8"`), so a piped buffer has
    to be decoded the same way. `sys.stdin.read()` alone would not: its
    encoding follows the locale, so the same DSL that parses from a file
    would mangle non-ASCII when piped under a non-UTF-8 locale.

    This replaces `click.get_text_stream("stdin")`, which did approximately
    this and is deprecated in Click 8.5 for removal in 9.0.
    """
    buffer = getattr(sys.stdin, "buffer", None)
    if buffer is None:
        # Something has replaced stdin with a text-only object. Nothing to
        # re-decode, so take it as it comes.
        return sys.stdin.read()
    raw: bytes = buffer.read()
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError as error:
        raise click.ClickException(f"stdin is not utf-8 text: {error}") from error


def _load_workspace(path: Path) -> Workspace:
    """Load a workspace, mapping loader errors to a CLI-friendly message."""
    try:
        workspace = load_workspace(path)
    except WorkspaceLoadError as exc:
        raise click.BadParameter(str(exc)) from exc
    for warning in workspace.parse_warnings:
        click.echo(f"warning: {warning}", err=True)
    return workspace


def _file_names(keys: Iterable[str]) -> dict[str, str]:
    """A file name, without its suffix, for each view key.

    The key itself wherever it can be one. A workspace JSON file may hold
    any text as a key, and ``../../notes`` must not write outside the
    output folder.
    """
    names: dict[str, str] = {}
    for key in keys:
        base = re.sub(r'[\x00-\x1f/\\:*?"<>|]+', "-", key).strip(". ") or "view"
        name, n = base, 2
        while name in names.values():
            name, n = f"{base}-{n}", n + 1
        names[key] = name
    return names


@click.group()
@click.version_option()
def cli() -> None:
    """c4studio – parse Structurizr files and generate C4 diagrams."""
    # Each command prints what the parser recorded, with file and line, so
    # Python's own report of the same warning only says it twice.
    warnings.filterwarnings("ignore", category=UnsupportedFeatureWarning)


@cli.command("generate")
@click.argument("input_file", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--output",
    "-o",
    type=click.Path(path_type=Path),
    default=None,
    help="Output directory (default: print to stdout).",
)
@click.option(
    "--view",
    "-v",
    "view_key",
    default=None,
    help="Only generate for this view key.",
)
@click.option(
    "--format",
    "-f",
    "fmt",
    type=click.Choice(["mermaid", "flowchart"], case_sensitive=False),
    default="mermaid",
    show_default=True,
    help=(
        "mermaid: Mermaid C4 syntax (C4Context/C4Container/C4Component). "
        "flowchart: Mermaid flowchart + subgraph — renders more reliably on "
        "GitHub and dense models, and covers dynamic, deployment and "
        "filtered views too."
    ),
)
def generate(
    input_file: Path, output: Path | None, view_key: str | None, fmt: str
) -> None:
    """Generate diagrams from INPUT_FILE (DSL or JSON)."""
    workspace = _load_workspace(input_file)
    if fmt.lower() == "flowchart":
        diagrams = FlowchartGenerator(workspace).generate_all()
    else:
        diagrams = MermaidGenerator(workspace).generate_all()
    if view_key:
        if view_key not in diagrams:
            available = ", ".join(diagrams) or "(none)"
            raise click.ClickException(
                f"View '{view_key}' not found. Available: {available}"
            )
        diagrams = {view_key: diagrams[view_key]}

    if output is None:
        for key, content in diagrams.items():
            if len(diagrams) > 1:
                click.echo(f"--- {key} ---")
            click.echo(content)
            if len(diagrams) > 1:
                click.echo()
    else:
        output.mkdir(parents=True, exist_ok=True)
        ext = ".mmd"
        names = _file_names(diagrams)
        for key, content in diagrams.items():
            out_path = output / f"{names[key]}{ext}"
            out_path.write_text(content, encoding="utf-8")
            click.echo(f"Written: {out_path}")


def _load_timeline(path: Path) -> Timeline | None:
    """The timeline in ``path``, if it is one, with a CLI-friendly error."""
    try:
        return load_timeline(path)
    except WorkspaceLoadError as exc:
        raise click.BadParameter(str(exc)) from exc


def _keys(written: str) -> list[str]:
    """The distinct keys in a comma-separated option."""
    return list(dict.fromkeys(key for key in map(str.strip, written.split(",")) if key))


def _check_perspective(perspective: str | None, *workspaces: Workspace) -> None:
    """Fail on a name nothing carries rather than write a uniformly faded
    diagram: at the command line there is no picker to show what the model
    actually offers."""
    if perspective is None:
        return
    offered = sorted({name for w in workspaces for name in perspective_names(w)})
    if perspective not in offered:
        raise click.ClickException(
            f"No perspective named '{perspective}' in this workspace. "
            f"Available: {', '.join(offered) or '(none)'}"
        )


def _write_drawing(svg: str, name: str, output: Path | None) -> None:
    """Print ``svg``, or write it into the folder ``output`` as ``name``."""
    if output is None:
        click.echo(svg, nl=False)
        return
    output.mkdir(parents=True, exist_ok=True)
    [safe] = _file_names([name]).values()
    path = output / f"{safe}.svg"
    path.write_text(svg, encoding="utf-8")
    click.echo(f"Written: {path}")


def _chosen_panels(workspace: Workspace, written: str) -> PanelSet:
    """The set ``--panels`` asks for: one the workspace names, or keys."""
    named = {found.name: found for found in panel_sets(workspace)}
    chosen = named.get(written.strip())
    if chosen is None:
        chosen = panel_set(workspace, "-".join(_keys(written)), written)
    if chosen.unknown or not chosen.views:
        available = ", ".join(v.key for v in workspace.views if is_supported(v))
        missing = ", ".join(chosen.unknown) or written
        raise click.ClickException(
            f"No view to draw for: {missing}. Available: {available or '(none)'}"
        )
    return chosen


@cli.command("render")
@click.argument("input_file", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--output",
    "-o",
    type=click.Path(path_type=Path),
    default=None,
    help="Output directory (default: print to stdout).",
)
@click.option(
    "--view",
    "-v",
    "view_key",
    default=None,
    help="Only render this view key.",
)
@click.option(
    "--panels",
    default=None,
    help=(
        "Render these views side by side as one SVG, a heading over each: "
        "view keys separated by commas, or the name of a c4studio.panels set. "
        "For a CALM timeline, the moments to draw."
    ),
)
@click.option(
    "--padding",
    type=int,
    default=24,
    show_default=True,
    help="Blank margin around the diagram, in pixels.",
)
@click.option(
    "--no-title",
    is_flag=True,
    default=False,
    help="Omit the heading above the diagram (the SVG <title> stays).",
)
@click.option(
    "--no-legend",
    is_flag=True,
    default=False,
    help="Omit the legend of element styles used by the view.",
)
@click.option(
    "--no-layout",
    is_flag=True,
    default=False,
    help=(
        "Ignore the saved layout file (.layout.json) and lay the diagram out "
        "afresh. The layout file is per-user, so this is what makes the "
        "output the same on any machine."
    ),
)
@click.option(
    "--perspective",
    default=None,
    help=(
        "Show one perspective: fade what does not carry it, badge what "
        "does, and list its values in the legend."
    ),
)
@click.option(
    "--layout-engine",
    type=click.Choice(LAYOUT_ENGINES, case_sensitive=False),
    default=None,
    help=(
        "Auto-layout engine for this render, overriding the views' "
        "c4studio.layout.engine property. Only places what has no saved "
        "position: combine with --no-layout to re-lay out an arranged view."
    ),
)
def render(
    input_file: Path,
    output: Path | None,
    view_key: str | None,
    panels: str | None,
    padding: int,
    no_title: bool,
    no_legend: bool,
    no_layout: bool,
    perspective: str | None,
    layout_engine: str | None,
) -> None:
    """Render diagrams from INPUT_FILE as standalone SVG.

    No browser and no server: the diagrams are laid out and painted by the
    same code the web app runs, bundled for Node. The layout file
    (``.layout.json``) beside INPUT_FILE is honoured when there is one, so a rendered diagram
    matches the arrangement you made in the Studio; ``--no-layout``
    ignores it. This is the only command
    that needs Node.js installed; set C4STUDIO_NODE if it is not on
    PATH. Views the renderer cannot draw (custom, image) are skipped.

    A CALM timeline is drawn as one SVG, a panel for each moment; --view
    says which view of each.
    """
    engine = layout_engine.lower() if layout_engine else None
    timeline = _load_timeline(input_file)
    if timeline is not None:
        try:
            moments = moment_panels(
                timeline,
                view_key=view_key,
                only=_keys(panels) if panels else None,
                use_layouts=not no_layout,
            )
            _check_perspective(perspective, *(panel.workspace for panel in moments))
            svg = render_panels(
                moments,
                padding=padding,
                title=timeline.title,
                show_title=not no_title,
                show_legend=not no_legend,
                perspective=perspective,
                layout_engine=engine,
            )
        except (RenderError, WorkspaceLoadError) as exc:
            raise click.ClickException(str(exc)) from exc
        _write_drawing(svg, input_file.stem, output)
        return
    if panels is not None and view_key is not None:
        raise click.UsageError("--panels and --view cannot be used together")
    workspace = _load_workspace(input_file)
    _check_perspective(perspective, workspace)
    views = [v for v in workspace.views if is_supported(v)]
    if view_key:
        views = [v for v in views if v.key == view_key]
        if not views:
            available = ", ".join(v.key for v in workspace.views if is_supported(v))
            raise click.ClickException(
                f"View '{view_key}' not found or not renderable. "
                f"Available: {available or '(none)'}"
            )
    if not views:
        raise click.ClickException("this workspace has no renderable views")

    if output is not None:
        output.mkdir(parents=True, exist_ok=True)
    names = _file_names(view.key for view in views)
    chosen = _chosen_panels(workspace, panels) if panels is not None else None
    try:
        if chosen is not None:
            source = None if no_layout else input_file
            svg = render_panels(
                [Panel(workspace, view, "", source) for view in chosen.views],
                padding=padding,
                show_title=not no_title,
                show_legend=not no_legend,
                perspective=perspective,
                layout_engine=engine,
            )
            _write_drawing(svg, chosen.name, output)
            return
        for view in views:
            svg = render_view(
                workspace,
                view,
                padding=padding,
                show_title=not no_title,
                show_legend=not no_legend,
                perspective=perspective,
                # The arrangement made in the Studio, unless asked for a
                # fresh one. Sidecars sit beside the root source file.
                layout_source=None if no_layout else input_file,
                layout_engine=engine,
            )
            if output is None:
                click.echo(svg, nl=False)
            else:
                out_path = output / f"{names[view.key]}.svg"
                out_path.write_text(svg, encoding="utf-8")
                click.echo(f"Written: {out_path}")
    except RenderError as exc:
        raise click.ClickException(str(exc)) from exc


@cli.command("export")
@click.argument("input_file", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--output",
    "-o",
    type=click.Path(path_type=Path),
    default=None,
    help="Output file (default: print to stdout).",
)
@click.option(
    "--format",
    "-f",
    "fmt",
    type=click.Choice(list(EXPORT_FORMATS)),
    default="structurizr",
    show_default=True,
    help="Structurizr workspace JSON, or a FINOS CALM architecture.",
)
@click.option(
    "--environment",
    default=None,
    help="With --format calm: the deployment environment to write "
    "(default: the first; CALM holds one).",
)
def export(
    input_file: Path, output: Path | None, fmt: str, environment: str | None
) -> None:
    """Export INPUT_FILE (DSL or JSON) as Structurizr JSON or FINOS CALM.

    Structurizr JSON round-trips with structurizr.com, Structurizr Lite,
    and this package's own JSON parser. A CALM architecture is written
    back as it is; anything else is mapped to CALM, and what CALM cannot
    hold is reported on stderr and left out.
    """
    from c4studio.languages.base import ExportError
    from c4studio.sources import detect_language

    language = EXPORT_FORMATS[fmt]
    if environment is not None and not language.exports_one_environment:
        takes = [
            n for n, lang in EXPORT_FORMATS.items() if lang.exports_one_environment
        ]
        raise click.UsageError(
            f"--environment applies only to --format {' or '.join(takes)}"
        )
    if (
        language.exports_own_source_unchanged
        and detect_language(input_file) is language
    ):
        if environment is not None:
            raise click.UsageError(
                f"--environment does not apply to a {language.title} file, "
                "which is written as it is"
            )
        text = input_file.read_text(encoding="utf-8")
    else:
        workspace = _load_workspace(input_file)
        try:
            exported = language.export(workspace, environment)
        except ExportError as exc:
            raise click.ClickException(str(exc)) from exc
        for warning in exported.warnings:
            click.echo(f"warning: {warning}", err=True)
        text = exported.text
    if output is None:
        click.echo(text, nl=False)
    else:
        if output.parent != Path():
            output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(text, encoding="utf-8")
        click.echo(f"Written: {output}")


@cli.command("check")
@click.argument("input_file", type=click.Path(allow_dash=True, path_type=Path))
@click.option(
    "--path",
    "source_path",
    type=click.Path(path_type=Path),
    help=(
        "File the source on stdin belongs to. Diagnostics are reported "
        "against it, and relative !include/!docs/!adrs targets resolve "
        "next to it."
    ),
)
@click.option(
    "--json",
    "as_json",
    is_flag=True,
    help="Emit diagnostics as JSON, for editors and other tools.",
)
@click.option(
    "--strict",
    is_flag=True,
    help="Exit non-zero on warnings as well as errors.",
)
def check(
    input_file: Path, source_path: Path | None, as_json: bool, strict: bool
) -> None:
    """Report problems in INPUT_FILE without generating anything.

    INPUT_FILE is Structurizr DSL, Structurizr JSON or a FINOS CALM
    architecture; a CALM document is checked for the structure a diagram
    needs (ids, references, flows), with the line of each problem.

    INPUT_FILE may be ``-`` to read from stdin, which is how an editor
    checks a buffer that has not been saved. Pass ``--path`` with it so
    diagnostics name the real file and relative directives resolve; a
    ``--path`` ending in ``.json`` reads stdin as JSON.

    Exits 1 when the file has errors (or, with --strict, warnings), so it
    can gate a CI job. Warnings cover DSL the parser understood but did not
    implement — those constructs are skipped, and this is where that
    becomes visible.
    """
    import json as json_module

    from c4studio.languages.registry import DEFAULT_LANGUAGE, language_of_suffix

    diagnostics: list[Diagnostic] = []
    from_stdin = str(input_file) == "-"
    stdin_text = _read_stdin_text() if from_stdin else None
    named = source_path if from_stdin else input_file
    if named is not None and named.suffix.lower() == ".json":
        diagnostics = _check_json_source(named, stdin_text)
    else:
        language = language_of_suffix(named.suffix.lower()) if named else None
        diagnostics = (language or DEFAULT_LANGUAGE).check_fully(stdin_text, named)

    if as_json:
        click.echo(json_module.dumps([d.to_dict() for d in diagnostics], indent=2))
    else:
        for diagnostic in diagnostics:
            click.echo(f"{diagnostic.severity.value}: {diagnostic}", err=True)
        if not diagnostics:
            label = source_path if from_stdin and source_path else input_file
            click.echo(f"{label}: no problems found")

    errors = [d for d in diagnostics if d.severity is Severity.ERROR]
    if errors or (strict and diagnostics):
        raise SystemExit(1)


def _check_json_source(path: Path, text: str | None) -> list[Diagnostic]:
    """``c4 check`` for a JSON file, or a JSON buffer on stdin."""
    import json as json_module

    from c4studio.languages.registry import describe_json, language_of_json

    if text is None:
        try:
            text = path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as exc:
            raise click.BadParameter(f"Cannot read {path}: {exc}") from exc
    try:
        data = json_module.loads(text)
    except json_module.JSONDecodeError as exc:
        return [
            Diagnostic(
                message=f"not valid JSON: {exc.msg}",
                path=path,
                line=exc.lineno,
                column=exc.colno,
                code="invalid-json",
            )
        ]
    language = language_of_json(data)
    if language is None:
        raise click.BadParameter(f"{path} is not a workspace: {describe_json(data)}")
    return language.check_fully(text, path)


@cli.command("lint")
@click.argument("input_file", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--json",
    "as_json",
    is_flag=True,
    help="Emit findings as JSON, for editors and other tools.",
)
@click.option(
    "--config",
    "config_path",
    type=click.Path(exists=True, path_type=Path),
    default=None,
    help=(
        "Rule configuration. Defaults to c4studio.lint.json beside "
        "INPUT_FILE when that exists."
    ),
)
@click.option(
    "--ignore",
    "ignored",
    multiple=True,
    help="Rule code to skip. Repeatable; adds to any configured ignores.",
)
@click.option(
    "--select",
    "selected",
    multiple=True,
    help="Run only these rule codes. Repeatable.",
)
@click.option(
    "--schema",
    "schema_file",
    type=click.Path(path_type=Path),
    default=None,
    help=(
        "Model schema to check against. Defaults to the file the workspace "
        "names with the c4studio.schema property."
    ),
)
@click.option(
    "--exit-zero",
    is_flag=True,
    help="Report findings but exit 0, for a first run on an existing model.",
)
@click.option(
    "--calm-pattern",
    "calm_pattern",
    default=None,
    metavar="FILE|URL",
    help=(
        "For a FINOS CALM architecture: also validate it against this CALM "
        "pattern with the CALM CLI's `calm validate`, which must be installed."
    ),
)
def lint_command(
    input_file: Path,
    as_json: bool,
    config_path: Path | None,
    ignored: tuple[str, ...],
    selected: tuple[str, ...],
    schema_file: Path | None,
    exit_zero: bool,
    calm_pattern: str | None,
) -> None:
    """Check INPUT_FILE against the model standards.

    Where ``check`` asks whether the file parses, this asks whether it is
    a good model: elements nothing relates to, missing descriptions and
    technologies, relationships declared twice, styles that match nothing,
    badge colours that are not hex.

    The built-in rules are warnings — a model that breaks a house style
    still parses and still renders — so the exit code is what makes CI
    care: 1 when anything is found, unless ``--exit-zero``.

    A model schema adds your own rules (``--schema``, or the workspace's
    ``c4studio.schema`` property): properties, tags and relationships that
    kinds of element must have. A schema rule marked ``error`` fails even
    with ``--exit-zero``.

    Rules are configured in JSON, by default ``c4studio.lint.json`` beside
    INPUT_FILE::

        {"ignore": ["missing-technology"],
         "naming": {"container": "^[A-Z]"}}
    """
    import json as json_module

    from c4studio.lint import LintConfig, lint, load_config
    from c4studio.lint.schema import SchemaError, load_schema, schema_path
    from c4studio.sources import element_locations

    if config_path is None:
        beside = input_file.parent / "c4studio.lint.json"
        config_path = beside if beside.is_file() else None
    try:
        config = load_config(config_path) if config_path else LintConfig()
    except ValueError as error:
        raise click.ClickException(f"{config_path}: {error}") from error
    config.ignore.update(ignored)
    config.select.update(selected)

    workspace = _load_workspace(input_file)
    schema_file = schema_file or schema_path(workspace, input_file)
    schema = None
    if schema_file is not None:
        try:
            schema = load_schema(schema_file)
        except SchemaError as error:
            raise click.ClickException(f"{schema_file}: {error}") from error
    findings = lint(workspace, config, element_locations(input_file), schema)
    if calm_pattern is not None:
        findings += _calm_pattern_findings(input_file, calm_pattern)

    if as_json:
        click.echo(json_module.dumps([f.to_dict() for f in findings], indent=2))
    else:
        for finding in findings:
            click.echo(str(finding), err=True)
        if findings:
            counted = Counter(f.code for f in findings)
            summary = ", ".join(f"{code} ({n})" for code, n in counted.most_common())
            noun = "finding" if len(findings) == 1 else "findings"
            click.echo(f"{len(findings)} {noun}: {summary}", err=True)
        else:
            click.echo(f"{input_file}: no findings")

    # A schema rule marked "error" is one the team has said must hold, so
    # it fails even a first run that asked for --exit-zero.
    errors = any(f.severity is Severity.ERROR for f in findings)
    if errors or (findings and not exit_zero):
        raise SystemExit(1)


def _calm_pattern_findings(input_file: Path, pattern: str) -> list[Diagnostic]:
    """``c4 lint --calm-pattern``: the CALM CLI's findings (PP-294)."""
    from c4studio.languages.calm.language import CALM
    from c4studio.languages.calm.validate import CalmCliError, validate_against_pattern
    from c4studio.sources import detect_language

    if detect_language(input_file) is not CALM:
        raise click.UsageError(
            "--calm-pattern applies only to a FINOS CALM architecture"
        )
    try:
        return validate_against_pattern(input_file, pattern)
    except CalmCliError as exc:
        raise click.ClickException(str(exc)) from exc


@cli.command("diff")
@click.argument("input_file", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--from",
    "from_revision",
    default="HEAD",
    show_default=True,
    help="Revision to compare from — a branch, a tag or a SHA.",
)
@click.option(
    "--to",
    "to_revision",
    default=None,
    help="Revision to compare to. Defaults to the working tree.",
)
@click.option(
    "--json",
    "as_json",
    is_flag=True,
    help="Emit the diff as JSON, for a PR comment or a script.",
)
def diff_command(
    input_file: Path,
    from_revision: str,
    to_revision: str | None,
    as_json: bool,
) -> None:
    """What changed in INPUT_FILE between two revisions.

    Elements and relationships added, removed and changed, and the views
    a reviewer has to look at again. Compares the working tree against
    HEAD by default, which is the question you ask before opening a pull
    request.

    A renamed element with no alias reads as a removal and an addition —
    its id comes from its name, and nothing ties the two together. Such a
    pair is flagged rather than guessed at: a diff that invents a rename
    hides a deletion.
    """
    import json as json_module

    from c4studio.diff import DiffError, diff_workspaces, to_dict, workspace_at

    def load(revision: str | None) -> Workspace:
        if revision is None:
            return _load_workspace(input_file)
        # Loading reads everything it needs, so the copy goes at once.
        with tempfile.TemporaryDirectory(prefix="c4studio-diff-") as folder:
            return _load_workspace(workspace_at(revision, input_file, Path(folder)))

    try:
        before = load(from_revision)
        after = load(to_revision)
    except DiffError as error:
        raise click.ClickException(str(error)) from error

    result = diff_workspaces(before, after)

    if as_json:
        click.echo(json_module.dumps(to_dict(result), indent=2))
        return

    if result.empty:
        label = to_revision or "the working tree"
        click.echo(f"No model changes between {from_revision} and {label}.")
        return

    def section(title: str, lines: list[str]) -> None:
        if lines:
            click.echo(f"\n{title}")
            for line in lines:
                click.echo(f"  {line}")

    section(
        "Elements added",
        [f"{e.kind} {e.name!r} ({e.id})" for e in result.added_elements],
    )
    section(
        "Elements removed",
        [f"{e.kind} {e.name!r} ({e.id})" for e in result.removed_elements],
    )
    section(
        "Elements changed",
        [
            f"{c.kind} {c.name!r}: "
            + "; ".join(f"{ch.field} {ch.before!r} -> {ch.after!r}" for ch in c.changes)
            for c in result.changed_elements
        ],
    )
    section(
        "Relationships added",
        [
            f"{r.source} -> {r.destination} {r.description!r}"
            for r in result.added_relationships
        ],
    )
    section(
        "Relationships removed",
        [
            f"{r.source} -> {r.destination} {r.description!r}"
            for r in result.removed_relationships
        ],
    )
    section(
        "Relationships changed",
        [
            f"{c.source} -> {c.destination}: "
            + "; ".join(f"{ch.field} {ch.before!r} -> {ch.after!r}" for ch in c.changes)
            for c in result.changed_relationships
        ],
    )
    section(
        "Possibly renamed (reported, not assumed)",
        [f"{before} -> {after}" for before, after in result.possible_renames],
    )
    section("Views to look at again", list(result.affected_views))


def _list_templates(ctx: click.Context, value: bool) -> None:
    """``c4 publish --list-templates``: each bundled template and its layout."""
    if not value or ctx.resilient_parsing:
        return
    from c4studio.publish.template import bundled_names, load_bundled

    for name in bundled_names():
        template = load_bundled(name)
        click.echo(f"{name}\t{template.layout}\t{template.name}")
    ctx.exit()


def _copy_template(ctx: click.Context, value: tuple[str, Path] | None) -> None:
    """``c4 publish --copy-template NAME DIR``: a bundled template to edit."""
    if not value or ctx.resilient_parsing:
        return
    from c4studio.publish import TemplateError
    from c4studio.publish.template import copy_template

    name, destination = value
    try:
        written = copy_template(name, destination)
    except TemplateError as exc:
        raise click.ClickException(str(exc)) from exc
    for path in written:
        click.echo(f"Written: {path}")
    click.echo(f"Use it with: c4 publish <file> --template {destination}")
    ctx.exit()


def _list_themes(ctx: click.Context, value: bool) -> None:
    """``c4 publish --list-themes``: each bundled theme, its mode and look."""
    if not value or ctx.resilient_parsing:
        return
    from c4studio.publish.theme import bundled_theme_names, load_bundled_theme

    for name in bundled_theme_names():
        theme = load_bundled_theme(name)
        click.echo(f"{name}\t{theme.mode}\t{theme.description}")
    ctx.exit()


def _copy_theme(ctx: click.Context, value: tuple[str, Path] | None) -> None:
    """``c4 publish --copy-theme NAME DIR``: a bundled theme to edit."""
    if not value or ctx.resilient_parsing:
        return
    from c4studio.publish import TemplateError
    from c4studio.publish.theme import copy_theme

    name, destination = value
    try:
        written = copy_theme(name, destination)
    except TemplateError as exc:
        raise click.ClickException(str(exc)) from exc
    for path in written:
        click.echo(f"Written: {path}")
    click.echo(f"Use it with: c4 publish <file> --theme {destination}")
    ctx.exit()


@cli.command("publish")
@click.argument("input_file", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--output",
    "-o",
    type=click.Path(path_type=Path),
    default=Path("site"),
    show_default=True,
    help="Directory to write the site into.",
)
@click.option(
    "--perspective",
    default=None,
    help="Draw every diagram with this perspective shown.",
)
@click.option(
    "--no-layout",
    is_flag=True,
    default=False,
    help="Ignore the saved layout file and lay every diagram out afresh.",
)
@click.option(
    "--clean",
    is_flag=True,
    default=False,
    help=(
        "Replace the output directory, removing what was in it. Refused "
        "for one that holds the workspace or the current folder."
    ),
)
@click.option(
    "--template",
    "template_choice",
    default=None,
    metavar="NAME|DIR",
    help=(
        "The site's template: a bundled name (see --list-templates) or a "
        "template folder, relative to the workspace's folder. Default: the "
        "workspace's c4studio.publish.template, else 'default'."
    ),
)
@click.option(
    "--list-templates",
    is_flag=True,
    is_eager=True,
    expose_value=False,
    callback=lambda ctx, _param, value: _list_templates(ctx, value),
    help="List the bundled templates and exit.",
)
@click.option(
    "--copy-template",
    nargs=2,
    type=(str, click.Path(path_type=Path)),
    is_eager=True,
    expose_value=False,
    metavar="NAME DIR",
    callback=lambda ctx, _param, value: _copy_template(ctx, value),
    help="Write the bundled template NAME into the new folder DIR, to edit, and exit.",
)
@click.option(
    "--theme",
    "theme_choice",
    default=None,
    metavar="NAME|DIR",
    help=(
        "The site's theme: a bundled name (see --list-themes) or a theme "
        "folder, relative to the workspace's folder. Default: the "
        "workspace's c4studio.publish.theme, else the template's theme, "
        "else none."
    ),
)
@click.option(
    "--list-themes",
    is_flag=True,
    is_eager=True,
    expose_value=False,
    callback=lambda ctx, _param, value: _list_themes(ctx, value),
    help="List the bundled themes and exit.",
)
@click.option(
    "--copy-theme",
    nargs=2,
    type=(str, click.Path(path_type=Path)),
    is_eager=True,
    expose_value=False,
    metavar="NAME DIR",
    callback=lambda ctx, _param, value: _copy_theme(ctx, value),
    help="Write the bundled theme NAME into the new folder DIR, to edit, and exit.",
)
def publish_command(
    input_file: Path,
    output: Path,
    perspective: str | None,
    no_layout: bool,
    clean: bool,
    template_choice: str | None,
    theme_choice: str | None,
) -> None:
    """Write INPUT_FILE as a self-contained HTML site.

    Every view becomes a page, with the `!docs` prose and the ADRs beside
    them and navigation between. One page per view rather than one page
    with a switcher, so a link to a diagram survives being pasted into a
    ticket.

    For a CALM timeline, the site is of the current moment's architecture,
    with a page showing every moment side by side.

    The result has no external references — diagrams are inlined SVG and
    theme icons are embedded as data: URIs — so it works from a file://
    path, on an air-gapped machine, or on any static host.
    """
    from c4studio.graph.view_graph import perspective_names
    from c4studio.publish import OutputFolderError, TemplateError, publish
    from c4studio.publish.template import resolve_template
    from c4studio.publish.theme import resolve_theme
    from c4studio.render import RenderError

    timeline = _load_timeline(input_file)
    moments: list[Panel] = []
    if timeline is not None:
        # The site is of what is true now, with a page for the timeline.
        try:
            moments = moment_panels(timeline, use_layouts=not no_layout)
        except WorkspaceLoadError as exc:
            raise click.ClickException(str(exc)) from exc
        input_file = next(
            moment.path for moment in timeline.moments if moment.key == timeline.current
        )
    workspace = _load_workspace(input_file)
    try:
        template = resolve_template(template_choice, workspace, input_file.parent)
        theme = resolve_theme(
            theme_choice, workspace, template.theme, input_file.parent
        )
    except TemplateError as exc:
        raise click.ClickException(str(exc)) from exc
    if perspective is not None:
        offered = perspective_names(workspace)
        if perspective not in offered:
            raise click.ClickException(
                f"No perspective named '{perspective}' in this workspace. "
                f"Available: {', '.join(offered) or '(none)'}"
            )
    try:
        written = publish(
            workspace,
            output,
            layout_source=None if no_layout else input_file,
            perspective=perspective,
            clean=clean,
            template=template,
            source_dir=input_file.parent,
            warn=lambda message: click.echo(f"warning: {message}", err=True),
            theme=theme,
            timeline=(timeline.title, moments) if timeline is not None else None,
        )
    except (OutputFolderError, RenderError, TemplateError) as exc:
        raise click.ClickException(str(exc)) from exc

    click.echo(f"Written: {len(written)} files to {output}")
    click.echo(f"Open {output / 'index.html'}")


@cli.command("impact")
@click.argument("input_file", type=click.Path(exists=True, path_type=Path))
@click.argument("identifier")
@click.option(
    "--json",
    "as_json",
    is_flag=True,
    help="Emit the answer as JSON, for scripts and tickets.",
)
@click.option(
    "--depth",
    type=int,
    default=None,
    help="Stop after this many relationships (default: the whole graph).",
)
def impact_command(
    input_file: Path, identifier: str, as_json: bool, depth: int | None
) -> None:
    """What else is involved when IDENTIFIER changes.

    Answers the change-advisory question of the model rather than of
    whoever remembers: what depends on this element, what it depends on,
    and which diagrams to look at.

    Containment counts in both directions — changing a software system
    changes what is inside it, and a relationship declared against a
    container is one its system takes part in, which is the same rule the
    views apply when they lift an edge to the nearest visible ancestor.
    """
    import json as json_module

    from c4studio.impact import analyse, to_dict

    workspace = _load_workspace(input_file)
    try:
        result = analyse(workspace, identifier, depth)
    except KeyError as error:
        raise click.ClickException(
            f"No element with identifier {identifier!r}. "
            "Identifiers are the DSL aliases, which `c4 lint --json` and "
            "the Studio's element tree both show."
        ) from error

    if as_json:
        click.echo(json_module.dumps(to_dict(result), indent=2))
        return

    element = result.element
    click.echo(f"{element.kind} {element.name!r} ({element.id})")
    for title, hops in (
        ("Depends on it", result.dependents),
        ("It depends on", result.dependencies),
    ):
        click.echo(f"\n{title}: {len(hops)}")
        for hop in hops:
            click.echo(f"  {hop.depth}  {hop.kind:<15} {hop.name}  (via {hop.via})")
    click.echo(f"\nDrawn in {len(result.views)} view(s): {', '.join(result.views)}")


@cli.command("list-views")
@click.argument("input_file", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--json",
    "as_json",
    is_flag=True,
    help="Emit the view index as JSON, for tools rather than people.",
)
def list_views(input_file: Path, as_json: bool) -> None:
    """List all views defined in INPUT_FILE.

    ``--json`` emits the same index the web app serves from
    ``GET /api/views`` — the *same function*, so the two cannot drift —
    including which views are renderable and which one the DSL marks
    ``default``. The VS Code extension reads it to populate its view
    picker; the table above it is for reading.
    """
    import json as json_module

    workspace = _load_workspace(input_file)
    if as_json:
        click.echo(json_module.dumps(views_index(workspace), indent=2))
        return
    if not workspace.views:
        click.echo("No views found.")
        return
    click.echo(f"{'Key':<30} {'Type':<20} {'Element ID'}")
    click.echo("-" * 65)
    for view in workspace.views:
        click.echo(f"{view.key:<30} {view.type:<20} {view.element_id}")


@cli.command("list-perspectives")
@click.argument("input_file", type=click.Path(exists=True, path_type=Path))
@click.option(
    "--json",
    "as_json",
    is_flag=True,
    help="Emit the names as a JSON array, for tools rather than people.",
)
def list_perspectives(input_file: Path, as_json: bool) -> None:
    """List the perspective names used anywhere in INPUT_FILE.

    The same set the Studio's perspective picker offers and that
    ``c4 render --perspective`` accepts, from the same function, so a
    caller cannot be offered a name the renderer would refuse. Its own
    command rather than a field on ``list-views --json``: perspectives
    belong to the model, not to a view, and that JSON is an array whose
    shape other tools already read.
    """
    import json as json_module

    workspace = _load_workspace(input_file)
    names = perspective_names(workspace)
    if as_json:
        click.echo(json_module.dumps(names, indent=2))
        return
    if not names:
        click.echo("No perspectives found.")
        return
    for name in names:
        click.echo(name)


@cli.command("new")
@click.argument("output", type=click.Path(path_type=Path), required=False)
@click.option(
    "--format",
    "format_name",
    type=click.Choice(list(templates.SUFFIXES)),
    default=None,
    help=(
        "The language to write: Structurizr DSL or FINOS CALM. Without it, "
        "CALM when OUTPUT ends in .json, else DSL."
    ),
)
@click.option(
    "--template",
    "template_name",
    default="minimal",
    show_default=True,
    help="Which starter workspace to write.",
)
@click.option(
    "--name",
    "workspace_name",
    default=None,
    help="Workspace name. Defaults to the template's own.",
)
@click.option(
    "--list",
    "list_only",
    is_flag=True,
    help="List the available templates and exit.",
)
@click.option(
    "--force",
    is_flag=True,
    help="Overwrite OUTPUT if it already exists.",
)
def new(
    output: Path | None,
    format_name: str | None,
    template_name: str,
    workspace_name: str | None,
    list_only: bool,
    force: bool,
) -> None:
    """Write a starter workspace to OUTPUT.

    OUTPUT is workspace.dsl, or workspace.architecture.json with
    ``--format calm``, when it is not given.
    """
    language = format_name or templates.format_of(output.name if output else "")
    if list_only:
        for template in templates.list_templates(language):
            click.echo(f"{template.name:<16} {template.summary}")
        return

    if output is None:
        output = Path(f"workspace{templates.SUFFIXES[language]}")
    elif templates.format_of(output.name) != language:
        raise click.BadParameter(
            f"{output.name} is not a name for a {language} file: "
            f"it should end in {templates.SUFFIXES[language]}",
            param_hint="OUTPUT",
        )

    try:
        content = templates.render(template_name, workspace_name, language)
    except templates.TemplateError as exc:
        raise click.BadParameter(str(exc), param_hint="--template") from exc

    # Never clobber silently: the same rule the webapp's write path holds
    # to, for the same reason — this is someone's work.
    if output.exists() and not force:
        raise click.ClickException(
            f"{output} already exists. Pass --force to overwrite it."
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(content, encoding="utf-8")
    click.echo(f"Wrote {output} from the {template_name!r} template.")
    click.echo(f"Next: c4 webapp {output.parent if output.parent != Path() else '.'}")


@cli.command("webapp")
@click.argument("path", required=False, type=click.Path(exists=True, path_type=Path))
@click.option(
    "--config",
    "config_file",
    type=click.Path(dir_okay=False, path_type=Path),
    help=(
        "Read settings from this TOML file. Without it, the file named by "
        "C4STUDIO_CONFIG, else ~/.config/c4studio/config.toml if it exists. "
        "Flags given here win over the file."
    ),
)
@click.option(
    "--no-config",
    is_flag=True,
    help="Ignore every configuration file.",
)
@click.option(
    "--assistant/--no-assistant",
    default=False,
    help=(
        "Enable the DSL assistant. OFF BY DEFAULT: it is the one feature "
        "that sends your workspace source to an external API. Needs "
        "ANTHROPIC_API_KEY in the environment and the optional extra "
        "(pip install 'c4studio[assistant]')."
    ),
)
@click.option(
    "--dynamic-perspectives/--no-dynamic-perspectives",
    default=False,
    help=(
        "Let the server read a perspective's url for its live value. OFF "
        "BY DEFAULT: the addresses come from the workspace file, so "
        "opening someone else's model would otherwise make this machine "
        "call their hosts. Only http and https are followed."
    ),
)
@click.option("--port", default=8090, show_default=True, help="Port to listen on.")
@click.option("--host", default="127.0.0.1", show_default=True)
@click.option(
    "--browser/--no-browser",
    default=True,
    help="Open a browser window when the server starts (default: open).",
)
@click.option(
    "--viewer/--studio",
    default=False,
    help="Serve read-only (Viewer): the DSL cannot be edited in the browser.",
)
@click.pass_context
def webapp(
    ctx: click.Context,
    path: Path | None,
    config_file: Path | None,
    no_config: bool,
    port: int,
    host: str,
    browser: bool,
    viewer: bool,
    assistant: bool,
    dynamic_perspectives: bool,
) -> None:
    """Launch the React web application backend for PATH.

    PATH may be a directory (browsed as the source root) or a single source
    file (loaded eagerly, with its parent directory as the root). It may be
    left out when the configuration file names one.

    Serves the full Studio by default. ``--viewer`` serves Viewer instead:
    the DSL cannot be edited, though diagrams can still be arranged —
    the arrangement is saved in a per-user ``.layout.json`` file either way.

    ``--assistant`` additionally enables the DSL assistant, which is the
    one feature that sends your workspace source to an external API. It is
    off unless you ask for it, here or in your configuration file.
    """
    from c4studio.config import ConfigError, find_config, load_config
    from c4studio.webapp.server import run_server

    if no_config and config_file is not None:
        raise click.UsageError("--config and --no-config cannot be used together")
    try:
        config = load_config(None if no_config else find_config(config_file))
    except ConfigError as exc:
        raise click.ClickException(str(exc)) from exc
    settings = config.webapp

    def pick[T](name: str, given: T, configured: T | None) -> T:
        """A flag typed on the command line wins; then the file; then the default."""
        source = ctx.get_parameter_source(name)
        if source is click.core.ParameterSource.DEFAULT and configured is not None:
            return configured
        return given

    assistant = pick("assistant", assistant, settings.assistant)
    dynamic_perspectives = pick(
        "dynamic_perspectives", dynamic_perspectives, settings.dynamic_perspectives
    )
    viewer = pick("viewer", viewer, settings.viewer)
    host = pick("host", host, settings.host)
    port = pick("port", port, settings.port)
    browser = pick("browser", browser, settings.browser)

    if path is None:
        if settings.path is None:
            raise click.UsageError(
                "Missing argument 'PATH', and no configuration file names one "
                "(webapp.path)."
            )
        if not settings.path.exists():
            raise click.ClickException(
                f"{config.source}: webapp.path: {settings.path} does not exist"
            )
        path = settings.path

    if config.source is not None:
        on = [
            name
            for name, value in (
                ("assistant", assistant),
                ("dynamic perspectives", dynamic_perspectives),
                ("viewer", viewer),
            )
            if value
        ]
        click.echo(
            f"Using configuration {config.source}"
            + (f" ({', '.join(on)} on)" if on else ""),
            err=True,
        )
    if assistant and viewer:
        # Viewer cannot apply an edit, so the server leaves the assistant off.
        click.echo("The assistant is not available in Viewer mode.", err=True)

    if path.is_dir():
        root: Path = path
        initial: Path | None = None
    else:
        root = path.parent
        initial = path

    if browser:
        import threading
        import webbrowser

        url = f"http://{host}:{port}"
        threading.Timer(1.0, webbrowser.open, args=(url,)).start()

    run_server(
        root=root,
        initial=initial,
        host=host,
        port=port,
        read_only=viewer,
        assistant=assistant,
        dynamic_perspectives=dynamic_perspectives,
    )


@cli.group("config")
def config_group() -> None:
    """The configuration file that ``c4 webapp`` starts from."""


@config_group.command("path")
def config_path() -> None:
    """Print which configuration file ``c4 webapp`` would read.

    Prints the file named by C4STUDIO_CONFIG when it is set, else the user
    configuration file, and says whether it exists.
    """
    import os

    from c4studio.config import ENV_VAR, user_config_path

    named = os.environ.get(ENV_VAR)
    path = Path(named).expanduser() if named else user_config_path()
    state = "exists" if path.is_file() else "does not exist"
    via = f" (from {ENV_VAR})" if named else ""
    click.echo(f"{path}{via}: {state}")


@config_group.command("init")
@click.option(
    "--file",
    "target",
    type=click.Path(dir_okay=False, path_type=Path),
    help="Write here instead of the user configuration file.",
)
@click.option("--force", is_flag=True, help="Overwrite an existing file.")
def config_init(target: Path | None, force: bool) -> None:
    """Write a configuration file with every setting, commented out."""
    from c4studio.config import TEMPLATE, user_config_path

    path = target or user_config_path()
    if path.exists() and not force:
        raise click.ClickException(f"{path} already exists; pass --force to replace it")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(TEMPLATE, encoding="utf-8")
    click.echo(f"Wrote {path}")


@config_group.command("show")
@click.option(
    "--config",
    "config_file",
    type=click.Path(dir_okay=False, path_type=Path),
    help="Check this file instead of the one c4 webapp would find.",
)
def config_show(config_file: Path | None) -> None:
    """Check the configuration file and print the settings it makes."""
    from dataclasses import asdict

    from c4studio.config import ConfigError, find_config, load_config

    try:
        config = load_config(find_config(config_file))
    except ConfigError as exc:
        raise click.ClickException(str(exc)) from exc
    if config.source is None:
        click.echo("No configuration file; c4 webapp uses its defaults.")
        return
    click.echo(f"{config.source}")
    for key, value in asdict(config.webapp).items():
        if value is not None:
            shown = str(value).lower() if isinstance(value, bool) else value
            click.echo(f"  webapp.{key} = {shown}")
