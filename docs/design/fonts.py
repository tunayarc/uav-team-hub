"""Make the font files small (DESIGN.md §2, performance budget). A design-time tool,
not part of the app: it needs fontTools and brotli, which the project does not install.

    python -m venv /tmp/fontenv && /tmp/fontenv/bin/pip install fonttools brotli
    /tmp/fontenv/bin/python docs/design/fonts.py SOURCE_DIR static/fonts

SOURCE_DIR holds the full variable woff2 files (Fontsource, latin and latin-ext
subsets). The script limits each to the axis ranges the site uses, then prints the
fallback metrics that tokens.py puts on Arial, so text takes the same space before
and after the web fonts load (no layout shift).
"""

import sys
from pathlib import Path

from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

# The weights and widths site.css uses. Change these when the CSS starts using another.
LIMITS = {
    "archivo": {"wght": (600, 800), "wdth": (88, 125)},
    "atkinson-next": {"wght": (400, 700)},
}
# Where the fallback has to match: the most common setting of each family.
PINS = {
    "archivo": ({"wght": 800, "wdth": 125}, "arialbd.ttf"),
    "atkinson-next": ({"wght": 400}, "arial.ttf"),
}
# English letter frequencies (a-z, then space), as used by Capsize and next/font.
FREQ = dict(
    zip(
        "abcdefghijklmnopqrstuvwxyz ",
        [8.2, 1.5, 2.8, 4.3, 12.7, 2.2, 2.0, 6.1, 7.0, 0.15, 0.77, 4.0, 2.4, 6.7, 7.5, 1.9,
         0.095, 6.0, 6.3, 9.1, 2.8, 0.98, 2.4, 0.15, 2.0, 0.074, 18.0],
        strict=True,
    )
)
WINDOWS_FONTS = Path("C:/Windows/Fonts")


def family_of(path: Path) -> str:
    return "archivo" if path.name.startswith("archivo") else "atkinson-next"


def avg_width(font: TTFont) -> float:
    cmap, hmtx, upm = font.getBestCmap(), font["hmtx"], font["head"].unitsPerEm
    return sum(hmtx[cmap[ord(c)]][0] * f for c, f in FREQ.items()) / sum(FREQ.values()) / upm


def main(source: Path, target: Path) -> None:
    for path in sorted(source.glob("*.woff2")):
        font = TTFont(path)
        axes = {a.axisTag: a.defaultValue for a in font["fvar"].axes}
        limits = {
            tag: instancer.AxisTriple(lo, min(max(axes[tag], lo), hi), hi)
            for tag, (lo, hi) in LIMITS[family_of(path)].items()
        }
        small = instancer.instantiateVariableFont(font, limits, updateFontNames=False)
        small.flavor = "woff2"
        small.save(target / path.name)
        print(f"{path.name}: {path.stat().st_size} -> {(target / path.name).stat().st_size} bytes")
    for family, (pin, fallback) in PINS.items():
        path = next(target.glob(f"{family}-latin-*.woff2"))
        font = instancer.instantiateVariableFont(TTFont(path), pin)
        size = avg_width(font) / avg_width(TTFont(WINDOWS_FONTS / fallback))
        upm, hhea = font["head"].unitsPerEm, font["hhea"]
        print(
            f"{family}: size-adjust {size:.2%}, ascent {hhea.ascent / upm / size:.2%}, "
            f"descent {-hhea.descent / upm / size:.2%}, line gap {hhea.lineGap / upm / size:.2%}"
        )


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
