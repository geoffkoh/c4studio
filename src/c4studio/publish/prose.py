"""What a site's prose points at: images (PP-419) and other files (PP-420).

Documentation, decisions and records are Markdown read from files, and
show an image by its path from there. A published site is another folder,
so each such image is copied to ``images/`` in it and the page points at
the copy. A link to another Markdown file goes to the page made of it. A
web address is left as written.

Only image files inside the workspace's folder or the prose's own are
copied: what a cloned repository shows must not reach the rest of the
machine it is published on.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass, field
from pathlib import Path, PurePosixPath
from urllib.parse import unquote, urlsplit

from c4studio.icons.library import IMAGE_SUFFIXES

#: An image as ``markdown.render`` writes it; text in a page is escaped, so
#: nothing else looks like one.
_IMAGE = re.compile(r'<img src="([^"]*)"')
_LINK = re.compile(r'<a href="([^"]*)"')

_MARKDOWN = (".md", ".markdown")


@dataclass
class SiteFiles:
    """The files one site's prose points at.

    Attributes:
        copies: Each image's file, and where it goes in the site.
        pages: The page made of each Markdown file.
        problems: What was wrong with the ones that lead nowhere, once each.
    """

    copies: dict[Path, str] = field(default_factory=dict)
    pages: dict[Path, str] = field(default_factory=dict)
    problems: list[str] = field(default_factory=list)

    def place(
        self, body: str, folder: str, source_dir: Path | None, current: str
    ) -> str:
        """``body``, HTML for the page ``current``, with the images it shows
        from ``folder`` pointing at their copies, and its links to Markdown
        files at their pages."""
        if not folder:
            return body

        up = "../" * current.count("/")

        def point(found: re.Match[str]) -> str:
            written = html.unescape(found.group(1))
            target = self._copy(written, Path(folder), source_dir)
            if target is None:
                return found.group(0)
            return f'<img style="max-width:100%" src="{html.escape(up + target)}"'

        def follow(found: re.Match[str]) -> str:
            page = self._page(html.unescape(found.group(1)), Path(folder))
            if page is None:
                return found.group(0)
            return f'<a href="{html.escape(up + page)}"'

        return _LINK.sub(follow, _IMAGE.sub(point, body))

    def add_page(self, folder: str, filename: str, page: str) -> None:
        """Say that ``page`` is made of a file, when it is made of one."""
        if folder and filename:
            self.pages.setdefault((Path(folder) / filename).resolve(), page)

    def _page(self, written: str, folder: Path) -> str | None:
        """The page a link goes to, or ``None`` for one that is not to a
        Markdown file with a page."""
        address = urlsplit(written)
        path = unquote(address.path)
        if address.scheme or address.netloc or not path.lower().endswith(_MARKDOWN):
            return None
        page = self.pages.get((folder / path).resolve())
        if page is None:
            self._problem(f"link {written!r} in {folder}: no page is made of it")
        return page

    def _problem(self, message: str) -> None:
        if message not in self.problems:
            self.problems.append(message)

    def _copy(self, written: str, folder: Path, source_dir: Path | None) -> str | None:
        """Where the image ``written`` goes in the site, or ``None`` for one
        that is not a file to copy."""
        address = urlsplit(written)
        if address.scheme or address.netloc:
            return None
        path = (folder / unquote(address.path)).resolve()
        allowed = [folder.resolve(), (source_dir or Path.cwd()).resolve()]
        if path.suffix.lower() not in IMAGE_SUFFIXES:
            problem = "not an image"
        elif not any(path.is_relative_to(top) for top in allowed):
            problem = "outside the workspace's folder, so not copied"
        elif not path.is_file():
            problem = "not found"
        else:
            if path not in self.copies:
                self.copies[path] = self._name(path)
            return self.copies[path]
        self._problem(f"image {written!r} in {folder}: {problem}")
        return None

    def _name(self, path: Path) -> str:
        """A name in ``images/`` no other image has, letter case aside."""
        stem = re.sub(r"[^A-Za-z0-9._-]+", "-", path.stem).strip("-.") or "image"
        taken = {PurePosixPath(name).name.lower() for name in self.copies.values()}
        name, n = f"{stem}{path.suffix.lower()}", 2
        while name.lower() in taken:
            name, n = f"{stem}-{n}{path.suffix.lower()}", n + 1
        return f"images/{name}"
