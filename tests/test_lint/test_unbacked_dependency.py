"""In-scope work relying on something planned must say so (PP-414)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.lint import LintConfig, lint, load_config
from c4studio.sources import load_workspace

SAMPLES = Path(__file__).parents[2] / "samples"


def _badges(text: str) -> str:
    return f'properties {{\n"c4studio.badges" "{text}"\n}}' if text else ""


def _found(
    *,
    source: str = "In scope",
    target: str = "planned",
    inner: str = "",
    on_target: str = "",
    on_line: str = "",
    on_source: str = "",
    link: str = "ours -> api",
    config: LintConfig | None = None,
) -> list[str]:
    workspace = parse_dsl(f"""
workspace {{
    !impliedRelationships true
    model {{
        ours = softwareSystem "Ours" "" "{source}" {{
            {_badges(on_source)}
            web = container "Web"
        }}
        theirs = softwareSystem "Theirs" "" "{target}" {{
            {_badges(on_target)}
            api = container "Api" "" "" "{inner}"
        }}
        {link} "Calls" {{
            {_badges(on_line)}
        }}
    }}
}}
""")
    config = config or LintConfig()
    config.select = {"unbacked-dependency"}
    return [finding.message for finding in lint(workspace, config)]


def test_a_dependency_nobody_wrote_down_is_a_finding() -> None:
    [message] = _found(link="ours -> theirs")
    assert "'Ours' depends on 'Theirs', which is planned" in message
    assert "an ASM- or RSK- badge" in message


@pytest.mark.parametrize(
    ("given", "count"),
    [
        ({"on_line": "ASM-008"}, 0),
        ({"on_target": "OPN-001, RSK-011"}, 0),
        # An open point is not an assumption, and one on the source says
        # nothing about what it relies on.
        ({"on_target": "OPN-001"}, 1),
        ({"on_source": "ASM-008"}, 1),
        ({"source": "Other"}, 0),
        ({"target": "Live"}, 0),
        ({"target": "Planned", "source": "in scope"}, 1),
        # The other way round, theirs relies on ours.
        ({"link": "api -> ours"}, 0),
        # What is inside is in scope, or planned, with what holds it; the
        # line it implies between the two is not a second finding.
        ({"link": "web -> api"}, 1),
        ({"target": "", "inner": "planned"}, 1),
        ({"target": "", "inner": "planned", "on_target": "ASM-1"}, 1),
    ],
)
def test_what_counts(given: dict[str, Any], count: int) -> None:
    assert len(_found(**given)) == count


def _config(tmp_path: Path, written: Any) -> LintConfig:
    path = tmp_path / "c4studio.lint.json"
    path.write_text(json.dumps({"unbacked-dependency": written}), encoding="utf-8")
    return load_config(path)


def test_the_tags_and_badges_are_the_houses_own(tmp_path: Path) -> None:
    written = {"inScope": "Ours", "planned": "Future", "badges": ["DEP-"]}
    config = _config(tmp_path, written)
    tags: dict[str, Any] = {"source": "Ours", "target": "Future"}
    [message] = _found(**tags, on_line="ASM-008", config=config)
    assert "which is Future" in message and "a DEP- badge" in message
    assert _found(**tags, on_line="DEP-1", config=config) == []
    assert _found(config=config) == []
    # What is left out keeps its default.
    assert len(_found(target="Future", config=_config(tmp_path, {"planned": "Future"})))


@pytest.mark.parametrize(
    "written",
    [
        "planned",
        {"tag": "x"},
        {"planned": ""},
        {"badges": "ASM-"},
        {"badges": [1]},
        {"badges": []},
    ],
)
def test_a_configuration_it_cannot_use_is_an_error(
    tmp_path: Path, written: Any
) -> None:
    with pytest.raises(ValueError, match="unbacked-dependency"):
        _config(tmp_path, written)


@pytest.mark.parametrize(
    "sample",
    [
        "structurizr/features/notation/workspace.dsl",
        "calm/features/notation/payments-hub.architecture.json",
    ],
)
def test_the_samples_show_a_backed_one(sample: str) -> None:
    workspace = load_workspace(SAMPLES / sample)
    config = LintConfig(select={"unbacked-dependency"})
    assert lint(workspace, config) == []
    line = next(r for r in workspace.relationships if r.destination_id == "directory")
    del line.properties["c4studio.badges"]
    assert len(lint(workspace, config)) == 1
