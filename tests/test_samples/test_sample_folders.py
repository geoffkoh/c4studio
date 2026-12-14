"""The samples are where many tests look for their inputs.

Several suites parametrize over ``SAMPLES.glob("*.dsl")``. If a path is
wrong, the glob finds nothing, pytest skips the empty parametrization, and
the suite stays green while testing nothing. These checks fail instead.
"""

from __future__ import annotations

from pathlib import Path

SAMPLES = Path(__file__).resolve().parent.parent.parent / "samples"


def test_the_structurizr_samples_are_where_the_suites_look() -> None:
    found = sorted(p.name for p in (SAMPLES / "structurizr").glob("*.dsl"))
    assert len(found) >= 10, found
    assert (SAMPLES / "structurizr" / "hedge_fund" / "workspace.dsl").is_file()
    assert (SAMPLES / "structurizr" / "c4studio" / "workspace.dsl").is_file()


def test_no_workspace_is_left_at_the_top_level() -> None:
    # Every workspace lives in a folder named for its format.
    assert not list(SAMPLES.glob("*.dsl"))
    assert not list(SAMPLES.glob("*.json"))
    assert (SAMPLES / "calm").is_dir()
