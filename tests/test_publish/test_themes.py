"""Theme packs and the Inter font (PP-315).

A theme restyles a published site without changing what it holds, and is
copied into it with the fonts it names, so the site still reaches nothing
outside its folder. These hold the loader, the self-containment check on
a theme's CSS, the order a theme is chosen in, what a themed site
carries, and the vendored font.
"""

from __future__ import annotations

import importlib.util
import re
import sys
from pathlib import Path
from types import ModuleType

import pytest
from click.testing import CliRunner

from c4studio.cli.main import cli
from c4studio.languages.structurizr.dsl import parse_dsl
from c4studio.publish import publish
from c4studio.publish.layouts import THEME_BRIDGE
from c4studio.publish.template import load_template
from c4studio.publish.theme import (
    THEME_PROPERTY,
    bundled_theme_names,
    check_css,
    copy_theme,
    load_bundled_theme,
    load_theme,
    resolve_theme,
)
from c4studio.publish.yamlfile import TemplateError

ROOT = Path(__file__).resolve().parent.parent.parent
FONTS = ROOT / "src" / "c4studio" / "publish" / "fonts" / "inter"

DSL = """
workspace "Shop" {
    model {
        u = person "Customer"
        s = softwareSystem "Shop"
        u -> s "Buys from"
    }
    views {
        systemContext s "Context" {
            include *
        }
    }
}
"""


def _theme(folder: Path, css: str = ":root { --c4-accent: #123456; }") -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "theme.yaml").write_text(
        "name: House\ndescription: Ours.\nmode: light\n", encoding="utf-8"
    )
    (folder / "theme.css").write_text(css, encoding="utf-8")
    return folder


# --- bundled themes -----------------------------------------------------------------


def test_three_themes_come_with_c4studio() -> None:
    assert bundled_theme_names() == ["corporate", "midnight", "slate"]
    modes = {name: load_bundled_theme(name).mode for name in bundled_theme_names()}
    assert modes == {"corporate": "light", "midnight": "dark", "slate": "light"}
    for name in bundled_theme_names():
        theme = load_bundled_theme(name)
        assert theme.fonts == ("inter",)
        assert theme.description
        assert "--c4-accent" in theme.css
        assert all(f"--c4-cap-{n}:" in theme.css for n in range(1, 9))


def test_an_unknown_theme_names_the_bundled_ones() -> None:
    with pytest.raises(TemplateError, match="bundled: corporate, midnight, slate"):
        load_bundled_theme("neon")


# --- theme.yaml ----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("yaml", "problem"),
    [
        ("name: X\ncolour: red\n", "colour"),
        ("name: X\nmode: dusk\n", 'unknown mode "dusk"'),
        ("name: X\nfonts: [comic-sans]\n", 'no font named "comic-sans"'),
        ("description: no name\n", "name"),
    ],
)
def test_theme_yaml_mistakes_stop_the_run(
    tmp_path: Path, yaml: str, problem: str
) -> None:
    folder = _theme(tmp_path / "t")
    (folder / "theme.yaml").write_text(yaml, encoding="utf-8")
    with pytest.raises(TemplateError, match=re.escape(problem)):
        load_theme(folder)


def test_a_theme_needs_its_stylesheet(tmp_path: Path) -> None:
    folder = _theme(tmp_path / "t")
    (folder / "theme.css").unlink()
    with pytest.raises(TemplateError, match="no theme.css"):
        load_theme(folder)


# --- staying inside the folder ----------------------------------------------------


@pytest.mark.parametrize(
    "css",
    [
        "@import 'other.css';",
        "@IMPORT url(other.css);",
        ".a { background: url(https://cdn.example.com/x.png); }",
        ".a { background: url('//cdn.example.com/x.png'); }",
        ".a { background: url(/etc/logo.png); }",
        ".a { background: url(../outside.png); }",
        ".a { background: \\75 rl(https://cdn.example.com/x.png); }",
        ".a { background: u\\rl(https://cdn.example.com/x.png); }",
        '.a { background: image-set("https://cdn.example.com/x.png" 1x); }',
        "@font-face { font-family: X; src: url(http://fonts.example.com/x.woff2); }",
        ".a { background: url(missing.png); }",
    ],
)
def test_css_that_reaches_outside_the_folder_is_refused(css: str) -> None:
    with pytest.raises(TemplateError, match="theme.css"):
        check_css(css, {"logo.svg"}, "t/theme.css")


@pytest.mark.parametrize(
    "css",
    [
        ".a { background: url(logo.svg); }",
        ".a { background: url('logo.svg#mark'); }",
        ".a { background: url(data:image/png;base64,AAAA); }",
        '.a::before { content: "Note: read this"; }',
        '.q::before { content: "\\201C"; }',
        "/* see https://example.com for the palette */ :root { --c4-accent: red; }",
    ],
)
def test_css_that_stays_inside_the_folder_is_fine(css: str) -> None:
    check_css(css, {"logo.svg"}, "t/theme.css")


def test_a_theme_folder_is_checked_when_loaded(tmp_path: Path) -> None:
    folder = _theme(
        tmp_path / "t", ".logo { background: url(https://x.example/l.png); }"
    )
    with pytest.raises(TemplateError, match="reaches outside"):
        load_theme(folder)


# --- choosing one --------------------------------------------------------------------


def test_the_flag_wins_then_the_property_then_the_template(tmp_path: Path) -> None:
    workspace = parse_dsl(DSL)
    assert resolve_theme(None, workspace, None, tmp_path) is None
    assert resolve_theme(None, workspace, "slate", tmp_path).name == "Slate"  # type: ignore[union-attr]
    workspace.properties[THEME_PROPERTY] = "midnight"
    assert resolve_theme(None, workspace, "slate", tmp_path).name == "Midnight"  # type: ignore[union-attr]
    assert resolve_theme("corporate", workspace, "slate", tmp_path).name == "Corporate"  # type: ignore[union-attr]


def test_a_folder_is_relative_to_the_workspace(tmp_path: Path) -> None:
    _theme(tmp_path / "themes" / "house")
    theme = resolve_theme("themes/house", parse_dsl(DSL), None, tmp_path)
    assert theme is not None and theme.name == "House"
    with pytest.raises(TemplateError, match="no theme folder at"):
        resolve_theme("themes/none", parse_dsl(DSL), None, tmp_path)
    with pytest.raises(TemplateError, match='--theme: no theme named "neon"'):
        resolve_theme("neon", parse_dsl(DSL), None, tmp_path)


def test_a_template_can_name_its_theme(tmp_path: Path) -> None:
    folder = tmp_path / "template"
    folder.mkdir()
    (folder / "template.yaml").write_text(
        "name: T\ntheme: slate\nsections:\n  - title: Views\n    kind: views\n",
        encoding="utf-8",
    )
    assert load_template(folder).theme == "slate"


# --- a themed site --------------------------------------------------------------------


@pytest.fixture()
def themed(tmp_path: Path, stubbed_render: None) -> Path:
    out = tmp_path / "site"
    publish(parse_dsl(DSL), out, theme="midnight")
    return out


def test_every_page_loads_the_fonts_then_the_theme_last(themed: Path) -> None:
    for page in themed.rglob("*.html"):
        text = page.read_text(encoding="utf-8")
        if "http-equiv" in text:
            continue  # the redirect to the first page
        root = "../" * (len(page.relative_to(themed).parts) - 1)
        assert (
            f'<link rel="stylesheet" href="{root}site.css">\n'
            f'<link rel="stylesheet" href="{root}assets/fonts/inter/fonts.css">\n'
            f'<link rel="stylesheet" href="{root}assets/theme/theme.css">\n'
            '<meta name="color-scheme" content="dark">\n</head>'
        ) in text, page


def test_the_theme_and_its_font_are_copied_with_the_licence(themed: Path) -> None:
    css = (themed / "assets" / "theme" / "theme.css").read_text(encoding="utf-8")
    # The bridge first, so the theme's own rules win.
    assert css.index(THEME_BRIDGE) < css.index(load_bundled_theme("midnight").css)
    inter = themed / "assets" / "fonts" / "inter"
    assert sorted(p.name for p in inter.iterdir()) == [
        "LICENSE",
        "fonts.css",
        "inter-latin-ext-wght-normal.woff2",
        "inter-latin-wght-normal.woff2",
    ]
    assert "SIL OPEN FONT LICENSE Version 1.1" in (inter / "LICENSE").read_text(
        encoding="utf-8"
    )


def test_a_light_theme_says_nothing_about_colour_scheme(
    tmp_path: Path, stubbed_render: None
) -> None:
    out = tmp_path / "site"
    publish(parse_dsl(DSL), out, theme="corporate")
    assert 'name="color-scheme"' not in (out / "index.html").read_text(encoding="utf-8")


def test_a_theme_s_own_files_go_beside_it(tmp_path: Path, stubbed_render: None) -> None:
    folder = tmp_path / "house"
    (folder / "img").mkdir(parents=True)
    (folder / "img" / "logo.svg").write_text("<svg/>", encoding="utf-8")
    _theme(folder, ".site-title::before { content: url(img/logo.svg); }")
    out = tmp_path / "site"
    publish(parse_dsl(DSL), out, theme=load_theme(folder))
    assert (out / "assets" / "theme" / "img" / "logo.svg").is_file()
    assert not (out / "assets" / "theme" / "theme.yaml").exists()


def test_without_a_theme_the_site_carries_none(
    tmp_path: Path, stubbed_render: None
) -> None:
    out = tmp_path / "site"
    publish(parse_dsl(DSL), out)
    assert not (out / "assets").exists()
    assert "theme.css" not in (out / "index.html").read_text(encoding="utf-8")


def test_a_themed_interactive_site_reaches_nothing_outside_its_folder(
    tmp_path: Path, stubbed_render: None
) -> None:
    template = tmp_path / "t"
    template.mkdir()
    (template / "template.yaml").write_text(
        "name: T\ninteractive: true\ntheme: corporate\nsections:\n"
        "  - title: Overview\n    kind: overview\n  - title: Views\n    kind: views\n"
        "  - title: Elements\n    kind: catalogue\n",
        encoding="utf-8",
    )
    out = tmp_path / "site"
    publish(parse_dsl(DSL), out, template=load_template(template))
    site = out.resolve()
    for page in out.rglob("*.html"):
        for ref in re.findall(
            r'<(?:script|link)\b[^>]*(?:src|href)="([^"]+)"',
            page.read_text(encoding="utf-8"),
        ):
            assert (page.parent / ref).resolve().is_relative_to(site), (page, ref)
            assert (page.parent / ref).resolve().is_file(), (page, ref)
    for sheet in out.rglob("*.css"):
        for ref in re.findall(
            r"url\(\s*['\"]?([^'\")]+)", sheet.read_text(encoding="utf-8")
        ):
            if ref.startswith("data:"):
                continue
            target = (sheet.parent / ref).resolve()
            assert target.is_relative_to(site) and target.is_file(), (sheet, ref)


# --- copying one ------------------------------------------------------------------------


def test_a_copied_theme_loads_and_copying_overwrites_nothing(tmp_path: Path) -> None:
    written = copy_theme("slate", tmp_path / "mine")
    assert {p.name for p in written} == {"theme.yaml", "theme.css"}
    assert load_theme(tmp_path / "mine").name == "Slate"
    with pytest.raises(TemplateError, match="not empty"):
        copy_theme("slate", tmp_path / "mine")


def test_the_command_line_lists_copies_and_uses_themes(tmp_path: Path) -> None:
    runner = CliRunner()
    listed = runner.invoke(cli, ["publish", "--list-themes"])
    assert listed.exit_code == 0
    assert listed.output.splitlines()[0].startswith("corporate\tlight\t")
    copied = runner.invoke(
        cli, ["publish", "--copy-theme", "midnight", str(tmp_path / "m")]
    )
    assert copied.exit_code == 0, copied.output
    assert (tmp_path / "m" / "theme.css").is_file()
    workspace = tmp_path / "w.dsl"
    workspace.write_text(DSL, encoding="utf-8")
    refused = runner.invoke(cli, ["publish", str(workspace), "--theme", "neon"])
    assert refused.exit_code != 0
    assert 'no theme named "neon"' in refused.output


# --- the vendored font -------------------------------------------------------------------


def _vendor_script() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "vendor_inter", ROOT / "scripts" / "vendor_inter.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules["vendor_inter"] = module
    spec.loader.exec_module(module)
    return module


def test_the_vendored_font_is_what_it_says() -> None:
    for name in ("inter-latin-wght-normal.woff2", "inter-latin-ext-wght-normal.woff2"):
        assert (FONTS / name).read_bytes()[:4] == b"wOF2"
    css = (FONTS / "fonts.css").read_text(encoding="utf-8")
    assert sorted(re.findall(r"url\(([^)]+)\)", css)) == [
        "inter-latin-ext-wght-normal.woff2",
        "inter-latin-wght-normal.woff2",
    ]
    assert css.count("unicode-range:") == 2
    assert "@fontsource-variable/inter` 5.3.2" in (FONTS / "README.md").read_text(
        encoding="utf-8"
    )
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert (
        "OFL-1.1" in pyproject
        and "src/c4studio/publish/fonts/inter/LICENSE" in pyproject
    )


def test_the_vendor_script_refuses_a_tarball_it_was_not_promised() -> None:
    vendor = _vendor_script()
    vendor.check_integrity(
        b"abc",
        "sha512-3a81oZNherrMQXNJriBBMRLm+k6JqX6iCp7u5ktV05ohkpkqJ0/BqDa6PCOj/uu9RU1EI2Q86A4qmslPpUyknw==",
    )
    with pytest.raises(vendor.VendorError, match="integrity"):
        vendor.check_integrity(
            b"abd",
            "sha512-3a81oZNherrMQXNJriBBMRLm+k6JqX6iCp7u5ktV05ohkpkqJ0/BqDa6PCOj/uu9RU1EI2Q86A4qmslPpUyknw==",
        )
    with pytest.raises(vendor.VendorError, match="sha512"):
        vendor.check_integrity(b"abc", "sha1-xyz")
