"""View keys that are not file names stay inside the output folder (PP-349)."""

from __future__ import annotations

import json
from pathlib import Path

from click.testing import CliRunner

from c4studio.cli.main import _file_names, cli


def test_a_key_that_is_a_file_name_is_kept() -> None:
    assert _file_names(["Containers", "a b", "v1.2"]) == {
        "Containers": "Containers",
        "a b": "a b",
        "v1.2": "v1.2",
    }


def test_other_keys_are_made_safe_and_kept_apart() -> None:
    assert _file_names(["a/b", "a:b", "..", ""]) == {
        "a/b": "a-b",
        "a:b": "a-b-2",
        "..": "view",
        "": "view-2",
    }


def test_generate_writes_inside_its_folder(tmp_path: Path) -> None:
    source = tmp_path / "w.json"
    data = {
        "model": {"people": [{"id": "1", "name": "P"}]},
        "views": {"systemLandscapeViews": [{"key": "../../up", "includes": ["*"]}]},
    }
    source.write_text(json.dumps(data), encoding="utf-8")
    out = tmp_path / "a" / "b"
    result = CliRunner().invoke(cli, ["generate", str(source), "-o", str(out)])
    assert result.exit_code == 0, result.output
    assert [p.parent for p in tmp_path.rglob("*.mmd")] == [out]
