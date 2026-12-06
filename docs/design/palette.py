"""Semantic colour palette for the design directions, with contrast and distinctness checks.

Colours are chosen in OKLCH (perceptual lightness, chroma, hue) and converted to sRGB hex.
Every colour family owns its hues; no token is reused across families:

- layer:   Arcadia layers, fixed by the architecture diagram (OA orange, SA green, LA blue, PA yellow)
- subteam: one muted colour per subteam (lower chroma than the signal families)
- status:  success, partial, failed (not started is neutral grey)
- brand:   actions and links (one per direction)

Each colour has two variants:
- `text`: for coloured text, icons, dots and bands on the page. Solved per mode so that it
  reaches >= 4.5:1 against both page surfaces (bg and raised).
- `fill`: a vivid background for tags and chips, the same in both modes, always carrying
  dark ink text at >= 4.5:1.
"""

import math
from dataclasses import dataclass, field

TEXT_MIN = 4.5  # WCAG AA, normal text
INK_ON_FILL = "#111316"


# --- colour maths (Björn Ottosson's OKLab) -------------------------------------------


def _linear_to_gamma(x: float) -> float:
    return 12.92 * x if x <= 0.0031308 else 1.055 * x ** (1 / 2.4) - 0.055


def _gamma_to_linear(x: float) -> float:
    return x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4


def _oklch_to_linear(lightness: float, chroma: float, hue: float):
    a = chroma * math.cos(math.radians(hue))
    b = chroma * math.sin(math.radians(hue))
    l_ = (lightness + 0.3963377774 * a + 0.2158037573 * b) ** 3
    m_ = (lightness - 0.1055613458 * a - 0.0638541728 * b) ** 3
    s_ = (lightness - 0.0894841775 * a - 1.2914855480 * b) ** 3
    return (
        4.0767416621 * l_ - 3.3077115913 * m_ + 0.2309699292 * s_,
        -1.2684380046 * l_ + 2.6097574011 * m_ - 0.3413193965 * s_,
        -0.0041960863 * l_ - 0.7034186147 * m_ + 1.7076147010 * s_,
    )


def oklch(lightness: float, chroma: float, hue: float) -> str:
    """Hex for an OKLCH colour, reducing chroma until it fits in sRGB."""
    lo, hi = 0.0, chroma
    rgb = _oklch_to_linear(lightness, hi, hue)
    if not all(-1e-6 <= c <= 1 + 1e-6 for c in rgb):
        for _ in range(30):
            mid = (lo + hi) / 2
            if all(-1e-6 <= c <= 1 + 1e-6 for c in _oklch_to_linear(lightness, mid, hue)):
                lo = mid
            else:
                hi = mid
        rgb = _oklch_to_linear(lightness, lo, hue)
    return "#" + "".join(
        f"{round(min(1, max(0, _linear_to_gamma(min(1, max(0, c))))) * 255):02x}" for c in rgb
    )


def _linear(hex_colour: str):
    h = hex_colour.lstrip("#")
    return [_gamma_to_linear(int(h[i : i + 2], 16) / 255) for i in (0, 2, 4)]


def luminance(hex_colour: str) -> float:
    r, g, b = _linear(hex_colour)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def contrast(a: str, b: str) -> float:
    la, lb = sorted((luminance(a), luminance(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def oklab(hex_colour: str):
    r, g, b = _linear(hex_colour)
    lm = 0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b
    mm = 0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b
    sm = 0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b
    l_, m_, s_ = (math.copysign(abs(v) ** (1 / 3), v) for v in (lm, mm, sm))
    return (
        0.2104542553 * l_ + 0.7936177850 * m_ - 0.0040720468 * s_,
        1.9779984951 * l_ - 2.4285922050 * m_ + 0.4505937099 * s_,
        0.0259040371 * l_ + 0.7827717662 * m_ - 0.8086757660 * s_,
    )


def distance(a: str, b: str) -> float:
    """Perceptual difference (OKLab Euclidean). About 0.02 is just noticeable."""
    return math.dist(oklab(a), oklab(b))


# --- tokens ------------------------------------------------------------------------


@dataclass
class Swatch:
    key: str
    label: str
    family: str
    hue: float | None  # None: neutral
    chroma: float
    fill_lightness: float
    targets: tuple[float, float] | None = None  # (light, dark) contrast; default per family


LAYERS = [
    Swatch("oa", "OA · Operational", "layer", 52, 0.17, 0.76),
    Swatch("sa", "SA · System", "layer", 145, 0.17, 0.76),
    Swatch("la", "LA · Logical", "layer", 258, 0.15, 0.72),
    Swatch("pa", "PA · Physical", "layer", 96, 0.18, 0.88),
]
STATUSES = [
    Swatch("pass", "Passed", "status", 172, 0.13, 0.78),
    Swatch("partial", "Partial", "status", 305, 0.15, 0.74),
    Swatch("fail", "Failed", "status", 25, 0.19, 0.68),
    Swatch("todo", "Not started", "status", None, 0, 0.86),
]
SUBTEAMS = [
    Swatch("avionics", "Avionics", "subteam", 228, 0.075, 0.78),
    Swatch("software", "Software", "subteam", 285, 0.085, 0.76),
    Swatch("structures", "Structures", "subteam", 70, 0.075, 0.78),
    Swatch("aerodynamics", "Aero", "subteam", 118, 0.085, 0.80),
    Swatch("management", "Management", "subteam", 340, 0.075, 0.78),
]


@dataclass
class Mode:
    bg: str
    raised: str
    ink: str
    muted: str
    line: str
    edge: str = ""  # form field boundaries: at least 3:1 on bg and raised (WCAG 1.4.11)


@dataclass
class Direction:
    key: str
    brand: Swatch
    light: Mode
    dark: Mode
    solved: dict = field(default_factory=dict)

    @property
    def swatches(self):
        return [*LAYERS, *SUBTEAMS, *STATUSES, self.brand]


# Contrast each family aims for, (light mode, dark mode). All are >= 4.5; the different
# targets also separate the families by lightness: subteams are deeper (light mode) or
# paler (dark mode) than the signal colours of layers and statuses.
FAMILY_TARGETS = {
    "layer": (4.8, 6.2),
    "status": (4.8, 6.2),
    "subteam": (7.6, 9.5),
    "brand": (5.2, 6.8),
}


def _solve_text(sw: Swatch, mode: Mode, dark: bool) -> str:
    """The colour of this hue nearest the page surface that reaches its contrast target."""
    target = (sw.targets or FAMILY_TARGETS[sw.family])[1 if dark else 0]
    surfaces = (mode.bg, mode.raised)
    steps = [i / 400 for i in range(400, -1, -1)] if not dark else [i / 400 for i in range(401)]
    for lightness in steps:
        colour = oklch(lightness, sw.chroma, sw.hue or 0)
        if all(contrast(colour, s) >= target for s in surfaces):
            return colour
    raise ValueError(f"no text colour for {sw.key}")


def _solve_fill(sw: Swatch) -> str:
    lightness = sw.fill_lightness
    while lightness < 0.99:
        colour = oklch(lightness, sw.chroma, sw.hue or 0)
        if contrast(colour, INK_ON_FILL) >= TEXT_MIN + 0.3:
            return colour
        lightness += 0.005
    raise ValueError(f"no fill for {sw.key}")


def solve(direction: Direction) -> Direction:
    for sw in direction.swatches:
        entry = {"fill": _solve_fill(sw)}
        for name, mode, dark in (("light", direction.light, False), ("dark", direction.dark, True)):
            entry[name] = mode.muted if sw.hue is None else _solve_text(sw, mode, dark)
        direction.solved[sw.key] = entry
    return direction


def report(direction: Direction) -> dict:
    """Contrast ratios and the closest pair of colours, per mode; raises on any failure."""
    out = {"failures": [], "ratios": {}, "closest": {}}
    for name in ("light", "dark"):
        mode = getattr(direction, name)
        for label, colour in (("ink", mode.ink), ("muted", mode.muted)):
            for surface in (mode.bg, mode.raised):
                if contrast(colour, surface) < TEXT_MIN:
                    out["failures"].append(f"{direction.key} {name} {label} on {surface}")
        for sw in direction.swatches:
            text = direction.solved[sw.key][name]
            ratio = min(contrast(text, mode.bg), contrast(text, mode.raised))
            fill_ratio = contrast(direction.solved[sw.key]["fill"], INK_ON_FILL)
            out["ratios"][(name, sw.key)] = (ratio, fill_ratio)
            if ratio < TEXT_MIN or fill_ratio < TEXT_MIN:
                out["failures"].append(f"{direction.key} {name} {sw.key} {ratio:.2f}/{fill_ratio:.2f}")
        chromatic = [sw for sw in direction.swatches if sw.hue is not None]
        pairs = [
            (distance(direction.solved[a.key][name], direction.solved[b.key][name]), a, b)
            for i, a in enumerate(chromatic)
            for b in chromatic[i + 1 :]
            if a.family != b.family
        ]
        d, a, b = min(pairs, key=lambda p: p[0])
        out["closest"][name] = (d, a.label, b.label)
    fills = [
        (distance(direction.solved[a.key]["fill"], direction.solved[b.key]["fill"]), a, b)
        for i, a in enumerate(direction.swatches)
        for b in direction.swatches[i + 1 :]
        if a.family != b.family
        and a.hue is not None
        and b.hue is not None
        and "brand" not in (a.family, b.family)  # the brand has no fill: buttons use its text colour
    ]
    d, a, b = min(fills, key=lambda p: p[0])
    out["closest"]["fill"] = (d, a.label, b.label)
    return out


def css_tokens(direction: Direction) -> str:
    lines = [":root{"]
    for mode_name in ("bg", "raised", "ink", "muted", "line"):
        light, dark = getattr(direction.light, mode_name), getattr(direction.dark, mode_name)
        lines.append(f"--{mode_name}:light-dark({light},{dark});")
    for sw in direction.swatches:
        s = direction.solved[sw.key]
        lines.append(f"--{sw.key}:light-dark({s['light']},{s['dark']});--{sw.key}-fill:{s['fill']};")
    lines.append(f"--on-fill:{INK_ON_FILL};")
    lines.append("}")
    return "".join(lines)
