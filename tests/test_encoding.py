"""The package names its text encoding everywhere (PP-334).

Without an explicit encoding Python uses the locale's, which on Windows
is cp1252: every name with a dash, an arrow or an accent comes out
garbled. The Windows CI job runs the *tests* in UTF-8 mode, because they
read files casually; this check is what keeps that from hiding a call in
the package itself that would garble text for a Windows user.
"""

from __future__ import annotations

import ast
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1] / "src" / "c4studio"


def _keywords(call: ast.Call) -> set[str]:
    return {keyword.arg for keyword in call.keywords if keyword.arg}


def _is_binary_mode(call: ast.Call, position: int) -> bool:
    """Whether the call's mode (positional ``position`` or ``mode=``) is binary."""
    modes = list(call.args[position : position + 1]) + [
        keyword.value for keyword in call.keywords if keyword.arg == "mode"
    ]
    return any(
        isinstance(mode, ast.Constant)
        and isinstance(mode.value, str)
        and "b" in mode.value
        for mode in modes
    )


#: Modules whose ``open`` reads archives, not text, and takes no encoding.
_ARCHIVES = frozenset({"tarfile", "zipfile", "gzip"})


def _unnamed_encodings(path: Path) -> list[str]:
    found = []
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Attribute):
            name = func.attr
            owner = func.value.id if isinstance(func.value, ast.Name) else ""
        elif isinstance(func, ast.Name):
            name, owner = func.id, ""
        else:
            continue
        keywords = _keywords(node)
        if "encoding" in keywords:
            continue
        if name in {"read_text", "write_text"}:
            found.append(f"{path.name}:{node.lineno} {name}")
        elif name == "open" and owner not in _ARCHIVES:
            # `open(path, mode)`, or `path.open(mode)`.
            position = 1 if isinstance(func, ast.Name) else 0
            if not _is_binary_mode(node, position):
                found.append(f"{path.name}:{node.lineno} open")
        elif name == "run":
            text = next((k.value for k in node.keywords if k.arg == "text"), None)
            if isinstance(text, ast.Constant) and text.value is True:
                found.append(f"{path.name}:{node.lineno} subprocess.run(text=True)")
    return found


def test_every_text_read_and_write_names_its_encoding() -> None:
    found = [
        hit
        for path in sorted(PACKAGE.rglob("*.py"))
        for hit in _unnamed_encodings(path)
    ]
    assert found == []


def test_the_check_catches_what_it_should(tmp_path: Path) -> None:
    sample = tmp_path / "sample.py"
    sample.write_text(
        "from pathlib import Path\n"
        "import subprocess\n"
        "Path('a').read_text()\n"
        "Path('a').write_text('x')\n"
        "open('a')\n"
        "open('a', 'rb')\n"
        "subprocess.run(['x'], text=True)\n"
        "Path('a').read_text(encoding='utf-8')\n",
        encoding="utf-8",
    )
    assert [hit.split(" ", 1)[1] for hit in _unnamed_encodings(sample)] == [
        "read_text",
        "write_text",
        "open",
        "subprocess.run(text=True)",
    ]
