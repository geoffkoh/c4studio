"""The Studio's model check: ``c4 lint`` and the schema, served (PP-282)."""

from __future__ import annotations

import json
import os
import shutil
from pathlib import Path

from fastapi.testclient import TestClient

from c4studio.webapp.server import create_app

SAMPLES = Path(__file__).resolve().parent.parent.parent / "samples" / "structurizr"


def _copy_sample(tmp_path: Path) -> Path:
    for name in (
        "workspace.dsl",
        "network-security.schema.json",
    ):
        shutil.copy(SAMPLES / "features/network-security" / name, tmp_path / name)
    return tmp_path / "workspace.dsl"


def _client(source: Path) -> TestClient:
    return TestClient(create_app(source.parent, initial=source))


def test_a_clean_model_names_its_schema_and_has_no_findings(tmp_path: Path) -> None:
    checks = _client(_copy_sample(tmp_path)).get("/api/checks").json()
    assert checks["schema"] == "network-security.schema.json"
    assert checks["schemaError"] is None
    assert checks["findings"] == []
    assert checks["token"]


def test_findings_name_the_element_and_its_line(tmp_path: Path) -> None:
    source = _copy_sample(tmp_path)
    source.write_text(
        source.read_text(encoding="utf-8").replace(
            '"fw.ruleset" "core-2026.12"', '"fw.release" "core-2026.12"'
        ),
        encoding="utf-8",
    )
    findings = _client(source).get("/api/checks").json()["findings"]
    by_code = {finding["code"]: finding for finding in findings}
    policy = by_code["schema:firewall-policy"]
    assert policy["elementId"] == "coreFw"
    assert policy["severity"] == "error"
    assert policy["path"] == "workspace.dsl"
    assert isinstance(policy["line"], int)
    assert "no property 'fw.ruleset'" in policy["message"]
    assert by_code["schema:namespace-fw"]["elementId"] == "coreFw"


def test_a_broken_schema_is_reported_and_the_built_in_rules_still_run(
    tmp_path: Path,
) -> None:
    source = _copy_sample(tmp_path)
    (tmp_path / "network-security.schema.json").write_text(
        json.dumps({"rules": [{"id": "r"}]}), encoding="utf-8"
    )
    # An orphan, for a built-in rule to find.
    source.write_text(
        source.read_text(encoding="utf-8").replace(
            "    model {\n",
            '    model {\n        lonely = person "Lonely" "Nobody talks to me"\n',
            1,
        ),
        encoding="utf-8",
    )
    checks = _client(source).get("/api/checks").json()
    assert checks["schemaError"] == "rules[0]: missing 'match'"
    assert [f["code"] for f in checks["findings"]] == ["orphan-element"]
    assert checks["findings"][0]["elementId"] == "lonely"


def test_the_heartbeat_token_follows_the_schema_file(tmp_path: Path) -> None:
    """The schema is not a watched source, so its edits move the token."""
    source = _copy_sample(tmp_path)
    client = _client(source)
    before = client.get("/api/status").json()["checks"]
    assert before == client.get("/api/checks").json()["token"]
    assert client.get("/api/status").json()["checks"] == before

    schema = tmp_path / "network-security.schema.json"
    data = json.loads(schema.read_text(encoding="utf-8"))
    data["rules"].append(
        {
            "id": "everything-owned",
            "match": {"kind": "containerInstance"},
            "require": {"properties": {"owner": True}},
        }
    )
    schema.write_text(json.dumps(data), encoding="utf-8")
    stat = schema.stat()
    os.utime(schema, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000_000))

    after = client.get("/api/status").json()["checks"]
    assert after != before
    checks = client.get("/api/checks").json()
    assert checks["token"] == after
    assert {f["code"] for f in checks["findings"]} == {"schema:everything-owned"}


def test_no_workspace_no_checks(tmp_path: Path) -> None:
    client = TestClient(create_app(tmp_path))
    assert client.get("/api/checks").status_code == 409
