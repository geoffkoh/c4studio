"""The published site, byte for byte, against a recorded copy (PP-306).

`c4 publish` was restructured into a site model, section kinds and a
layout so that templates can choose the site's shape (plan:
``docs/publish-templates-plan.md``). The ``default`` template must go on
writing exactly what the site was before. This test holds it there.

Diagrams are left out: ``render_view`` is replaced by a stub that writes
down what it was asked for (the view, its box links, the perspective and
whether to draw a title; ``conftest.stub_render_view``), so a change in *what the site asks the
renderer for* still shows, while the drawing itself, which this work does
not touch and which needs Node, does not. That also makes the test fast
and runnable without Node.

The recorded sites are under ``tests/fixtures/publish/golden/``. To
re-record after an intended change to the site, run::

    C4STUDIO_UPDATE_GOLDEN=1 uv run pytest tests/test_publish/test_golden.py

and read the diff before committing it.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from c4studio.sources import load_workspace

ROOT = Path(__file__).parent.parent.parent
GOLDEN = Path(__file__).parent.parent / "fixtures" / "publish" / "golden"

#: name → source. Docs and ADRs (hedge_fund), deployment and perspectives
#: (network_security), groups and the wide DSL (logistics_network), and
#: a CALM architecture, which reaches the site through another reader.
SAMPLES = {
    "hedge_fund": ROOT / "samples/structurizr/complete/hedge-fund/workspace.dsl",
    "network_security": ROOT
    / "samples/structurizr/features/network-security/workspace.dsl",
    "logistics_network": ROOT
    / "samples/structurizr/features/full-dsl-tour/workspace.dsl",
    "calm_fluxnova_platform": ROOT
    / "samples/calm/finos/fluxnova/fluxnova-platform.architecture.json",
}

UPDATE = os.environ.get("C4STUDIO_UPDATE_GOLDEN") == "1"


def _site(out: Path) -> dict[str, str]:
    return {
        path.relative_to(out).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(out.rglob("*"))
        if path.is_file()
    }


@pytest.mark.parametrize("name", sorted(SAMPLES))
def test_the_site_is_what_it_was(
    name: str, tmp_path: Path, stubbed_render: None
) -> None:
    from c4studio.publish import publish

    workspace = load_workspace(SAMPLES[name])
    out = tmp_path / "site"
    written = publish(workspace, out)
    site = _site(out)
    assert sorted(p.relative_to(out).as_posix() for p in written) == sorted(site)

    recorded = GOLDEN / name
    if UPDATE:
        if recorded.exists():
            for old in sorted(recorded.rglob("*"), reverse=True):
                old.unlink() if old.is_file() else old.rmdir()
        for relative, text in site.items():
            target = recorded / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(text, encoding="utf-8")
        return

    assert recorded.is_dir(), f"no recorded site for {name}; see the module docstring"
    expected = _site(recorded)
    assert sorted(site) == sorted(expected), "the site's files changed"
    for relative in expected:
        assert site[relative] == expected[relative], f"{name}/{relative} changed"
