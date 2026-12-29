"""CALM timelines, drawn a panel a moment (PP-386)."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import pytest
from click.testing import CliRunner

from c4studio.cli.main import cli
from c4studio.moments import moment_panels
from c4studio.sources import WorkspaceLoadError, load_timeline, load_workspace

SAMPLES = Path(__file__).parents[3] / "samples/calm/finos/calm-architecture"
TIMELINE = SAMPLES / "calm.timeline.json"


def _write(folder: Path, **changes: Any) -> Path:
    """A timeline of two of the sample's architectures, with ``changes``."""
    for name in ("calm-1.json", "calm-4.json"):
        shutil.copy(SAMPLES / name, folder / name)
    moments = [
        {
            "unique-id": f"m{n}",
            "name": f"Moment {n}",
            "details": {"detailed-architecture": f"calm-{n}.json"},
        }
        for n in (1, 4)
    ]
    path = folder / "t.json"
    data = {"moments": moments, **changes}
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_the_sample_has_a_panel_a_moment_with_its_name_and_date() -> None:
    timeline = load_timeline(TIMELINE)
    assert timeline is not None
    assert timeline.title == "CALM Architecture Timeline"
    assert timeline.current == "calm-4"
    panels = moment_panels(timeline)
    assert [panel.heading for panel in panels][:2] == [
        "Initial CALM Architecture",
        "CALM with VSCode Extension (2025-09-30)",
    ]
    assert len(panels) == 5
    assert {panel.view.key for panel in panels} == {"landscape"}


def test_an_architecture_is_not_a_timeline() -> None:
    assert load_timeline(SAMPLES / "calm-1.json") is None
    assert load_timeline(SAMPLES / "c4studio.lint.json") is None


def test_opening_a_timeline_as_a_workspace_says_what_it_is() -> None:
    with pytest.raises(WorkspaceLoadError, match="CALM timeline"):
        load_workspace(TIMELINE)


def test_the_view_comes_from_the_caller_then_the_timeline(tmp_path: Path) -> None:
    metadata = [{"c4studio.timeline.view": "containers-architecture"}]
    timeline = load_timeline(_write(tmp_path, metadata=metadata))
    assert timeline is not None

    def keys(**given: Any) -> list[str]:
        return [panel.view.key for panel in moment_panels(timeline, **given)]

    assert keys() == ["containers-architecture"] * 2
    assert keys(view_key="landscape") == ["landscape"] * 2
    # Only the later one has a deployment.
    assert keys(view_key="deployment") == ["deployment"]
    assert len(keys(only=["m4"])) == 1
    with pytest.raises(WorkspaceLoadError, match="No moment has a view 'nope'"):
        keys(view_key="nope")
    with pytest.raises(WorkspaceLoadError, match="No moment named m9"):
        keys(only=["m9"])


@pytest.mark.parametrize(
    ("changes", "said"),
    [
        ({"moments": []}, "no moments"),
        ({"moments": [{"name": "x"}]}, r"moments\[0\]: a moment needs a unique-id"),
        ({"moments": [{"unique-id": "a"}]}, "names no architecture"),
        ({"current-moment": "gone"}, "there is no moment 'gone'"),
        (
            {
                "moments": [
                    {
                        "unique-id": "a",
                        "details": {"detailed-architecture": "https://x.test/a.json"},
                    }
                ]
            },
            "is not fetched",
        ),
        (
            {
                "moments": [
                    {
                        "unique-id": "a",
                        "details": {"detailed-architecture": "gone.json"},
                    }
                ]
            },
            "file not found",
        ),
    ],
)
def test_a_timeline_that_cannot_be_used_says_why(
    tmp_path: Path, changes: dict[str, Any], said: str
) -> None:
    with pytest.raises(WorkspaceLoadError, match=said):
        load_timeline(_write(tmp_path, **changes))


def test_render_writes_one_drawing_of_the_moments(tmp_path: Path) -> None:
    out = tmp_path / "out"
    args = ["render", str(TIMELINE), "--panels", "calm-1,calm-4", "-o", str(out)]
    result = CliRunner().invoke(cli, [*args, "--view", "containers-architecture"])
    assert result.exit_code == 0, result.output
    svg = (out / "calm.timeline.svg").read_text(encoding="utf-8")
    assert svg.count('<g class="c4-panel"') == 2
    assert "CALM without CalmStudio (2026-11-10)" in svg


def test_a_site_is_of_the_current_moment_with_a_page_of_them_all(
    tmp_path: Path,
) -> None:
    source = _write(tmp_path, **{"current-moment": "m1"})
    out = tmp_path / "site"
    result = CliRunner().invoke(cli, ["publish", str(source), "-o", str(out)])
    assert result.exit_code == 0, result.output
    page = (out / "panels/timeline-moments.html").read_text(encoding="utf-8")
    assert page.count('<div class="diagram"><svg') == 2
    assert "Moment 1</h2>" in page and "Moment 4</h2>" in page
    # The rest of the site is the first architecture, which has no deployment.
    assert not (out / "views/deployment.html").exists()
