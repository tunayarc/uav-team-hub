"""The performance budget (DESIGN.md §10), checked on every test run."""

import gzip
import re
from pathlib import Path

from django.conf import settings

STATIC = Path(settings.BASE_DIR) / "static"
CSS = sorted((STATIC / "css").glob("*.css"))
JS = sorted((STATIC / "js").glob("*.js"))
ALLOWED_MOTION = {"transform", "opacity", "display", "overlay"}  # the last two: discrete


def _css() -> str:
    return "\n".join(path.read_text(encoding="utf-8") for path in CSS)


def test_css_and_js_stay_under_100_kb_gzipped():
    total = sum(len(gzip.compress(path.read_bytes(), 9)) for path in [*CSS, *JS])

    assert total < 100 * 1024, f"{total} bytes gzipped"


def test_no_js_framework_or_build_output():
    # site.js on every page, arch.js only on Architecture, log.js only on the log form:
    # all hand-written.
    assert [path.name for path in JS] == ["arch.js", "log.js", "site.js"]
    assert not (Path(settings.BASE_DIR) / "node_modules").exists()


def test_at_most_two_font_families_in_two_subsets_with_swap():
    tokens = (STATIC / "css" / "tokens.css").read_text(encoding="utf-8")
    faces = re.findall(r"@font-face\{([^}]*)\}", tokens)
    web = [face for face in faces if "url(" in face]
    families = {re.search(r'font-family:"([^"]+)"', face)[1] for face in web}
    files = {re.search(r"fonts/([^\"]+)", face)[1] for face in web}

    assert len(families) <= 2
    assert all("font-display:swap" in face for face in web)
    assert all(re.search(r"-(latin|latin-ext)-", name) for name in files)
    assert sum((STATIC / "fonts" / name).stat().st_size for name in files) < 160 * 1024
    # Every web font has a metric-matched fallback, so nothing moves when it loads.
    for family in families:
        assert f'font-family:"{family} fallback"' in tokens


def test_base_preloads_the_latin_fonts(client):
    html = (Path(settings.BASE_DIR) / "templates" / "base.html").read_text(encoding="utf-8")

    assert html.count('rel="preload"') >= 3
    # Turkish letters sit in body text on almost every page: no late swap (CLS 0).
    assert "fonts/atkinson-next-latin-ext-wght.woff2" in html
    assert 'as="font" type="font/woff2" crossorigin' in html


def test_motion_only_on_transform_and_opacity_and_under_200_ms():
    css = _css()
    durations = {"var(--fast)": 120, "var(--base)": 180}
    for value in re.findall(r"(?<![-\w])transition:([^;}]+)", css):
        for part in value.split(","):
            words = part.replace("!important", "").split()
            assert words[0] in ALLOWED_MOTION | {"none"}, part
            for word in words[1:]:
                ms = durations.get(word) or (int(word[:-2]) if word.endswith("ms") else None)
                assert ms is None or ms <= 200, part
    for body in re.findall(r"@keyframes [\w-]+\{(.*?)\}\s*\}", css, flags=re.S):
        properties = set(re.findall(r"([\w-]+):", body))
        assert properties <= {"opacity", "transform"}, properties
    assert "prefers-reduced-motion:reduce" in css


def test_scripts_never_parse_html_into_the_page():
    """M3 security review: the diagram is built from elements and textContent, so a
    label can never become markup."""
    for path in JS:
        code = path.read_text(encoding="utf-8")
        for sink in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval("):
            assert sink not in code, f"{path.name} uses {sink}"


def test_static_files_hold_no_control_characters():
    # A CSS escape written in a Python string once put a NUL into site.css ("\00a0").
    for path in [*CSS, *JS]:
        text = path.read_text(encoding="utf-8")
        bad = {hex(ord(c)) for c in text if ord(c) < 32 and c not in "\t\n\r"}
        assert not bad, f"{path.name}: {bad}"
