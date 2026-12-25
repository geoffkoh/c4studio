"""The model checks the sidebar lists: ``c4 lint``, cached."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from c4studio.lint import LintConfig
from c4studio.lint import lint as run_lint
from c4studio.lint import load_config as load_lint_config
from c4studio.lint_schema import SchemaError, load_schema, schema_path
from c4studio.parser.locations import element_locations
from c4studio.webapp.paths import client_diagnostic, display_path
from c4studio.webapp.state import AppState

#: The lint configuration `c4 lint` reads beside a workspace.
_LINT_CONFIG = "c4studio.lint.json"


def _mtime(path: Path | None) -> str:
    if path is None:
        return "-"
    try:
        return str(path.stat().st_mtime_ns)
    except OSError:
        return "missing"


def checks_token_of(state: AppState) -> str:
    """What the model check depends on, cheaply: the reload generation and
    the schema and lint configuration files, which are not DSL and so are
    not watched by the reload. Changes whenever the check would."""
    if state.workspace is None or state.current_path is None:
        return ""
    schema = schema_path(state.workspace, state.current_path)
    config = state.current_path.parent / _LINT_CONFIG
    return (
        f"{state.generation}:{state.current_path}:{schema}:{_mtime(schema)}:"
        f"{_mtime(config)}"
    )


def run_checks(state: AppState) -> dict[str, Any]:
    """`c4 lint` over the loaded workspace, with its schema (PP-282).

    The same rules, configuration and schema the CLI uses, so the Studio
    and CI agree on what fails. A schema or configuration that cannot be
    read is reported rather than raised: the built-in rules still run.
    """
    token = checks_token_of(state)
    if state.checks_cache is not None and state.checks_cache[0] == token:
        return state.checks_cache[1]
    workspace = state.workspace
    source = state.current_path
    if workspace is None or source is None:
        return {"token": "", "findings": [], "schema": None, "schemaError": None}

    config = LintConfig()
    config_error = None
    config_file = source.parent / _LINT_CONFIG
    if config_file.is_file():
        try:
            config = load_lint_config(config_file)
        except ValueError as error:
            config_error = f"{_LINT_CONFIG}: {error}"

    schema = None
    schema_error = None
    schema_file = schema_path(workspace, source)
    if schema_file is not None:
        try:
            schema = load_schema(schema_file)
        except SchemaError as error:
            schema_error = str(error)

    findings = run_lint(workspace, config, element_locations(source), schema)
    data: dict[str, Any] = {
        "token": token,
        "findings": [client_diagnostic(state.root, d) for d in findings],
        "schema": display_path(state.root, schema_file),
        "schemaError": schema_error,
        "configError": config_error,
    }
    state.checks_cache = (token, data)
    return data
