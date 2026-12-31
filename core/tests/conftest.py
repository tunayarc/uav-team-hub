"""A site with one entry and its photo, for the backup, restore and export tests."""

import io
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db.backends.base.base import BaseDatabaseWrapper
from django.utils import timezone
from PIL import Image

from core import move
from logbook import services as log

from .backup_site import make_site, migrate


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


@pytest.fixture(scope="session")
def fresh(tmp_path_factory) -> Path:
    """An SQLite file as a new `migrate` leaves it."""
    folder = tmp_path_factory.mktemp("fresh")
    migrate(f"sqlite:///{(folder / 'fresh.sqlite3').as_posix()}", folder)
    return folder / "fresh.sqlite3"


@pytest.fixture
def two_databases(db, monkeypatch):
    """Django's tests refuse a database that joins later; let the two of the move in."""
    guarded = BaseDatabaseWrapper.ensure_connection

    def ensure(self):
        if self.alias not in (move.SOURCE, move.TARGET):
            guarded(self)
        elif self.connection is None:
            self.connect()

    monkeypatch.setattr(BaseDatabaseWrapper, "ensure_connection", ensure)
