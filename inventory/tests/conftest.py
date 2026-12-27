import io
import json
from pathlib import Path

import pytest
from django.conf import settings as django_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from inventory import services

MODEL_FILE = Path(django_settings.BASE_DIR) / "data" / "model.json"
PDF = b"%PDF-1.7\n1 0 obj\n<<>>\nendobj\ntrailer\n<<>>\n%%EOF\n"


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path
    return tmp_path


@pytest.fixture
def files(media):
    """The stored files, as paths relative to MEDIA_ROOT."""
    return lambda: sorted(p.relative_to(media).as_posix() for p in media.rglob("*") if p.is_file())


@pytest.fixture
def imported(db):
    from arch.importer import apply

    apply(json.loads(MODEL_FILE.read_text(encoding="utf-8")), file_sha256="test")


@pytest.fixture
def node(imported):
    from arch.models import Node

    return lambda key: Node.objects.select_related("layer").get(key=key)


@pytest.fixture
def part_data():
    """The fields of a valid part; change what the test is about."""

    def make(**changes):
        data = {
            "category": "battery",
            "name": "6S LiPo 10000 mAh",
            "manufacturer": "Leopard Power",
            "make": "cots",
            "revision": "",
            "mass_g": "1250",
            "pa_node": None,
            "datasheet_url": "https://example.com/battery",
            "notes": "",
            "in_use": True,
            "not_in_use_note": "",
        }
        data.update(changes)
        return data

    return make


@pytest.fixture
def make_part(member, part_data):
    """A part made through the service."""

    def make(specs="", **changes):
        return services.create_part_type(member, part_data(**changes), specs)

    return make


@pytest.fixture
def make_unit(member):
    def make(part, status="spare", **fields):
        return services.add_unit(member, part.pk, status=status, **fields)

    return make


@pytest.fixture
def pdf():
    def make(data=PDF, name="datasheet.pdf", content_type="application/pdf"):
        return SimpleUploadedFile(name, data, content_type=content_type)

    return make


@pytest.fixture
def photo():
    def make(name="photo.jpg"):
        out = io.BytesIO()
        Image.new("RGB", (40, 20), (200, 30, 30)).save(out, "JPEG")
        return SimpleUploadedFile(name, out.getvalue(), content_type="image/jpeg")

    return make
