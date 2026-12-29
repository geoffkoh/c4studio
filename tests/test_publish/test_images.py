"""Images shown by a site's prose are copied into it (PP-419)."""

from __future__ import annotations

from pathlib import Path

import pytest

from c4studio.publish import publish
from c4studio.publish.images import SiteImages
from c4studio.sources import load_workspace

PNG = b"\x89PNG not really"


def _write(path: Path, data: str | bytes) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data.encode() if isinstance(data, str) else data)
    return path


@pytest.fixture()
def project(tmp_path: Path) -> Path:
    folder = tmp_path / "project"
    _write(tmp_path / "secret.png", PNG)
    _write(folder / "docs/img/a b.png", PNG + b"1")
    _write(folder / "shared/A B.png", PNG + b"2")
    _write(folder / "docs/notes.txt", "x")
    _write(
        folder / "docs/01.md",
        "# One\n\n![A](img/a%20b.png) ![same](./img/a%20b.png)\n\n"
        "![B](../shared/A%20B.png)\n\n![web](https://example.com/x.png)\n\n"
        "![gone](gone.png) ![txt](notes.txt) ![out](../../secret.png)\n\n"
        "`![code](img/code.png)`\n",
    )
    _write(folder / "adrs/0001-x.md", "# 1. X\n\n![A](../docs/img/a%20b.png)\n")
    _write(
        folder / "w.dsl",
        'workspace {\n!docs docs\n!adrs adrs\nmodel {\ns = softwareSystem "S"\n}\n'
        "views {\nsystemLandscape L {\ninclude *\n}\n}\n}\n",
    )
    return folder


@pytest.mark.parametrize("clean", [False, True])
@pytest.mark.usefixtures("stubbed_render")
def test_local_images_are_copied_and_pointed_at(
    project: Path, tmp_path: Path, clean: bool
) -> None:
    out = tmp_path / "site"
    out.mkdir()
    warnings: list[str] = []
    written = publish(
        load_workspace(project / "w.dsl"),
        out,
        source_dir=project,
        warn=warnings.append,
        clean=clean,
    )
    page = (out / "docs/01-one.html").read_text(encoding="utf-8")
    assert page.count('src="../images/a-b.png"') == 2
    assert 'src="../images/A-B-2.png"' in page
    assert 'src="https://example.com/x.png"' in page
    decision = (out / "decisions/1.html").read_text(encoding="utf-8")
    assert 'src="../images/a-b.png"' in decision

    images = sorted(p.name for p in (out / "images").iterdir())
    assert images == ["A-B-2.png", "a-b.png"]
    assert (out / "images/a-b.png").read_bytes() == PNG + b"1"
    assert out / "images/a-b.png" in written

    # Said once each, and nothing outside the project was read.
    assert [w.split(" in ")[0] + w[w.rindex(":") :] for w in warnings] == [
        "image 'gone.png': not found",
        "image 'notes.txt': not an image",
        "image '../../secret.png': outside the workspace's folder, so not copied",
    ]


def test_prose_from_no_file_is_left_alone() -> None:
    images = SiteImages()
    body = '<img src="a.png" alt="">'
    assert images.place(body, "", None, "docs/x.html") == body
    assert not images.copies and not images.problems
