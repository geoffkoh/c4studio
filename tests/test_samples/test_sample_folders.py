"""The samples are where many tests look for their inputs.

Several suites parametrize over ``SAMPLES.rglob("workspace.dsl")``. If a path
is wrong, the glob finds nothing, pytest skips the empty parametrization, and
the suite stays green while testing nothing. These checks fail instead.
"""

from __future__ import annotations

from pathlib import Path

SAMPLES = Path(__file__).resolve().parent.parent.parent / "samples"

#: What a sample is for, which is the folder it is in (PP-391).
PURPOSES = {"start-here", "features", "complete", "rendering-checks"}


def test_every_structurizr_sample_is_a_folder_under_its_purpose() -> None:
    root = SAMPLES / "structurizr"
    assert {p.name for p in root.iterdir() if p.is_dir()} == PURPOSES
    folders = [p for p in root.glob("*/*") if p.is_dir()]
    assert len(folders) >= 14
    for folder in folders:
        assert (folder / "workspace.dsl").is_file(), folder


def test_no_workspace_is_left_outside_a_sample() -> None:
    # Every workspace lives in a folder named for its language, but for the
    # notation (PP-415) and the tutorials' shop (PP-422), each one folder
    # with both.
    assert not list(SAMPLES.glob("*.dsl"))
    assert not list(SAMPLES.glob("*.json"))
    assert not list((SAMPLES / "structurizr").glob("*.dsl"))
    assert (SAMPLES / "calm" / "finos").is_dir()
    assert {p.name for p in SAMPLES.iterdir() if p.is_dir()} == {
        "structurizr",
        "calm",
        "notation",
        "online-shop",
    }
