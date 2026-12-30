"""A site with one entry and its photo, for the backup, restore and export tests."""

import io
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image

from logbook import services as log

from .backup_site import make_site


@pytest.fixture
def media(settings, tmp_path):
    settings.MEDIA_ROOT = tmp_path / "media"
    return settings.MEDIA_ROOT


@pytest.fixture
def entry(member, media):
    out = io.BytesIO()
    Image.new("RGB", (40, 30), "white").save(out, "JPEG")
    data = {"date": timezone.localdate(), "type": "decision", "title": "Kanat ölçüsü: ığüşöç İ"}
    photo = SimpleUploadedFile("p.jpg", out.getvalue(), content_type="image/jpeg")
    return log.create_entry(member, data, photos=[photo])


@pytest.fixture
def live(entry, tmp_path, settings, monkeypatch) -> Path:
    return make_site(tmp_path, settings, monkeypatch)
