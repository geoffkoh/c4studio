"""The Structurizr DSL parser.

The code is in :mod:`c4studio.languages.structurizr`. This path is part of
the Python API, so it stays.
"""

from c4studio.languages.structurizr.dsl import (
    ParseError,
    SourceOverlay,
    UnsupportedFeatureWarning,
    collect_source_files,
    parse_dsl,
    parse_dsl_file,
)

__all__ = [
    "ParseError",
    "SourceOverlay",
    "UnsupportedFeatureWarning",
    "collect_source_files",
    "parse_dsl",
    "parse_dsl_file",
]
