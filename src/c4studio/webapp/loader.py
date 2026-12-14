"""Workspace loading, kept here for existing imports.

The decision of what a file is and how to load it lives in
:mod:`c4studio.sources` (PP-286), which the CLI and the Studio share.
"""

from __future__ import annotations

from c4studio.sources import WorkspaceLoadError, load_workspace, watched_files

__all__ = ["WorkspaceLoadError", "load_workspace", "watched_files"]
