"""The languages c4studio reads, and which one a suffix or a document is.

To add one: a package beside the others with a
:class:`~c4studio.languages.base.Language` in it, and its place in
:data:`LANGUAGES`.
"""

from __future__ import annotations

from typing import Any

from c4studio.languages.base import Language
from c4studio.languages.calm.language import CALM
from c4studio.languages.structurizr.language import DSL, STRUCTURIZR_JSON

#: Every language. Where two could claim a JSON document, the first does.
LANGUAGES: tuple[Language, ...] = (DSL, STRUCTURIZR_JSON, CALM)

#: What a file nothing recognises is checked as.
DEFAULT_LANGUAGE: Language = DSL

#: Suffixes that may hold a source the Studio lists or edits. JSON is read
#: to say whose it is.
SOURCE_SUFFIXES = frozenset(
    {".json"} | {suffix for lang in LANGUAGES for suffix in lang.suffixes if suffix}
)

#: The languages ``c4 export`` writes, by the name ``--format`` takes.
EXPORT_FORMATS: dict[str, Language] = {
    lang.export_format: lang for lang in LANGUAGES if lang.export_format is not None
}


def language_of_suffix(suffix: str) -> Language | None:
    """The language of every file with ``suffix``, in lower case."""
    return next((lang for lang in LANGUAGES if suffix in lang.suffixes), None)


def language_of_json(data: Any) -> Language | None:
    """The language of parsed JSON, or ``None`` when it is no workspace."""
    return next((lang for lang in LANGUAGES if lang.recognises(data)), None)


def describe_json(data: Any) -> str:
    """Say what a JSON document that is not a workspace appears to be."""
    if not isinstance(data, dict):
        return "it is JSON, but not an object"
    for lang in LANGUAGES:
        described = lang.describe(data)
        if described is not None:
            return described
    if "rules" in data or "namespaces" in data:
        return "it looks like a c4studio model schema"
    if {"ignore", "select", "naming"} & set(data):
        return "it looks like a c4studio lint configuration"
    signs = [lang.json_sign for lang in LANGUAGES if lang.json_sign]
    return f"it has neither {' nor '.join(signs)}"
