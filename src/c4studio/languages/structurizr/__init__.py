"""Structurizr: its DSL and its workspace JSON.

``dsl`` parses the DSL, ``json_reader`` and ``json_writer`` read and write
workspace JSON, ``locations`` finds where the DSL defines each element and
style, and ``style_edit`` changes style rules in the DSL's text.
"""

from c4studio.languages.structurizr.dsl import (
    ParseError,
    collect_source_files,
    parse_dsl,
    parse_dsl_file,
)
from c4studio.languages.structurizr.json_reader import parse_json

__all__ = [
    "ParseError",
    "collect_source_files",
    "parse_dsl",
    "parse_dsl_file",
    "parse_json",
]
