"""A site with a model, entries, parts and steps to export."""

import io
import json
from datetime import date
from pathlib import Path

import pytest
from django.conf import settings as django_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image

from logbook import services as log

MODEL_FILE = Path(django_settings.BASE_DIR) / "data" / "model.json"


@pytest.fixture(autouse=True)
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    return settings.MEDIA_ROOT


@pytest.fixture
def model(db):
    from arch.importer import apply

    apply(json.loads(MODEL_FILE.read_text(encoding="utf-8")), file_sha256="test")


@pytest.fixture
def cap(model):
    from arch.models import Capability

    return lambda key: Capability.objects.get(key=key)


@pytest.fixture
def mtype(db):
    from logbook.models import MeasurementType

    return lambda code: MeasurementType.objects.get(code=code)


@pytest.fixture
def photo():
    def make(color="white"):
        out = io.BytesIO()
        Image.new("RGB", (40, 30), color).save(out, "JPEG")
        return SimpleUploadedFile("p.jpg", out.getvalue(), content_type="image/jpeg")

    return make


@pytest.fixture
def make_entry(member, model):
    def make(results=(), measurements=(), info=(), photos=(), **changes):
        data = {
            "date": date(2026, 12, 5),
            "type": "test" if results else "decision",
            "title": "Uçuş ölçümü",
            "text": "Rüzgâr 4 m/s.\r\nİniş yumuşak.",
            "configuration": "airframe Rev B",
            "subteam": "avionics",
            "in_export": True,
            **changes,
        }
        return log.create_entry(member, data, results, measurements, info, photos=photos)

    return make
