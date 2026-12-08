"""Uploaded photos: checked, re-encoded and stored (SPEC 9, CLAUDE.md rule 7, D62).

`process_upload()` turns one uploaded file into a clean WebP photo (longest
side at most 1600 px) and a thumbnail (at most 400 px), entirely in memory. It
trusts nothing about the file: the size is checked before reading, the type
comes from the bytes (only the JPEG, PNG and WebP decoders are used), the pixel
count is checked before decoding, and animations are refused. The pixels are
copied into a new image, so no EXIF, GPS, XMP, ICC profile or text chunk of the
original survives; the original is never kept.

`stored_files()` writes processed photos under MEDIA_ROOT with random names and
deletes them again if the block that saves their rows fails, because Django has
no hook that runs on a rollback:

    photos = [process_upload(f) for f in files]      # no lock held
    with stored_files(photos, "parts") as names:     # outside the transaction,
        with transaction.atomic():                   # so a failed commit is
            ...lock the owner, check the cap, create the rows, audit...   # covered too
"""

import hashlib
import io
import secrets
import struct
import warnings
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.utils import timezone
from PIL import Image, ImageCms, ImageOps, UnidentifiedImageError

LONG_SIDE = 1600
THUMB_SIDE = 400
QUALITY = 80
FORMATS = ["JPEG", "PNG", "WEBP"]
KINDS = ("parts", "log")  # the folders under MEDIA_ROOT; also the media view's URL kinds

# What decoding a hostile or broken file can raise; all of it means "not a photo".
_UNREADABLE = (
    UnidentifiedImageError,
    OSError,
    SyntaxError,  # some truncated files
    ValueError,
    TypeError,
    KeyError,
    IndexError,
    struct.error,
    EOFError,
)
NOT_A_PHOTO = "This file is not a photo we can read. Use JPEG, PNG or WebP."
_SRGB = ImageCms.createProfile("sRGB")


@dataclass(frozen=True)
class ProcessedImage:
    data: bytes  # WebP, longest side <= LONG_SIDE
    width: int
    height: int
    thumb: bytes  # WebP, longest side <= THUMB_SIDE
    thumb_width: int
    thumb_height: int
    sha256: str  # of `data`

    @property
    def size(self) -> int:
        return len(self.data)


@dataclass(frozen=True)
class StoredFiles:
    file: str  # path relative to MEDIA_ROOT
    thumb: str


def _mb(n: int) -> str:
    return f"{n // (1024 * 1024)} MB"


def check_batch(files: Iterable) -> None:
    """Refuse a request whose photos are too many or too large together."""
    files = list(files)
    limit = settings.DATA_UPLOAD_MAX_NUMBER_FILES
    if len(files) > limit:
        raise ValidationError(f"Upload at most {limit} photos at a time.", code="too_many")
    if sum(f.size for f in files) > settings.IMAGE_MAX_REQUEST_BYTES:
        raise ValidationError(
            f"Upload at most {_mb(settings.IMAGE_MAX_REQUEST_BYTES)} of photos at a time.",
            code="batch_too_large",
        )


def process_upload(file) -> ProcessedImage:
    """Check and re-encode one uploaded photo; ValidationError if it is refused.

    The message never repeats the file name or the decoder's own text.
    """
    if file.size > settings.IMAGE_MAX_BYTES:
        raise ValidationError(
            f"This photo is larger than {_mb(settings.IMAGE_MAX_BYTES)}. Use a smaller one.",
            code="too_large",
        )
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            file.seek(0)
            img = Image.open(file, formats=FORMATS)
            _check_header(img)
            img.verify()  # structure checks; the image cannot be used after this
            file.seek(0)
            img = Image.open(file, formats=FORMATS)
            img.load()
            clean = _clean(img)  # malformed EXIF or colour data fails here
    except ValidationError:
        raise
    except (Image.DecompressionBombError, Image.DecompressionBombWarning) as error:
        raise _too_many_pixels() from error
    except _UNREADABLE as error:
        raise ValidationError(NOT_A_PHOTO, code="unreadable") from error
    return _encode(clean)


def _check_header(img: Image.Image) -> None:
    width, height = img.size
    if width < 1 or height < 1:
        raise ValidationError(NOT_A_PHOTO, code="unreadable")
    if width * height > settings.IMAGE_MAX_PIXELS:
        raise _too_many_pixels()
    if getattr(img, "n_frames", 1) > 1:  # animated WebP, APNG
        raise ValidationError("Use a still photo, not an animation.", code="animated")


def _too_many_pixels() -> ValidationError:
    millions = settings.IMAGE_MAX_PIXELS // 1_000_000
    return ValidationError(
        f"This photo has more than {millions} million pixels. Use a smaller one.",
        code="too_many_pixels",
    )


def _has_alpha(img: Image.Image) -> bool:
    return img.mode in ("RGBA", "LA", "PA", "RGBa", "La") or (
        img.mode == "P" and "transparency" in img.info
    )


def _clean(img: Image.Image) -> Image.Image:
    """Upright, sRGB, RGB or RGBA, with no metadata at all."""
    img = ImageOps.exif_transpose(img)
    alpha = _has_alpha(img)
    mode = "RGBA" if alpha else "RGB"
    icc = img.info.get("icc_profile")
    if img.mode == "P":
        img = img.convert(mode)
    elif img.mode in ("I;16", "I;16B", "I;16L", "I"):  # 16-bit greyscale: scale, not clip
        img = img.convert("I").point(lambda v: v * (1 / 256)).convert("L")
    elif img.mode == "LA":
        img = img.convert("RGBA")
    converted = None
    if icc and img.mode in ("RGB", "RGBA", "L", "CMYK"):
        try:  # e.g. Display P3 phone photos: keep their colour in sRGB
            source = ImageCms.ImageCmsProfile(io.BytesIO(icc))
            converted = ImageCms.profileToProfile(img, source, _SRGB, outputMode=mode)
        except (ImageCms.PyCMSError, OSError, ValueError, TypeError):
            converted = None  # an unusable profile: use the pixels as they are
    img = converted if converted is not None else img.convert(mode)
    clean = Image.new(mode, img.size)  # a new image: none of the original's `info`
    clean.paste(img)
    return clean


def _webp(img: Image.Image) -> bytes:
    out = io.BytesIO()
    img.save(out, "WEBP", quality=QUALITY, method=4)  # no exif=, icc_profile=, xmp=
    return out.getvalue()


def _encode(img: Image.Image) -> ProcessedImage:
    img.thumbnail((LONG_SIDE, LONG_SIDE), Image.Resampling.LANCZOS)  # never upscales
    thumb = img.copy()  # `img` is already clean; copying it copies no metadata
    thumb.thumbnail((THUMB_SIDE, THUMB_SIDE), Image.Resampling.LANCZOS)
    data = _webp(img)
    return ProcessedImage(
        data=data,
        width=img.width,
        height=img.height,
        thumb=_webp(thumb),
        thumb_width=thumb.width,
        thumb_height=thumb.height,
        sha256=hashlib.sha256(data).hexdigest(),
    )


def _save(name: str, data: bytes) -> str:
    saved = default_storage.save(name, ContentFile(data))
    if saved != name:  # random names never collide; refuse rather than guess
        default_storage.delete(saved)
        raise RuntimeError("A stored photo name was taken.")
    return saved


def store(images: Iterable[ProcessedImage], kind: str) -> list[StoredFiles]:
    """Write photos and thumbnails under MEDIA_ROOT/<kind>/<yyyy>/<mm>/ with random names."""
    if kind not in KINDS:
        raise ValueError(f"Unknown photo kind {kind!r}.")
    folder = f"{kind}/{timezone.now():%Y/%m}"
    stored: list[StoredFiles] = []
    written: list[str] = []
    try:
        for image in images:
            stem = f"{folder}/{secrets.token_hex(16)}"
            written.append(_save(f"{stem}.webp", image.data))
            written.append(_save(f"{stem}_t.webp", image.thumb))
            stored.append(StoredFiles(file=written[-2], thumb=written[-1]))
    except BaseException:
        discard_paths(written)
        raise
    return stored


def discard_paths(paths: Iterable[str]) -> None:
    for path in paths:
        default_storage.delete(path)


def discard(stored: Iterable[StoredFiles]) -> None:
    discard_paths(p for s in stored for p in (s.file, s.thumb))


@contextmanager
def stored_files(images: Iterable[ProcessedImage], kind: str) -> Iterator[list[StoredFiles]]:
    """Store the photos; delete them again if the block raises."""
    stored = store(images, kind)
    try:
        yield stored
    except BaseException:
        discard(stored)
        raise
