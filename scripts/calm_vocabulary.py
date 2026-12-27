"""Write the CALM editor's vocabulary from FINOS's meta-schemas (PP-323).

The Studio's CALM completion offers, for each kind of object, the keys
that release allows, and the values of CALM's enums. Those come from the
meta-schemas the FINOS CALM CLI ships (``dist/calm/release/<n>/meta/``),
read here and written to ``frontend/src/calmVocabulary.json``, which is
committed: the build never needs the CLI, and the vocabulary cannot drift
from the schemas, because ``tests/test_languages/test_calm/test_vocabulary.py`` regenerates it
and compares whenever the CLI is installed.

Usage::

    python scripts/calm_vocabulary.py [path/to/@finos/calm-cli]

Without a path, the CLI is looked for in the global npm folder
(``npm root -g``).
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

OUTPUT = (
    Path(__file__).resolve().parent.parent / "frontend" / "src" / "calmVocabulary.json"
)

#: Each object kind the editor completes keys for: the meta-schema file and
#: the pointer to its definition. ``architecture`` is the document itself.
OBJECTS: dict[str, tuple[str, tuple[str, ...]]] = {
    "architecture": ("core.json", ("properties",)),
    "node": ("core.json", ("defs", "node", "properties")),
    "details": ("core.json", ("defs", "node", "properties", "details", "properties")),
    "relationship": ("core.json", ("defs", "relationship", "properties")),
    "relationship-type": (
        "core.json",
        ("defs", "relationship", "properties", "relationship-type", "properties"),
    ),
    "interacts": ("core.json", ("defs", "interacts-type", "properties")),
    "connects": ("core.json", ("defs", "connects-type", "properties")),
    "deployed-in": ("core.json", ("defs", "deployed-in-type", "properties")),
    "composed-of": ("core.json", ("defs", "composed-of-type", "properties")),
    "decision": ("core.json", ("defs", "decision", "properties")),
    "node-interface": ("interface.json", ("defs", "node-interface", "properties")),
    "interface": ("interface.json", ("defs", "interface-definition", "properties")),
    "flow": ("flow.json", ("defs", "flow", "properties")),
    "transition": ("flow.json", ("defs", "transition", "properties")),
    "control": (
        "control.json",
        ("defs", "controls", "patternProperties", "^[a-zA-Z0-9-]+$", "properties"),
    ),
    "control-detail": ("control.json", ("defs", "control-detail", "properties")),
}

#: The definitions whose ``required`` list is kept, by object kind.
REQUIRED: dict[str, tuple[str, tuple[str, ...]]] = {
    "node": ("core.json", ("defs", "node")),
    "relationship": ("core.json", ("defs", "relationship")),
    "flow": ("flow.json", ("defs", "flow")),
    "transition": ("flow.json", ("defs", "transition")),
    "interface": ("interface.json", ("defs", "interface-definition")),
    "control": (
        "control.json",
        ("defs", "controls", "patternProperties", "^[a-zA-Z0-9-]+$"),
    ),
}

#: The enums offered as values, by the key they are the value of.
ENUMS: dict[str, tuple[str, tuple[str, ...]]] = {
    "node-type": ("core.json", ("defs", "node-type-definition", "anyOf", "0", "enum")),
    "protocol": ("core.json", ("defs", "protocol", "enum")),
    "direction": (
        "flow.json",
        ("defs", "transition", "properties", "direction", "enum"),
    ),
}

#: Keys a schema lists that are not keys a document should have: the 1.0 to
#: 1.3 core schemas put JSON Schema's own ``additionalProperties`` inside
#: ``properties`` by mistake.
NOT_KEYS = frozenset({"additionalProperties"})


def _dig(document: Any, pointer: tuple[str, ...]) -> Any:
    for part in pointer:
        if isinstance(document, list):
            document = document[int(part)]
        elif isinstance(document, dict) and part in document:
            document = document[part]
        else:
            return None
    return document


def vocabulary(cli: Path) -> dict[str, Any]:
    """The vocabulary of every release the CLI ships.

    Args:
        cli: The ``@finos/calm-cli`` package folder.

    Returns:
        ``{"source": …, "releases": {"1.0": {"objects", "required", "enums"}}}``.
    """
    version = json.loads((cli / "package.json").read_text(encoding="utf-8"))["version"]
    root = cli / "dist" / "calm" / "release"
    releases: dict[str, Any] = {}
    for folder in sorted(
        root.iterdir(), key=lambda p: [int(n) for n in p.name.split(".")]
    ):
        meta = folder / "meta"
        if not (meta / "core.json").is_file():
            continue
        files = {
            name: json.loads((meta / name).read_text(encoding="utf-8"))
            for name in ("core.json", "flow.json", "control.json", "interface.json")
        }
        objects: dict[str, list[str]] = {}
        for kind, (name, pointer) in OBJECTS.items():
            properties = _dig(files[name], pointer) or {}
            keys = sorted(k for k in properties if k not in NOT_KEYS)
            if kind == "architecture":
                keys = sorted({*keys, "$schema"})
            objects[kind] = keys
        required: dict[str, list[str]] = {}
        for kind, (name, pointer) in REQUIRED.items():
            required[kind] = list(_dig(files[name], pointer).get("required", []))
        enums: dict[str, list[str]] = {}
        for key, (name, pointer) in ENUMS.items():
            values = _dig(files[name], pointer)
            if values:
                enums[key] = list(values)
        releases[folder.name] = {
            "objects": objects,
            "required": required,
            "enums": enums,
        }
    return {
        "source": f"@finos/calm-cli {version}, dist/calm/release/*/meta",
        "generatedBy": "scripts/calm_vocabulary.py",
        "releases": releases,
    }


def find_cli() -> Path | None:
    """The globally installed ``@finos/calm-cli`` package folder, if any."""
    npm = shutil.which("npm")
    if npm is None:
        return None
    try:
        out = subprocess.run(
            [npm, "root", "-g"], capture_output=True, text=True, check=True, timeout=30
        ).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        return None
    cli = Path(out) / "@finos" / "calm-cli"
    return cli if (cli / "package.json").is_file() else None


def render(data: dict[str, Any]) -> str:
    """The file's text: stable, so a regeneration is a clean diff."""
    return json.dumps(data, indent=2, sort_keys=True) + "\n"


def main(argv: list[str]) -> int:
    """Write ``frontend/src/calmVocabulary.json``."""
    cli = Path(argv[1]) if len(argv) > 1 else find_cli()
    if cli is None:
        print("@finos/calm-cli not found; pass its folder", file=sys.stderr)
        return 1
    OUTPUT.write_text(render(vocabulary(cli)), encoding="utf-8")
    print(f"wrote {OUTPUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
