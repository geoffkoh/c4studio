"""Themes for CALM architectures (PP-303).

A CALM architecture names Structurizr theme files in its metadata, under
``c4studio.calm.theme``, so one house theme styles DSL workspaces and CALM
architectures alike. Its styles match the tags the projection gives every
element: ``CALM:<node-type>`` and ``CALM:control:<id>``.
"""

from __future__ import annotations

import base64
import json
import subprocess
from pathlib import Path
from typing import Any

import pytest

from c4studio.diff import workspace_at
from c4studio.graph.view_graph import build_view_graph
from c4studio.languages.calm import calm_watched_files, load_calm
from c4studio.languages.structurizr.dsl import parse_dsl_file
from c4studio.lint import lint
from c4studio.models import Workspace
from c4studio.sources import load_workspace

PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
)

THEME = {
    "name": "House",
    "elements": [
        {"tag": "CALM:database", "background": "#aa0000", "icon": "icons/db.png"},
        {"tag": "CALM:control:pci", "border": "Dashed", "stroke": "#ff6600"},
        # The same house theme serves DSL workspaces through their own tags.
        {"tag": "Database", "background": "#aa0000"},
    ],
    "relationships": [{"tag": "CALM:control:pci", "color": "#ff6600"}],
}


def _write(path: Path, data: Any) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = data if isinstance(data, str) else json.dumps(data, indent=2)
    path.write_text(text, encoding="utf-8")
    return path


def _architecture(metadata: dict[str, Any] | list[Any] | None = None) -> dict[str, Any]:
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
                "controls": {
                    "pci": {
                        "description": "Card data",
                        "requirements": [
                            {
                                "requirement-url": "https://example.com/pci.json",
                                "config-url": "https://example.com/pci-config.json",
                            }
                        ],
                    }
                },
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
                "description": "Reads and writes",
                "relationship-type": {
                    "connects": {
                        "source": {"node": "api"},
                        "destination": {"node": "db"},
                    }
                },
                "controls": {
                    "pci": {
                        "description": "Encrypted",
                        "requirements": [
                            {
                                "requirement-url": "https://example.com/tls.json",
                                "config-url": "https://example.com/tls-config.json",
                            }
                        ],
                    }
                },
            },
        ],
    }
    if metadata is not None:
        document["metadata"] = metadata
    return document


@pytest.fixture
def theme(tmp_path: Path) -> Path:
    """A house theme in its own folder, with an icon beside it."""
    path = _write(tmp_path / "house" / "theme.json", THEME)
    (path.parent / "icons").mkdir()
    (path.parent / "icons" / "db.png").write_bytes(PNG)
    return path


def _node(workspace: Workspace, node_id: str) -> dict[str, Any]:
    for view in workspace.views:
        for node in build_view_graph(workspace, view)["nodes"]:
            if node["id"] == node_id:
                return dict(node)
    raise AssertionError(f"{node_id} is drawn in no view")


def _edge(workspace: Workspace, rel_id: str) -> dict[str, Any]:
    for view in workspace.views:
        for edge in build_view_graph(workspace, view)["edges"]:
            if (
                edge["id"] == rel_id
                or edge.get("data", {}).get("relationshipId") == rel_id
            ):
                return dict(edge)
    raise AssertionError(f"{rel_id} is drawn in no view")


def _codes(workspace: Workspace) -> list[str]:
    return [
        d.code or ""
        for d in workspace.diagnostics
        if (d.code or "").startswith("calm:theme")
    ]


def test_without_a_theme_nothing_changes(tmp_path: Path) -> None:
    workspace = load_calm(_write(tmp_path / "a.json", _architecture()))
    assert workspace.views.configuration.theme_file_styles.element_styles == []
    assert _codes(workspace) == []


def test_a_theme_styles_elements_by_node_type(tmp_path: Path, theme: Path) -> None:
    arch = _write(
        tmp_path / "arch" / "a.json",
        _architecture({"c4studio.calm.theme": "../house/theme.json"}),
    )
    workspace = load_calm(arch)
    assert _codes(workspace) == []
    db = _node(workspace, "db")
    assert db["data"]["background"] == "#aa0000"
    # The icon is relative to the theme file and embedded: nothing to fetch.
    expected = "data:image/png;base64," + base64.b64encode(PNG).decode("ascii")
    assert db["data"]["icon"] == expected
    # A service is not a database, and keeps the default style.
    assert _node(workspace, "api")["data"].get("background") != "#aa0000"


def test_a_theme_styles_what_a_control_covers(tmp_path: Path, theme: Path) -> None:
    arch = _write(
        tmp_path / "arch" / "a.json",
        _architecture({"c4studio.calm.theme": "../house/theme.json"}),
    )
    workspace = load_calm(arch)
    assert _node(workspace, "db")["data"]["stroke"] == "#ff6600"
    assert _edge(workspace, "api-db")["data"]["color"] == "#ff6600"


def test_several_themes_in_order_and_metadata_as_an_array(
    tmp_path: Path, theme: Path
) -> None:
    _write(
        tmp_path / "arch" / "local.json",
        {"elements": [{"tag": "CALM:service", "background": "#00aa00"}]},
    )
    arch = _write(
        tmp_path / "arch" / "a.json",
        # CALM allows metadata as an array of objects.
        _architecture(
            [
                {"owner": "team"},
                {"c4studio.calm.theme": ["../house/theme.json", "local.json"]},
            ]
        ),
    )
    workspace = load_calm(arch)
    tags = [
        s.tag for s in workspace.views.configuration.theme_file_styles.element_styles
    ]
    assert tags == ["CALM:database", "CALM:control:pci", "Database", "CALM:service"]
    assert _node(workspace, "api")["data"]["background"] == "#00aa00"


@pytest.mark.parametrize(
    ("value", "message"),
    [
        ("missing.json", "theme file not found: 'missing.json'"),
        ("https://example.com/theme.json", "is not fetched"),
        ("bad.json", "'bad.json' is not a valid theme"),
        (42, "must be the path of a theme file"),
        (["ok", 1], "must be the path of a theme file"),
    ],
)
def test_a_theme_that_cannot_be_used_is_a_warning(
    tmp_path: Path, value: object, message: str
) -> None:
    _write(tmp_path / "bad.json", "{not json")
    arch = _write(tmp_path / "a.json", _architecture({"c4studio.calm.theme": value}))
    workspace = load_calm(arch)  # still drawn
    warnings = [d for d in workspace.diagnostics if d.code == "calm:theme"]
    assert len(warnings) == 1
    assert message in warnings[0].message
    assert warnings[0].message.startswith("metadata.c4studio.calm.theme:")
    assert warnings[0].line is not None
    assert workspace.views.configuration.theme_file_styles.element_styles == []


def test_a_theme_url_is_never_fetched(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def no_network(*_args: object, **_kwargs: object) -> None:
        raise AssertionError("a CALM theme must not touch the network")

    monkeypatch.setattr("c4studio.themes.urlopen", no_network)
    monkeypatch.setattr("c4studio.icons.images.urlopen", no_network)
    arch = _write(
        tmp_path / "a.json",
        _architecture({"c4studio.calm.theme": "https://example.com/theme.json"}),
    )
    workspace = load_calm(arch)
    _node(workspace, "db")
    assert workspace.views.configuration.themes == []


def test_the_theme_file_is_watched(tmp_path: Path, theme: Path) -> None:
    arch = _write(
        tmp_path / "arch" / "a.json",
        _architecture({"c4studio.calm.theme": ["../house/theme.json", "gone.json"]}),
    )
    assert calm_watched_files(arch) == [arch, theme.resolve()]


def test_the_theme_does_not_make_lint_findings(tmp_path: Path, theme: Path) -> None:
    """Theme styles for tags the architecture does not use are not the author's."""
    arch = _write(
        tmp_path / "arch" / "a.json",
        _architecture({"c4studio.calm.theme": "../house/theme.json"}),
    )
    findings = lint(load_calm(arch))
    assert not [f for f in findings if f.code == "unused-style"]


def test_one_theme_serves_dsl_and_calm(tmp_path: Path, theme: Path) -> None:
    dsl = _write(
        tmp_path / "workspace.dsl",
        'workspace "T" {\n'
        "    model {\n"
        '        s = softwareSystem "S" {\n'
        '            db = container "DB" "" "" "Database"\n'
        "        }\n"
        "    }\n"
        "    views {\n"
        "        container s Containers {\n"
        "            include *\n"
        "        }\n"
        '        theme "house/theme.json"\n'
        "    }\n"
        "}\n",
    )
    arch = _write(
        tmp_path / "arch" / "a.json",
        _architecture({"c4studio.calm.theme": "../house/theme.json"}),
    )
    from_dsl = _node(parse_dsl_file(dsl), "db")["data"]["background"]
    from_calm = _node(load_calm(arch), "db")["data"]["background"]
    assert from_dsl == from_calm == "#aa0000"


def _commit(root: Path) -> None:
    subprocess.run(["git", "-C", str(root), "add", "-A"], check=True)
    subprocess.run(
        ["git", "-C", str(root), "-c", "user.email=t@example.com",
         "-c", "user.name=t", "commit", "-qm", "c"],
        check=True,
    )  # fmt: skip


def test_diff_takes_a_theme_from_outside_the_folder(
    tmp_path: Path, theme: Path
) -> None:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    arch = _write(
        tmp_path / "arch" / "a.json",
        _architecture({"c4studio.calm.theme": "../house/theme.json"}),
    )
    _commit(tmp_path)
    old = workspace_at("HEAD", arch, tmp_path / "old")
    assert (old.parent.parent / "house" / "theme.json").exists()
    workspace = load_workspace(old)
    assert _codes(workspace) == []
    assert _node(workspace, "db")["data"]["background"] == "#aa0000"


def test_borders_and_line_styles_are_drawn(tmp_path: Path) -> None:
    """Both were read from a DSL workspace's rules and dropped from a theme's."""
    _write(
        tmp_path / "theme.json",
        {
            "elements": [
                {"tag": "CALM:control:pci", "border": "Dashed"},
                {"tag": "CALM:service", "background": "#00aa00"},
                # One scheme is painted, so this must not win over the rule above.
                {
                    "tag": "CALM:service",
                    "background": "#000000",
                    "colorScheme": "Dark",
                },
            ],
            "relationships": [{"tag": "CALM:control:pci", "style": "Dotted"}],
        },
    )
    workspace = load_calm(
        _write(
            tmp_path / "a.json", _architecture({"c4studio.calm.theme": "theme.json"})
        )
    )
    assert _node(workspace, "db")["data"]["border"] == "Dashed"
    assert _node(workspace, "api")["data"]["background"] == "#00aa00"
    assert _edge(workspace, "api-db")["data"]["lineStyle"] == "dotted"
