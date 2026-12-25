"""Writing a file so that a reader never sees half of it.

The live-reload watcher, another request or an editor may read a file at
any moment, so a write goes to a sibling and is renamed over the target.
"""

from __future__ import annotations

import os
import stat
import threading
from pathlib import Path


def atomic_write(path: Path, content: str) -> None:
    """Write text by renaming a sibling temp file over the target.

    A sibling rather than the system temp directory, so the rename stays
    within one filesystem — which is what makes ``os.replace`` atomic. A
    reader either sees the old file or the new one, never a half-written
    file.

    ``newline=""`` writes the text's line endings verbatim instead of
    translating them, so saving on Windows does not rewrite every line of a
    file it was only meant to touch one line of. The file keeps the
    permissions it had: the rename would otherwise give it a new file's.
    """
    tmp = path.with_name(f".{path.name}.{os.getpid()}.{threading.get_ident()}.tmp")
    try:
        tmp.write_text(content, encoding="utf-8", newline="")
        if path.exists():
            tmp.chmod(stat.S_IMODE(path.stat().st_mode))
        # Exempted from the rule rather than rewritten as `Path.replace`. The two are the
        # same syscall, but this line *is* the atomicity guarantee — the
        # docstring above names it, and so does the test that pins it —
        # and rewriting it for a style rule buys nothing.
        os.replace(tmp, path)  # noqa: PTH105
    finally:
        tmp.unlink(missing_ok=True)
