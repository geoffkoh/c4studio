"""Structurizr workspace JSON from a model.

The code is in :mod:`c4studio.languages.structurizr.json_writer`. This path is
part of the Python API, so it stays.
"""

from c4studio.languages.structurizr.json_writer import (
    export_json,
    export_json_file,
    unsupported_relationships,
    workspace_to_json,
)

__all__ = [
    "export_json",
    "export_json_file",
    "unsupported_relationships",
    "workspace_to_json",
]
