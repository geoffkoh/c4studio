"""C4 mapping files and view switches named by an architecture (PP-292)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from c4studio.diff import workspace_at
from c4studio.languages.calm import (
    CalmLoadError,
    calm_watched_files,
    load_calm,
    project_calm,
)
from c4studio.languages.calm.mapping import (
    DEFAULT_MAPPING_URL,
    MappingEntry,
    MappingError,
    check_mapping,
    default_mapping,
    load_mapping,
)
from c4studio.models import Location
from c4studio.sources import load_workspace, watched_files


def _write(path: Path, data: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")
    return path


def _architecture(metadata: dict[str, Any] | None = None) -> dict[str, Any]:
    document: dict[str, Any] = {
        "nodes": [
            {
                "unique-id": "user",
                "node-type": "actor",
                "name": "User",
                "description": "u",
            },
            {
                "unique-id": "shop",
                "node-type": "system",
                "name": "Shop",
                "description": "s",
            },
            {
                "unique-id": "api",
                "node-type": "service",
                "name": "API",
                "description": "a",
            },
            {
                "unique-id": "db",
                "node-type": "database",
                "name": "DB",
                "description": "d",
            },
            {
                "unique-id": "q",
                "node-type": "queue",
                "name": "Queue",
                "description": "q",
            },
        ],
        "relationships": [
            {
                "unique-id": "shop-has",
                "relationship-type": {
                    "composed-of": {"container": "shop", "nodes": ["api", "db"]}
                },
            },
            {
                "unique-id": "user-api",
                "relationship-type": {"interacts": {"actor": "user", "nodes": ["api"]}},
            },
            {
                "unique-id": "api-db",
                "relationship-type": {
                    "connects": {
                        "source": {"node": "api"},
                        "destination": {"node": "db"},
                    }
                },
            },
        ],
        "flows": [
            {
                "unique-id": "flow-buy",
                "name": "Buy",
                "description": "Buying",
                "transitions": [
                    {"relationship-unique-id": "user-api", "sequence-number": 1},
                ],
            }
        ],
    }
    if metadata is not None:
        document["metadata"] = metadata
    return document


# -- the mapping format -----------------------------------------------------


@pytest.mark.parametrize(
    ("document", "problem"),
    [
        ([], "not a JSON object"),
        ({"unique-id": "m", "views": {}}, '"views" is not a mapping field'),
        ({}, '"unique-id" must be a non-empty string'),
        ({"unique-id": "m", "$id": "mapping.json"}, '"$id" must be an absolute URI'),
        ({"unique-id": "m", "nesting": "flat"}, '"nesting" must be'),
        ({"unique-id": "m", "node-types": {"x": "box"}}, '"x" must map to one of'),
        (
            {"unique-id": "m", "node-types": {"x": {"kind": "container", "colour": 1}}},
            '"colour"',
        ),
        (
            {
                "unique-id": "m",
                "node-types": {"x": {"kind": "container", "external": "yes"}},
            },
            "must be true or false",
        ),
        (
            {
                "unique-id": "m",
                "node-types": {"x": {"kind": "hidden", "external": True}},
            },
            "can be external only",
        ),
    ],
)
def test_finos_rules_are_enforced(document: Any, problem: str) -> None:
    with pytest.raises(MappingError, match=problem.replace("$", r"\$")):
        check_mapping(document, "m.json")


def test_a_mapping_that_extends_nothing_names_every_type(tmp_path: Path) -> None:
    """FINOS's merge: the default is a layer only when it is extended."""
    _write(
        tmp_path / "m.json", {"unique-id": "m", "node-types": {"queue": "container"}}
    )
    mapping, files = load_mapping("m.json", tmp_path)
    assert files == [(tmp_path / "m.json").resolve()]
    assert mapping.unique_id == "m"
    assert mapping.node_types == {"queue": MappingEntry("container")}


def test_extending_the_default_layers_over_it(tmp_path: Path) -> None:
    _write(
        tmp_path / "m.json",
        {
            "unique-id": "m",
            "extends": DEFAULT_MAPPING_URL,
            "node-types": {"database": {"kind": "container", "external": True}},
            "nesting": "strict",
        },
    )
    mapping, _ = load_mapping("m.json", tmp_path)
    assert mapping.node_types["actor"] == MappingEntry("person")
    assert mapping.node_types["database"] == MappingEntry("container", external=True)
    assert mapping.nesting == "strict"


def test_a_chain_of_files_relative_and_by_file_uri(tmp_path: Path) -> None:
    base = _write(
        tmp_path / "base" / "base.json",
        {
            "unique-id": "base",
            "extends": DEFAULT_MAPPING_URL,
            "node-types": {"queue": "hidden"},
        },
    )
    _write(
        tmp_path / "team" / "team.json",
        {
            "unique-id": "team",
            "extends": "../base/base.json",
            "node-types": {"ldap": "hidden"},
        },
    )
    mapping, files = load_mapping("team/team.json", tmp_path)
    assert [f.name for f in files] == ["team.json", "base.json"]
    assert mapping.unique_id == "team"
    assert mapping.node_types["queue"].kind == "hidden"
    assert mapping.node_types["ldap"].kind == "hidden"
    assert mapping.node_types["actor"].kind == "person"

    by_uri, _ = load_mapping(base.resolve().as_uri(), Path("/nowhere"))
    assert by_uri.unique_id == "base"


def test_the_default_url_itself(tmp_path: Path) -> None:
    mapping, files = load_mapping(DEFAULT_MAPPING_URL, tmp_path)
    assert mapping == default_mapping()
    assert files == []


@pytest.mark.parametrize(
    ("setup", "reference", "problem"),
    [
        ({}, "missing.json", "does not exist"),
        ({"bad.json": "{"}, "bad.json", "not valid JSON"),
        ({}, "https://example.com/m.json", "does not fetch"),
        (
            {
                "a.json": {"unique-id": "a", "extends": "b.json"},
                "b.json": {"unique-id": "b", "extends": "a.json"},
            },
            "a.json",
            "extends itself",
        ),
    ],
)
def test_unusable_mappings(
    tmp_path: Path, setup: dict[str, Any], reference: str, problem: str
) -> None:
    for name, content in setup.items():
        if isinstance(content, str):
            (tmp_path / name).write_text(content)
        else:
            _write(tmp_path / name, content)
    with pytest.raises(MappingError, match=problem):
        load_mapping(reference, tmp_path)


# -- an architecture naming its mapping --------------------------------------


def test_the_architecture_names_its_mapping(tmp_path: Path) -> None:
    _write(
        tmp_path / "mappings" / "acme.json",
        {
            "unique-id": "acme",
            "extends": DEFAULT_MAPPING_URL,
            "node-types": {"queue": {"kind": "software-system", "external": True}},
        },
    )
    arch = _write(
        tmp_path / "arch.json",
        _architecture({"c4studio.calm.mappingFile": "mappings/acme.json"}),
    )
    workspace = load_workspace(arch)
    queue = next(s for s in workspace.software_systems if s.id == "q")
    assert queue.location is Location.EXTERNAL

    default = project_calm(json.dumps(_architecture()), name="x").workspace
    queue = next(s for s in default.software_systems if s.id == "q")
    assert queue.location is not Location.EXTERNAL


def test_a_broken_mapping_is_an_error_at_the_key(tmp_path: Path) -> None:
    arch = tmp_path / "arch.json"
    arch.write_text(
        json.dumps(_architecture({"c4studio.calm.mappingFile": "nope.json"}), indent=2)
    )
    with pytest.raises(CalmLoadError) as caught:
        load_calm(arch)
    (diagnostic,) = [d for d in caught.value.diagnostics if d.code == "calm:mapping"]
    assert "does not exist" in diagnostic.message
    lines = arch.read_text().splitlines()
    assert diagnostic.line is not None
    assert "c4studio.calm.mappingFile" in lines[diagnostic.line - 1]


def test_the_mapping_is_watched(tmp_path: Path) -> None:
    _write(tmp_path / "m.json", {"unique-id": "m", "extends": DEFAULT_MAPPING_URL})
    arch = _write(
        tmp_path / "arch.json", _architecture({"c4studio.calm.mappingFile": "m.json"})
    )
    expected = [arch, (tmp_path / "m.json").resolve()]
    assert calm_watched_files(arch) == expected
    assert watched_files(arch) == expected


def test_metadata_as_an_array_is_read_too(tmp_path: Path) -> None:
    _write(
        tmp_path / "m.json",
        {
            "unique-id": "m",
            "extends": DEFAULT_MAPPING_URL,
            "node-types": {"queue": "hidden"},
        },
    )
    arch = _write(
        tmp_path / "arch.json",
        _architecture([{"owner": "x"}, {"c4studio.calm.mappingFile": "m.json"}]),  # type: ignore[arg-type]
    )
    workspace = load_workspace(arch)
    assert "q" not in {s.id for s in workspace.software_systems}


# -- view switches -----------------------------------------------------------


def _keys(metadata: dict[str, Any]) -> list[str]:
    workspace = project_calm(json.dumps(_architecture(metadata)), name="x").workspace
    return [v.key for v in workspace.views]


def test_every_family_by_default() -> None:
    assert _keys({}) == [
        "landscape",
        "context-shop",
        "context-q",
        "containers-shop",
        "flow-buy",
    ]


def test_families_can_be_switched_off() -> None:
    assert _keys({"c4studio.calm.viewFamilies": ["flows"]}) == ["flow-buy"]
    assert _keys({"c4studio.calm.viewFamilies": "landscape, containers"}) == [
        "landscape",
        "containers-shop",
    ]


def test_an_unknown_family_is_a_warning() -> None:
    workspace = project_calm(
        json.dumps(
            _architecture({"c4studio.calm.viewFamilies": ["landscape", "maps"]})
        ),
        name="x",
    ).workspace
    assert [v.key for v in workspace.views] == ["landscape"]
    (warning,) = [d for d in workspace.diagnostics if d.code == "calm:views"]
    assert "'maps'" in warning.message


# -- c4 diff -----------------------------------------------------------------


def _commit(root: Path) -> None:
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(
        [
            "git",
            "-C",
            str(root),
            "-c",
            "user.email=t@example.com",
            "-c",
            "user.name=t",
            "commit",
            "-qm",
            "c",
        ],
        check=True,
    )


def test_diff_takes_a_mapping_from_outside_the_folder(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    _write(
        tmp_path / "mappings" / "m.json",
        {
            "unique-id": "m",
            "extends": DEFAULT_MAPPING_URL,
            "node-types": {"queue": "container"},
        },
    )
    arch = _write(
        tmp_path / "arch" / "arch.json",
        _architecture({"c4studio.calm.mappingFile": "../mappings/m.json"}),
    )
    _commit(tmp_path)
    old = workspace_at("HEAD", arch, tmp_path / "old")
    assert (old.parent.parent / "mappings" / "m.json").exists()
    workspace = load_workspace(old)
    assert "q" in {c.id for s in workspace.software_systems for c in s.containers}
