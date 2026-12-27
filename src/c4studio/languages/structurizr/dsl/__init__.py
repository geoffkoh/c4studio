"""Structurizr DSL parser.

``parse_dsl`` and ``parse_dsl_file`` turn DSL text into a
:class:`~c4studio.models.Workspace`. In the order the text goes through them:

- ``preprocess``: ``!include``, ``workspace extends``, ``!script``, constants
- ``tokens``: the tokeniser
- ``workspace``: the parser, put together from one class per part of the
  language: ``model``, ``views``, ``styles``, ``directives`` and
  ``documentation``, over ``identifiers``, ``bodies`` and ``base``
"""

from c4studio.languages.structurizr.dsl.errors import (
    ParseError,
    UnsupportedFeatureWarning,
)
from c4studio.languages.structurizr.dsl.preprocess import (
    SourceOverlay,
    collect_source_files,
)
from c4studio.languages.structurizr.dsl.workspace import parse_dsl, parse_dsl_file

__all__ = [
    "ParseError",
    "SourceOverlay",
    "UnsupportedFeatureWarning",
    "collect_source_files",
    "parse_dsl",
    "parse_dsl_file",
]
