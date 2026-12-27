"""``c4studio.calm.readOnly``: an architecture locks itself (PP-322)."""

from __future__ import annotations

import json

import pytest

from c4studio.languages.calm import READ_ONLY_KEY, calm_locked


def _doc(metadata: object) -> str:
    return json.dumps({"nodes": [], "relationships": [], "metadata": metadata})


@pytest.mark.parametrize(
    ("text", "locked"),
    [
        (_doc({READ_ONLY_KEY: True}), True),
        (_doc([{"owner": "x"}, {READ_ONLY_KEY: True}]), True),
        (_doc({READ_ONLY_KEY: False}), False),
        (_doc({READ_ONLY_KEY: "true"}), False),
        (_doc({}), False),
        (json.dumps({"nodes": []}), False),
        ("{ not json", False),
        ("[]", False),
    ],
)
def test_only_a_json_true_locks(text: str, locked: bool) -> None:
    assert calm_locked(text) is locked
