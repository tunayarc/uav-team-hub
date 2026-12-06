"""Write static/css/tokens.css: the site's design tokens (docs/DESIGN.md).

Usage, from the project root:  python docs/design/tokens.py [theme]   (default: hub)

A theme sets the surfaces, the brand colour, the typefaces and the shape. The
meaning colours (Arcadia layers, subteams, statuses) are solved for the theme's
surfaces by palette.py, which refuses any colour under 4.5:1. Switching the
site's base (for example to the Mission report direction) means running this
with another theme: pages use only the tokens, never raw values.
"""

import re
import sys
from dataclasses import dataclass
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from palette import INK_ON_FILL, TEXT_MIN, Direction, Mode, Swatch, contrast, report, solve  # noqa: E402

EDGE_MIN = 3.0  # WCAG 1.4.11: boundaries of controls against what is around them
ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "static" / "css" / "tokens.css"
FAVICON = ROOT / "static" / "img" / "favicon.svg"
ICONS = ROOT / "templates" / "_icons.html"  # the logo mark's path lives here, once

LATIN = "U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD"
LATIN_EXT = "U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+0304,U+0308,U+0329,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF"

# family name: (file stem with {s} for the subset, weight range, width range). The
# files are limited to these ranges by docs/design/fonts.py (performance budget).
FONT_FILES = {
    "Archivo": ("archivo-{s}-standard.woff2", "600 800", "88% 125%"),
    "Atkinson Hyperlegible Next": ("atkinson-next-{s}-wght.woff2", "400 700", "100%"),
}
# Arial set to take the same space as each family before it loads, so nothing moves
# when it arrives (no layout shift). Printed by docs/design/fonts.py:
# (local font, size-adjust, ascent-override, descent-override, line-gap-override)
FALLBACKS = {
    "Archivo": ('local("Arial Bold"),local("Arial-BoldMT"),local("Arial")', "128.95%", "68.09%", "16.29%", "0%"),
    "Atkinson Hyperlegible Next": ('local("Arial"),local("ArialMT")', "99.97%", "98.43%", "31.61%", "0%"),
}


@dataclass
class Theme:
    direction: Direction
    font_display: str  # headings, countdowns, big numbers
    font_text: str  # everything else
    display_stretch: str  # width of display type (Archivo's wdth axis)
    tight_stretch: str  # condensed setting for the title block and dense labels
    radius: str  # controls: buttons, inputs, menu items
    radius_lg: str  # cards, panels, menus, the timeline's open item
    radius_sm: str = "8px"  # small marks: layer tags, kbd, tooltips


THEMES = {
    # The combination chosen in December 2026: Mission report's countdowns and
    # phase bar, Flight deck's rail, Drawing set's title block.
    "hub": Theme(
        direction=Direction(
            key="hub",
            brand=Swatch("brand", "Brand · flight-director magenta", "brand", 342, 0.21, 0.74),
            light=Mode(
                bg="#f4f5f7", raised="#ffffff", ink="#10141a", muted="#525c68", line="#dde1e7",
                edge="#838b94",
            ),
            dark=Mode(
                bg="#0e1116", raised="#161a21", ink="#e6ebf1", muted="#97a2b0", line="#262d37",
                edge="#646d7a",
            ),
        ),
        font_display='"Archivo", system-ui, sans-serif',
        font_text='"Atkinson Hyperlegible Next", system-ui, sans-serif',
        display_stretch="125%",
        tight_stretch="88%",
        radius="12px",
        radius_lg="16px",
        radius_sm="6px",
    ),
    # Mission report as the base: one family, report-ink brand, quieter surfaces.
    "mission-report": Theme(
        direction=Direction(
            key="mission-report",
            brand=Swatch("brand", "Brand · report ink", "brand", 262, 0.055, 0.82, targets=(10.5, 12)),
            light=Mode(bg="#fcfcfd", raised="#f2f3f5", ink="#0e1014", muted="#575d68", line="#e2e4e8"),
            dark=Mode(bg="#101216", raised="#181b20", ink="#f0f1f3", muted="#9ca2ad", line="#272b32"),
        ),
        font_display='"Archivo", system-ui, sans-serif',
        font_text='"Archivo", system-ui, sans-serif',
        display_stretch="125%",
        tight_stretch="90%",
        radius="999px",
        radius_lg="6px",
    ),
}


def font_faces(theme: Theme) -> list[str]:
    families = dict.fromkeys(
        f.split(",")[0].strip().strip('"') for f in (theme.font_display, theme.font_text)
    )
    out = []
    for family in families:
        stem, weight, stretch = FONT_FILES[family]
        for subset, rng in (("latin-ext", LATIN_EXT), ("latin", LATIN)):
            out.append(
                f'@font-face{{font-family:"{family}";font-style:normal;font-weight:{weight};'
                f"font-stretch:{stretch};font-display:swap;"
                f'src:url("../fonts/{stem.format(s=subset)}") format("woff2");unicode-range:{rng}}}'
            )
        local, size, ascent, descent, gap = FALLBACKS[family]
        out.append(
            f'@font-face{{font-family:"{family} fallback";src:{local};size-adjust:{size};'
            f"ascent-override:{ascent};descent-override:{descent};line-gap-override:{gap}}}"
        )
    return out


def with_fallback(stack: str) -> str:
    """'"Archivo", system-ui, sans-serif' -> '"Archivo", "Archivo fallback", system-ui, ...'."""
    first, _, rest = stack.partition(",")
    return f'{first}, "{first.strip().strip(chr(34))} fallback",{rest}'



def build(name: str) -> str:
    theme = THEMES[name]
    d = solve(theme.direction)
    result = report(d)
    on_brand = {"light": d.light.raised, "dark": d.dark.bg}
    for mode in ("light", "dark"):
        ratio = contrast(d.solved["brand"][mode], on_brand[mode])
        if ratio < TEXT_MIN:
            result["failures"].append(f"{mode} button text on brand {ratio:.2f}")
    edge = {}
    for mode in ("light", "dark"):
        m = getattr(d, mode)
        edge[mode] = m.edge or m.muted  # a theme without its own edge uses muted
        for surface in ("bg", "raised"):
            ratio = contrast(edge[mode], getattr(m, surface))
            if ratio < EDGE_MIN:
                result["failures"].append(f"{mode} field edge on {surface} {ratio:.2f}")
    if result["failures"]:
        raise SystemExit("Contrast failures:\n" + "\n".join(result["failures"]))

    def ld(light, dark):
        return f"light-dark({light},{dark})"

    lines = [
        f"/* Generated by docs/design/tokens.py (theme: {name}). Do not edit by hand:",
        "   change the theme there and run it again. See docs/DESIGN.md. */",
        *font_faces(theme),
        ":root{",
        "color-scheme:light dark;",
        f"--font-display:{with_fallback(theme.font_display)};",
        f"--font-text:{with_fallback(theme.font_text)};",
        f"--display-stretch:{theme.display_stretch};",
        f"--tight-stretch:{theme.tight_stretch};",
        f"--radius:{theme.radius};",
        f"--radius-lg:{theme.radius_lg};",
        f"--radius-sm:{theme.radius_sm};",
        "--radius-pill:999px;",
        # type scale (px): a classic 1.2-ish ladder with a wide jump for display sizes
        "--step--1:13px;--step-0:15px;--step-1:16.5px;--step-2:19px;--step-3:24px;",
        "--step-4:32px;--step-5:clamp(34px,4.2vw,56px);",
        "--space-1:4px;--space-2:8px;--space-3:12px;--space-4:16px;--space-5:24px;",
        "--space-6:32px;--space-7:48px;--space-8:64px;",
        "--rail:232px;--rail-collapsed:68px;--measure:72ch;--page-max:1320px;",
        "--fast:120ms;--base:180ms;--ease:cubic-bezier(.2,.7,.2,1);",
    ]
    for token in ("bg", "raised", "ink", "muted", "line"):
        lines.append(f"--{token}:{ld(getattr(d.light, token), getattr(d.dark, token))};")
    lines.append(f"--edge:{ld(edge['light'], edge['dark'])};")
    lines.append(f"--on-brand:{ld(on_brand['light'], on_brand['dark'])};")
    for sw in d.swatches:
        s = d.solved[sw.key]
        lines.append(f"--{sw.key}:{ld(s['light'], s['dark'])};--{sw.key}-fill:{s['fill']};")
    lines.append(f"--on-fill:{INK_ON_FILL};")
    lines.append("}")
    lines.append(":root[data-theme=light]{color-scheme:light}")
    lines.append(":root[data-theme=dark]{color-scheme:dark}")
    closest = ", ".join(f"{k} {v[0]:.3f} ({v[1]} / {v[2]})" for k, v in result["closest"].items())
    lines.append(f"/* Closest colours from different families (OKLab): {closest} */")
    return "\n".join(lines) + "\n"


def favicon(name: str) -> str:
    """The logo mark in the brand colour, light or dark with the browser's scheme.

    The mark's path is read from the icon sprite, so the favicon never drifts
    from the logo, and the colour from the theme, so a palette change stays a
    tokens-only change."""
    brand = solve(THEMES[name].direction).solved["brand"]
    sprite = ICONS.read_text(encoding="utf-8")
    symbol = re.search(r'<symbol id="i-mark" viewBox="([^"]+)">(.*?)</symbol>', sprite, re.S)
    if not symbol:
        raise SystemExit(f"no i-mark symbol in {ICONS.relative_to(ROOT)}")
    view_box, body = symbol.groups()
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view_box}">'
        f"<!-- Generated by docs/design/tokens.py (theme: {name}). Do not edit by hand. -->"
        f"<style>svg{{color:{brand['light']}}}"
        f"@media (prefers-color-scheme:dark){{svg{{color:{brand['dark']}}}}}</style>"
        f"{body}</svg>\n"
    )


def main() -> int:
    name = sys.argv[1] if len(sys.argv) > 1 else "hub"
    OUT.write_text(build(name), encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)} (theme {name})")
    FAVICON.parent.mkdir(parents=True, exist_ok=True)
    FAVICON.write_text(favicon(name), encoding="utf-8")
    print(f"wrote {FAVICON.relative_to(ROOT)} (theme {name})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
