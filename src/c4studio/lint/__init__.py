"""Checking a model against standards: ``c4 lint`` and the Studio's findings.

* ``rules``: the built-in checks and how they are switched on and off;
* ``schema``: house rules written as JSON, beside ``model-schema.json``,
  the JSON Schema an editor checks them with;
* ``model``: the whole model flattened, which rules read and which the
  published site and the diff use too.

:func:`lint` and its configuration are the public API, so they are here.
"""

from __future__ import annotations

from c4studio.lint.rules import LintConfig, lint, load_config

__all__ = ["LintConfig", "lint", "load_config"]
