"""Photo-like pictures and a small PDF for the snapshot scene.

Drawn with Pillow from fixed seeds, so every run gives the same pixels and no third-party
photo is stored in the repository. They imitate what a phone takes in the workshop: a
textured bench, uneven light, soft shadows, sensor noise, and one in portrait. They go
through the app's own upload pipeline like any other file.
"""

import io
import random
import time
from collections.abc import Callable
from functools import cache

from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

LANDSCAPE = (1000, 750)
PORTRAIT = (750, 1000)
PDF_DATE = time.gmtime(0)


def _noise(size, seed: int, blur: float = 0) -> Image.Image:
    grey = Image.frombytes("L", size, random.Random(seed).randbytes(size[0] * size[1]))
    return grey.filter(ImageFilter.GaussianBlur(blur)) if blur else grey


def _surface(size, dark, light, seed: int, *, grain=True) -> Image.Image:
    """A bench top: long grain (or a plain mat) between two colours."""
    width, height = size
    if grain:
        streaks = _noise((width // 40, height), seed).resize(size, Image.Resampling.BICUBIC)
        tone = streaks.filter(ImageFilter.GaussianBlur(1.2))
    else:
        tone = _noise(size, seed, 1)
    return Image.composite(Image.new("RGB", size, light), Image.new("RGB", size, dark), tone)


def _shadow(img, box, *, radius=24, blur=22, shift=(16, 22), depth=130) -> None:
    mask = Image.new("L", img.size, 0)
    dx, dy = shift
    moved = (box[0] + dx, box[1] + dy, box[2] + dx, box[3] + dy)
    ImageDraw.Draw(mask).rounded_rectangle(moved, radius, fill=depth)
    img.paste((8, 8, 10), (0, 0), mask.filter(ImageFilter.GaussianBlur(blur)))


def _shaded(img, box, top, bottom, *, radius=18) -> None:
    """A rounded body lit from above."""
    size = (box[2] - box[0], box[3] - box[1])
    ramp = Image.linear_gradient("L").resize(size)
    body = Image.composite(Image.new("RGB", size, bottom), Image.new("RGB", size, top), ramp)
    mask = Image.new("L", size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, size[0] - 1, size[1] - 1), radius, fill=255)
    img.paste(body, box[:2], mask)


def _wire(img, points, colour, width=16) -> None:
    draw = ImageDraw.Draw(img)
    lit = tuple(min(255, c + 70) for c in colour)
    draw.line(points, fill=colour, width=width, joint="curve")
    draw.line([(x - 2, y - width // 4) for x, y in points], fill=lit, width=max(2, width // 5))


def _curve(start, bend, end) -> list[tuple[float, float]]:
    steps = [i / 24 for i in range(25)]
    return [
        tuple(
            (1 - t) ** 2 * a + 2 * (1 - t) * t * b + t * t * c for a, b, c in zip(*pts, strict=True)
        )
        for t in steps
        for pts in [(start, bend, end)]
    ]


def _as_taken(img: Image.Image, seed: int, angle: float) -> bytes:
    """Hand-held: slightly turned, darker corners, a soft lens and sensor noise."""
    width, height = img.size
    img = img.rotate(angle, Image.Resampling.BICUBIC)
    cut = 0.03 + abs(angle) * 0.013  # past the corners the turn leaves empty
    mx, my = int(width * cut), int(height * cut)
    img = img.crop((mx, my, width - mx, height - my)).resize((width, height))
    light = Image.radial_gradient("L").resize((width * 2, height * 2))
    light = light.crop(
        (width // 2 + 90, height // 2 + 60, width * 3 // 2 + 90, height * 3 // 2 + 60)
    )
    light = light.point(lambda v: 255 - v // 2)
    img = ImageChops.multiply(img, Image.merge("RGB", [light] * 3))
    speck = _noise(img.size, seed + 1, 0.6).point(lambda v: v // 7)
    img = ImageChops.add(img, Image.merge("RGB", [speck] * 3), offset=-18)
    out = io.BytesIO()
    img.filter(ImageFilter.GaussianBlur(0.7)).save(out, "JPEG", quality=88)
    return out.getvalue()


def _font(size: int):
    return ImageFont.load_default(size)


def battery() -> bytes:
    img = _surface(LANDSCAPE, (118, 84, 54), (172, 130, 88), 11)
    box = (210, 250, 760, 510)
    _wire(img, _curve((750, 300), (900, 230), (880, 60)), (170, 24, 22), 22)
    _wire(img, _curve((750, 340), (960, 330), (950, 90)), (26, 26, 28), 22)
    _shaded(img, (850, 30, 985, 110), (238, 190, 40), (186, 138, 12), radius=10)
    _shadow(img, box)
    _shaded(img, box, (66, 70, 78), (24, 26, 31))
    _shaded(img, (250, 285, 640, 475), (232, 232, 226), (196, 197, 194), radius=6)
    draw = ImageDraw.Draw(img)
    draw.rectangle((250, 285, 640, 335), fill=(196, 52, 34))
    draw.text((268, 290), "6S  22.2 V", font=_font(36), fill=(250, 246, 240))
    draw.text((268, 350), "10000 mAh", font=_font(54), fill=(34, 36, 42))
    draw.text((268, 425), "25C  222 Wh", font=_font(30), fill=(74, 78, 86))
    return _as_taken(img, 12, -4)


def battery_label() -> bytes:
    """Close, in portrait, with the scorch mark the notes mention."""
    img = _surface(PORTRAIT, (40, 43, 49), (54, 58, 66), 21, grain=False)
    _shaded(img, (90, 130, 690, 880), (236, 236, 230), (190, 190, 186), radius=10)
    draw = ImageDraw.Draw(img)
    draw.rectangle((90, 130, 690, 270), fill=(196, 52, 34))
    draw.text((130, 160), "LiPo  6S1P", font=_font(76), fill=(250, 246, 240))
    for row, text in enumerate(("10000 mAh", "22.2 V  222 Wh", "25C", "Charge 1-2C")):
        draw.text((130, 320 + row * 88), text, font=_font(62), fill=(40, 42, 48))
    mark = Image.new("L", PORTRAIT, 0)
    ImageDraw.Draw(mark).ellipse((390, 640, 660, 830), fill=215)
    mark = ImageChops.multiply(mark.filter(ImageFilter.GaussianBlur(30)), _noise(PORTRAIT, 22, 9))
    img.paste((60, 34, 16), (0, 0), mark.point(lambda v: min(255, v * 2)))
    return _as_taken(img, 23, 3)


def motor() -> bytes:
    img = _surface(LANDSCAPE, (52, 78, 70), (66, 94, 86), 31, grain=False)
    draw = ImageDraw.Draw(img)
    for x in range(0, 1000, 50):  # a cutting mat
        draw.line((x, 0, x, 750), fill=(92, 124, 114), width=1)
        draw.line((0, x, 1000, x), fill=(92, 124, 114), width=1)
    for i, colour in enumerate([(24, 24, 26), (168, 26, 24), (222, 178, 38)]):
        _wire(
            img, _curve((640, 400 + i * 26), (820, 430 + i * 60), (1000, 380 + i * 90)), colour, 18
        )
    box = (260, 150, 700, 590)
    _shadow(img, box, radius=220)
    _shaded(img, box, (92, 96, 104), (30, 32, 37), radius=220)
    _shaded(img, (300, 190, 660, 550), (44, 46, 52), (74, 78, 86), radius=180)
    draw = ImageDraw.Draw(img)
    for turn in range(0, 360, 30):  # windings between the spokes
        draw.pieslice((320, 210, 640, 530), turn, turn + 17, fill=(176, 98, 44))
    _shaded(img, (395, 285, 565, 455), (158, 162, 170), (92, 96, 104), radius=85)
    _shaded(img, (455, 345, 505, 395), (232, 234, 238), (150, 154, 160), radius=25)
    return _as_taken(img, 32, 6)


def flight_controller() -> bytes:
    img = _surface(LANDSCAPE, (176, 178, 180), (204, 206, 208), 41, grain=False)
    box = (230, 160, 780, 600)
    _shadow(img, box, radius=14)
    _shaded(img, box, (38, 42, 48), (22, 24, 29), radius=14)
    draw = ImageDraw.Draw(img)
    for i in range(7):  # connectors along both edges
        for y in (180, 540):
            draw.rectangle((262 + i * 72, y, 312 + i * 72, y + 40), fill=(226, 222, 206))
            for pin in range(4):
                x = 268 + i * 72 + pin * 11
                draw.rectangle((x, y + 12, x + 4, y + 30), fill=(168, 142, 66))
    _shadow(img, (370, 250, 640, 510), radius=20, blur=10, shift=(6, 10))
    _shaded(img, (370, 250, 640, 510), (242, 126, 34), (190, 84, 14), radius=20)
    draw.text((418, 345), "CUBE", font=_font(66), fill=(255, 240, 224))
    return _as_taken(img, 42, -7)


def field() -> bytes:
    """The aircraft on the grass strip, for the log."""
    width, height = LANDSCAPE
    ramp = Image.linear_gradient("L").resize((width, 330))
    haze = Image.new("RGB", (width, 330), (206, 216, 222))
    img = _surface(LANDSCAPE, (86, 104, 52), (134, 144, 80), 51, grain=False)
    img.paste(Image.composite(haze, Image.new("RGB", (width, 330), (104, 150, 196)), ramp), (0, 0))
    hills = _noise((14, 1), 52).resize((width, 1), Image.Resampling.BICUBIC).tobytes()
    ridge = [(x, 325 - hills[x] // 4) for x in range(width)]
    draw = ImageDraw.Draw(img)
    draw.polygon([(0, 334), *ridge, (width, 334)], fill=(116, 128, 122))
    img = img.filter(ImageFilter.GaussianBlur(3))
    _shadow(img, (130, 520, 870, 560), blur=16, shift=(0, 26), depth=150)
    draw = ImageDraw.Draw(img)
    draw.polygon(
        [(100, 474), (480, 440), (900, 474), (900, 492), (480, 500), (100, 492)],
        fill=(236, 236, 232),
    )
    draw.polygon(
        [(100, 484), (480, 474), (900, 484), (900, 492), (480, 500), (100, 492)],
        fill=(176, 178, 180),
    )
    draw.polygon([(100, 474), (190, 466), (190, 490), (100, 492)], fill=(204, 58, 36))
    draw.polygon([(810, 467), (900, 474), (900, 492), (810, 490)], fill=(204, 58, 36))
    _shaded(img, (440, 410, 540, 560), (246, 246, 242), (150, 152, 156), radius=46)
    draw = ImageDraw.Draw(img)
    draw.polygon([(478, 412), (502, 412), (496, 310), (484, 310)], fill=(222, 222, 218))
    draw.rectangle((390, 316, 590, 328), fill=(204, 58, 36))
    draw.ellipse((474, 474, 506, 506), fill=(40, 42, 46))
    draw.line((404, 520, 576, 460), fill=(30, 30, 32), width=7)
    for x in (430, 550):
        draw.line((490, 550, x, 588), fill=(60, 62, 66), width=6)
        draw.ellipse((x - 16, 576, x + 16, 608), fill=(26, 26, 28))
    return _as_taken(img, 53, 1.5)


@cache
def _drawn(draw: Callable[[], bytes]) -> bytes:
    return draw()


def upload(draw: Callable[[], bytes]) -> SimpleUploadedFile:
    return SimpleUploadedFile(f"{draw.__name__}.jpg", _drawn(draw), "image/jpeg")


@cache
def _pdf(title: str, kilobytes: int) -> bytes:
    page = Image.new("RGB", (595, 842), "white")
    draw = ImageDraw.Draw(page)
    draw.text((60, 60), title, font=_font(26), fill="black")
    for row in range(24):
        draw.rectangle((60, 130 + row * 26, 535 - (row * 53) % 160, 138 + row * 26), fill="grey")
    out = io.BytesIO()
    page.save(out, "PDF", title=title, creationDate=PDF_DATE, modDate=PDF_DATE)
    return out.getvalue().ljust(kilobytes * 1024, b"\n")  # the size the page shows


def pdf(name: str, title: str, kilobytes: int) -> SimpleUploadedFile:
    return SimpleUploadedFile(name, _pdf(title, kilobytes), "application/pdf")
