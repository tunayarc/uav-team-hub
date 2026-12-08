"""The photo pipeline (rule 7, SPEC 9): what is refused, and what comes out."""

import io
import struct
import zlib

import pytest
from django.core.exceptions import ValidationError
from django.core.files.storage import default_storage
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image, ImageCms, ImageFile, TiffImagePlugin

from core import images
from core.images import process_upload, stored_files

GPS_IFD = 0x8825
ORIENTATION = 0x0112


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


def upload(data: bytes, name="photo.jpg", content_type="image/jpeg"):
    return SimpleUploadedFile(name, data, content_type=content_type)


def encode(img: Image.Image, fmt: str, **options) -> bytes:
    out = io.BytesIO()
    img.save(out, fmt, **options)
    return out.getvalue()


def camera_jpeg(size=(400, 200), orientation=1) -> bytes:
    """A JPEG as a phone writes it: camera model, orientation and a GPS position."""
    exif = Image.Exif()
    exif[0x010F] = "PhoneMaker"
    exif[0x0110] = "Phone 15"
    exif[ORIENTATION] = orientation
    gps = exif.get_ifd(GPS_IFD)
    gps[1] = "N"
    gps[2] = (TiffImagePlugin.IFDRational(35), TiffImagePlugin.IFDRational(14), 0)
    gps[3] = "E"
    gps[4] = (TiffImagePlugin.IFDRational(33), TiffImagePlugin.IFDRational(55), 0)
    img = Image.new("RGB", size, (200, 30, 30))
    img.paste((30, 30, 200), (0, 0, size[0] // 2, size[1]))  # left half blue
    return encode(img, "JPEG", exif=exif.tobytes(), quality=90)


def opened(data: bytes) -> Image.Image:
    img = Image.open(io.BytesIO(data))
    img.load()
    return img


def assert_clean(data: bytes):
    img = opened(data)
    assert img.format == "WEBP"
    for key in ("exif", "icc_profile", "xmp", "XML:com.adobe.xmp"):
        assert key not in img.info
    assert not img.getexif()
    assert b"Exif" not in data and b"PhoneMaker" not in data and b"ICCP" not in data


# --- what comes out -------------------------------------------------------------------


def test_a_camera_photo_loses_its_exif_and_gps():
    original = camera_jpeg()
    assert opened(original).getexif().get_ifd(GPS_IFD)  # the input really has a position

    photo = process_upload(upload(original))

    assert_clean(photo.data)
    assert_clean(photo.thumb)
    assert (photo.width, photo.height) == (400, 200)


def test_the_camera_rotation_is_applied():
    photo = process_upload(upload(camera_jpeg(orientation=6)))  # 90° clockwise

    assert (photo.width, photo.height) == (200, 400)
    # the blue left half is now on top
    top = opened(photo.data).convert("RGB").getpixel((100, 50))
    assert top[2] > 150 and top[0] < 100


def test_a_large_photo_is_resized_with_a_thumbnail_and_never_upscaled():
    big = process_upload(upload(encode(Image.new("RGB", (4000, 3000), "white"), "JPEG")))
    small = process_upload(upload(encode(Image.new("RGB", (300, 200), "white"), "JPEG")))

    assert (big.width, big.height) == (1600, 1200)
    assert (big.thumb_width, big.thumb_height) == (400, 300)
    assert opened(big.thumb).size == (400, 300)
    assert (small.width, small.height, small.thumb_width) == (300, 200, 300)


def test_the_hash_and_size_describe_the_stored_bytes():
    import hashlib

    photo = process_upload(upload(camera_jpeg()))

    assert photo.sha256 == hashlib.sha256(photo.data).hexdigest()
    assert photo.size == len(photo.data) and len(photo.sha256) == 64


@pytest.mark.parametrize(
    ("mode", "fmt", "expected"),
    [
        ("RGBA", "PNG", "RGBA"),
        ("LA", "PNG", "RGBA"),
        ("L", "PNG", "RGB"),
        ("P", "PNG", "RGB"),
        ("I;16", "PNG", "RGB"),
        ("CMYK", "JPEG", "RGB"),
        ("RGBA", "WEBP", "RGBA"),
    ],
)
def test_every_colour_mode_becomes_rgb_or_rgba(mode, fmt, expected):
    img = Image.new(mode, (50, 40))
    photo = process_upload(upload(encode(img, fmt)))

    assert opened(photo.data).mode == expected
    assert_clean(photo.data)


def test_a_palette_png_keeps_its_transparency():
    img = Image.new("P", (20, 20))
    img.info["transparency"] = 0
    photo = process_upload(upload(encode(img, "PNG", transparency=0)))

    assert opened(photo.data).mode == "RGBA"


def test_a_colour_profile_is_applied_then_dropped():
    srgb = ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()
    img = Image.new("RGB", (60, 40), (10, 120, 200))
    photo = process_upload(upload(encode(img, "JPEG", icc_profile=srgb, quality=95)))

    assert_clean(photo.data)
    r, g, b = opened(photo.data).convert("RGB").getpixel((30, 20))
    assert abs(r - 10) < 12 and abs(g - 120) < 12 and abs(b - 200) < 12


def test_a_broken_colour_profile_does_not_stop_the_photo():
    img = Image.new("RGB", (60, 40), (10, 120, 200))
    photo = process_upload(upload(encode(img, "JPEG", icc_profile=b"not a profile")))

    assert_clean(photo.data)


def test_png_text_chunks_do_not_survive():
    from PIL.PngImagePlugin import PngInfo

    info = PngInfo()
    info.add_text("Comment", "secret-location")
    photo = process_upload(upload(encode(Image.new("RGB", (30, 30)), "PNG", pnginfo=info)))

    assert b"secret-location" not in photo.data


# --- what is refused -----------------------------------------------------------------


def refused(data: bytes, name="photo.jpg") -> ValidationError:
    with pytest.raises(ValidationError) as caught:
        process_upload(upload(data, name))
    return caught.value


def png_declaring(width: int, height: int) -> bytes:
    """A small, valid-looking PNG whose header claims a huge size (a pixel bomb)."""
    data = bytearray(encode(Image.new("L", (1, 1)), "PNG"))
    ihdr = bytearray(data[16:29])
    ihdr[0:8] = struct.pack(">II", width, height)
    data[16:29] = ihdr
    data[29:33] = struct.pack(">I", zlib.crc32(b"IHDR" + bytes(ihdr)))
    return bytes(data)


@pytest.mark.parametrize(
    "data",
    [
        pytest.param(encode(Image.new("RGB", (20, 20)), "GIF"), id="gif"),
        pytest.param(encode(Image.new("RGB", (20, 20)), "BMP"), id="bmp"),
        pytest.param(encode(Image.new("RGB", (20, 20)), "TIFF"), id="tiff"),
        pytest.param(b'<svg xmlns="http://www.w3.org/2000/svg"><script/></svg>', id="svg"),
        pytest.param(b"%PDF-1.7\n1 0 obj <<>> endobj\n%%EOF", id="pdf-named-jpg"),
        pytest.param(b"", id="empty"),
        pytest.param(camera_jpeg()[:300], id="truncated-jpeg"),
    ],
)
def test_files_that_are_not_photos_are_refused(data):
    error = refused(data)

    assert error.code == "unreadable"
    assert "photo.jpg" not in str(error)  # never echoes the name or the decoder's text


@pytest.mark.parametrize("size", [(6000, 5000), (30_000, 30_000)])  # ours, then Pillow's limit
def test_a_pixel_bomb_is_refused_before_decoding(size, monkeypatch):
    bomb = png_declaring(*size)
    monkeypatch.setattr(ImageFile.ImageFile, "load", lambda self: pytest.fail("decoded"))

    error = refused(bomb)

    assert error.code == "too_many_pixels" and "25 million pixels" in error.messages[0]


def test_animations_are_refused():
    frames = [Image.new("RGB", (20, 20), c) for c in ("red", "blue")]
    webp = encode(frames[0], "WEBP", save_all=True, append_images=frames[1:])
    apng = encode(frames[0], "PNG", save_all=True, append_images=frames[1:])

    assert refused(webp).code == "animated"
    assert refused(apng).code == "animated"


def test_a_file_over_the_limit_is_refused_before_it_is_read(settings, monkeypatch):
    settings.IMAGE_MAX_BYTES = 15 * 1024 * 1024
    monkeypatch.setattr(images.Image, "open", lambda *a, **k: pytest.fail("decoded"))

    error = refused(b"\xff\xd8" + b"0" * (16 * 1024 * 1024))

    assert error.code == "too_large" and "15 MB" in error.messages[0]


def test_a_batch_is_limited_in_count_and_total_size(settings):
    settings.IMAGE_MAX_REQUEST_BYTES = 1000
    small = upload(b"x" * 100)

    images.check_batch([small] * 6)
    with pytest.raises(ValidationError, match="at most 6 photos"):
        images.check_batch([small] * 7)
    with pytest.raises(ValidationError, match="at a time"):
        images.check_batch([upload(b"x" * 600), upload(b"x" * 600)])


# --- storing -----------------------------------------------------------------------------


def test_photos_are_stored_under_random_names(media):
    photo = process_upload(upload(camera_jpeg()))

    with stored_files([photo, photo], "parts") as (a, b):
        pass

    assert a.file != b.file
    assert a.file.startswith("parts/") and a.file.endswith(".webp")
    assert a.thumb == a.file.removesuffix(".webp") + "_t.webp"
    assert (media / a.file).read_bytes() == photo.data
    assert (media / a.thumb).read_bytes() == photo.thumb


def test_a_failure_after_storing_removes_the_files(media):
    photo = process_upload(upload(camera_jpeg()))

    with pytest.raises(RuntimeError), stored_files([photo, photo], "log") as stored:
        names = [p for s in stored for p in (s.file, s.thumb)]
        assert all(default_storage.exists(n) for n in names)
        raise RuntimeError("the audit failed")

    assert not any(default_storage.exists(n) for n in names)


def test_an_unknown_kind_is_refused():
    photo = process_upload(upload(camera_jpeg()))

    with pytest.raises(ValueError):
        images.store([photo], "../etc")
