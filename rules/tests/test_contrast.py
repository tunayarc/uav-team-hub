"""The banner's tinted row keeps WCAG AA contrast in both themes: the wash is read from
site.css and the colours from the generated tokens."""

import re

import pytest
from django.conf import settings

TOKENS = (settings.BASE_DIR / "static/css/tokens.css").read_text(encoding="utf-8")
SITE = (settings.BASE_DIR / "static/css/site.css").read_text(encoding="utf-8")


def token(name: str, mode: int) -> list[float]:
    """Linear sRGB."""
    found = re.search(rf"--{name}:light-dark\((#\w{{6}}),(#\w{{6}})\)", TOKENS).group(mode + 1)
    values = (int(found[i : i + 2], 16) / 255 for i in (1, 3, 5))
    return [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in values]


def mix(one, other, share: float) -> list[float]:
    """`color-mix(in oklab, ...)`, back in linear sRGB."""

    def to_lab(rgb):
        r, g, b = rgb
        cone = (
            (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1 / 3),
            (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1 / 3),
            (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1 / 3),
        )
        rows = (
            (0.2104542553, 0.7936177850, -0.0040720468),
            (1.9779984951, -2.4285922050, 0.4505937099),
            (0.0259040371, 0.7827717662, -0.8086757660),
        )
        return [sum(k * c for k, c in zip(row, cone, strict=True)) for row in rows]

    lab = [a * share + b * (1 - share) for a, b in zip(to_lab(one), to_lab(other), strict=True)]
    light, a, b = lab
    cone = (
        (light + 0.3963377774 * a + 0.2158037573 * b) ** 3,
        (light - 0.1055613458 * a - 0.0638541728 * b) ** 3,
        (light - 0.0894841775 * a - 1.2914855480 * b) ** 3,
    )
    rows = (
        (4.0767416621, -3.3077115913, 0.2309699292),
        (-1.2684380046, 2.6097574011, -0.3413193965),
        (-0.0041960863, -0.7034186147, 1.7076147010),
    )
    return [sum(k * c for k, c in zip(row, cone, strict=True)) for row in rows]


def contrast(one, other) -> float:
    def luminance(rgb):
        return 0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]

    high, low = sorted((luminance(one), luminance(other)), reverse=True)
    return (high + 0.05) / (low + 0.05)


@pytest.mark.parametrize("mode", [0, 1], ids=["light", "dark"])
@pytest.mark.parametrize("text", ["fail", "ink", "muted"])
def test_text_on_the_red_banner_row(mode, text):
    share = re.search(
        r"\.rb-red a\{background:color-mix\(in oklab,var\(--fail\) (\d+)%,var\(--raised\)\)", SITE
    )
    background = mix(token("fail", mode), token("raised", mode), int(share.group(1)) / 100)

    assert contrast(token(text, mode), background) >= 4.5
