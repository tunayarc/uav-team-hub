"""`backup`: what is in the archive, that it is verified, and what happens when it goes wrong."""

import errno
import io
import json
import os
import sqlite3
import threading
import time
import zipfile
from contextlib import closing
from datetime import UTC, datetime
from pathlib import Path

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import CommandError, call_command
from django.db import connections
from django.utils import timezone
from PIL import Image

from core import backup
from core.media import path_columns
from logbook import services as log

from .backup_site import dump, make_site, tree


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


def run(**options) -> str:
    out = io.StringIO()
    call_command("backup", stdout=out, stderr=out, **options)
    return out.getvalue()


def archives(folder) -> list[str]:
    return sorted(p.name for p in Path(folder).iterdir())


def only_archive(settings) -> Path:
    (path,) = Path(settings.BACKUP_DIR).iterdir()
    return path


def test_the_archive_holds_the_whole_database_and_every_file(live, media, settings, tmp_path):
    before = dump(live)

    said = run()

    path = only_archive(settings)
    assert backup.ARCHIVE_NAME.match(path.name) and str(path) in said and "verified" in said
    with zipfile.ZipFile(path) as archive:
        archive.extractall(tmp_path / "out")
        manifest = json.loads(archive.read("manifest.json"))
    assert dump(tmp_path / "out" / "db.sqlite3") == before == dump(live)
    assert any("Kanat ölçüsü: ığüşöç İ" in line for line in before)
    assert tree(tmp_path / "out" / "media") == tree(media) and len(tree(media)) == 2
    assert manifest["migrations"]["logbook"] and manifest["missing"] == []
    assert set(manifest["files"]) == {"db.sqlite3", *(f"media/{n}" for n in tree(media))}


def test_every_column_that_names_a_file_is_known():
    """A new kind of upload must register its paths, or a backup would not miss its files."""
    assert set(path_columns()) == {
        ("logbook_logimage", "file"),
        ("logbook_logimage", "thumb"),
        ("inventory_partimage", "file"),
        ("inventory_partimage", "thumb"),
        ("inventory_partdocument", "file"),
    }


def test_a_copy_made_while_someone_writes_is_whole(live, tmp_path):
    """Each transaction writes a pair; a torn copy would hold half of one."""
    with closing(sqlite3.connect(live)) as db:
        db.execute("CREATE TABLE a (n INTEGER, filler TEXT)")
        db.execute("CREATE TABLE b (n INTEGER, filler TEXT)")
        db.commit()
    stop, failed, written = threading.Event(), [], []

    def write():
        try:
            with closing(sqlite3.connect(live, timeout=30)) as db:
                while not stop.is_set():
                    with db:
                        db.execute("INSERT INTO a VALUES (1, ?)", ("x" * 5000,))
                        db.execute("INSERT INTO b VALUES (1, ?)", ("x" * 5000,))
                    written.append(1)
        except sqlite3.Error as error:
            failed.append(error)

    writer = threading.Thread(target=write)
    writer.start()
    counts = []
    try:
        for n in range(8):
            copy = tmp_path / f"copy{n}.sqlite3"
            backup.copy_database(live, copy)
            backup.check_database(copy)
            with closing(sqlite3.connect(copy)) as db:
                pair = [db.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in "ab"]
            assert pair[0] == pair[1]
            counts.append(pair[0])
            time.sleep(0.02)
    finally:
        stop.set()
        writer.join()
    assert not failed and counts[-1] > counts[0] and len(written) >= counts[-1]


def test_a_missing_file_keeps_the_archive_and_the_old_ones(live, media, settings):
    lost = next(p for p in media.rglob("*_t.webp"))
    lost.unlink()
    folder = Path(settings.BACKUP_DIR)
    folder.mkdir()
    old = folder / "uav-hub-20200101T000000Z.zip"
    old.write_bytes(b"old")

    with pytest.raises(CommandError, match="1 files that the database names were already missing"):
        run(keep=1, keep_months=0)

    assert old.exists() and len(archives(folder)) == 2
    manifest = backup.verify(folder / archives(folder)[-1])
    assert manifest["missing"] == [lost.relative_to(media).as_posix()]


def test_an_upload_refused_during_the_copy_is_left_out(live, media, settings, monkeypatch):
    ghost = media / "log" / "ghost.webp"
    ghost.write_bytes(b"x")
    real = backup._add

    def add(archive, name, source, compress):
        if name.endswith("ghost.webp"):
            source.unlink()
        return real(archive, name, source, compress)

    monkeypatch.setattr(backup, "_add", add)
    run()
    assert "media/log/ghost.webp" not in backup.verify(only_archive(settings))["files"]


# --- a damaged archive is never taken for a backup --------------------------------------------


@pytest.fixture
def archive(live, settings) -> Path:
    run()
    return only_archive(settings)


def rewrite(path: Path, change) -> None:
    """The archive again, with `change(name, data)` giving [(name, data)] for each file."""
    with zipfile.ZipFile(path) as old:
        files = [(n, old.read(n)) for n in old.namelist()]
    with zipfile.ZipFile(path, "w") as new:
        for name, data in files:
            for pair in change(name, data):
                new.writestr(*pair)


def test_a_flipped_byte_is_found(archive):
    data = bytearray(archive.read_bytes())
    data[len(data) // 2] ^= 0xFF
    archive.write_bytes(data)
    with pytest.raises(backup.BackupError, match="damaged"):
        backup.verify(archive)


def test_a_cut_archive_is_found(archive):
    archive.write_bytes(archive.read_bytes()[:-200])
    with pytest.raises(backup.BackupError, match="damaged"):
        backup.verify(archive)


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda n, d: [] if n.endswith("_t.webp") else [(n, d)], "not the ones"),
        (lambda n, d: [(n, d), ("extra", b"")] if n == "db.sqlite3" else [(n, d)], "not the ones"),
        (lambda n, d: [] if n == "manifest.json" else [(n, d)], "no readable manifest"),
        (lambda n, d: [(n, b"{}" if n == "manifest.json" else d)], "no readable manifest"),
        (lambda n, d: [(n, d + b"x" if n.endswith("_t.webp") else d)], "_t.webp .* damaged"),
    ],
    ids=["file lost", "file added", "no manifest", "empty manifest", "content changed"],
)
def test_an_archive_that_does_not_match_its_manifest(archive, change, message):
    rewrite(archive, change)
    with pytest.raises(backup.BackupError, match=message):
        backup.verify(archive)


def test_an_archive_that_fails_its_check_gets_no_name(live, settings, monkeypatch):
    def refuse(path):
        raise backup.BackupError("db.sqlite3 in the archive is damaged.")

    monkeypatch.setattr(backup, "verify", refuse)
    with pytest.raises(CommandError, match="damaged"):
        run()
    assert archives(settings.BACKUP_DIR) == []


def test_a_damaged_database_is_not_backed_up(live, settings):
    data = bytearray(live.read_bytes())
    data[4096 * 3 : 4096 * 9] = b"\x55" * (4096 * 6)
    live.write_bytes(data)
    with pytest.raises(CommandError, match="database"):
        run()
    assert archives(settings.BACKUP_DIR) == []


def test_a_database_that_stays_locked_is_given_up(live, settings, monkeypatch):
    monkeypatch.setattr(backup, "LOCK_WAIT", 0)
    with closing(sqlite3.connect(live, isolation_level=None)) as other:
        other.execute("BEGIN EXCLUSIVE")
        with pytest.raises(CommandError, match="stayed locked"):
            run()
    assert archives(settings.BACKUP_DIR) == []


# --- a full disk, an interruption ---------------------------------------------------------------


@pytest.fixture
def older(live, settings) -> str:
    folder = Path(settings.BACKUP_DIR)
    folder.mkdir()
    (folder / "uav-hub-20200101T000000Z.zip").write_bytes(b"old")
    return "uav-hub-20200101T000000Z.zip"


def test_too_little_room_stops_before_anything_is_written(older, settings, monkeypatch):
    usage = type("Usage", (), {"free": 1000})
    monkeypatch.setattr(backup.shutil, "disk_usage", lambda folder: usage)
    with pytest.raises(CommandError, match="Not enough room"):
        run(keep=1, keep_months=0)
    assert archives(settings.BACKUP_DIR) == [older]


@pytest.mark.parametrize(
    "error, raised, message",
    [
        (OSError(errno.ENOSPC, "No space left"), CommandError, "the disk is full"),
        (sqlite3.OperationalError("database or disk is full"), CommandError, "disk is full"),
        (KeyboardInterrupt(), KeyboardInterrupt, "^$"),
    ],
    ids=["disk full", "disk full in SQLite", "Ctrl+C"],
)
def test_a_failure_half_way_leaves_only_the_old_archives(
    older, settings, monkeypatch, error, raised, message
):
    real = backup._add

    def add(archive, name, source, compress):
        if name.startswith("media/"):
            raise error
        return real(archive, name, source, compress)

    monkeypatch.setattr(backup, "_add", add)
    with pytest.raises(raised, match=message):
        run(keep=1, keep_months=0)
    assert archives(settings.BACKUP_DIR) == [older]


def test_what_a_power_cut_left_is_removed_a_day_later(live, settings):
    folder = Path(settings.BACKUP_DIR)
    for name in (".partial-old", ".partial-new", "holiday"):
        (folder / name).mkdir(parents=True)
        (folder / name / "db.sqlite3").write_bytes(b"x")
    two_days_ago = time.time() - 2 * 24 * 3600
    os.utime(folder / ".partial-old", (two_days_ago, two_days_ago))
    os.utime(folder / "holiday", (two_days_ago, two_days_ago))

    run()

    assert archives(folder)[:2] == [".partial-new", "holiday"] and len(archives(folder)) == 3


# --- which archives stay -------------------------------------------------------------------------


def _at(year, month, day, hour=12):
    at = datetime(year, month, day, hour, tzinfo=UTC)
    return at, Path(f"uav-hub-{at:%Y%m%dT%H%M%SZ}.zip")


def test_the_newest_and_one_a_month_stay():
    now = datetime(2027, 2, 20, 13, tzinfo=UTC)
    daily = [_at(2027, 2, day) for day in range(20, 8, -1)]  # 12 of them
    january = [_at(2027, 1, 31), _at(2027, 1, 30)]
    september = [_at(2026, 9, 5), _at(2026, 9, 1)]
    august = [_at(2026, 8, 30)]

    gone = backup.surplus([*daily, *january, *september, *august], now, 10, 6)

    # The 10 newest stay, then the newest of January and September; August is 7 months back.
    assert gone == [p for _, p in [*daily[10:], january[1], september[1], *august]]
    assert backup.surplus(daily[:10], now, 10, 6) == []


def test_only_our_own_archives_are_removed(older, settings):
    folder = Path(settings.BACKUP_DIR)
    (folder / "notes.zip").write_bytes(b"mine")
    said = run(keep=1, keep_months=0)
    assert f"Removed the old archive {older}" in said
    left = archives(folder)
    assert "notes.zip" in left and older not in left and len(left) == 2


# --- where it may write -------------------------------------------------------------------------


def test_folders_that_are_refused(live, media, settings):
    base = Path(settings.BASE_DIR)
    for folder in (base, base / "data", base / "var" / ".." / "docs"):
        with pytest.raises(CommandError, match="inside the code repository"):
            run(to=str(folder))
    for folder in (media, media / "log", settings.STATIC_ROOT):
        with pytest.raises(CommandError, match="files the site serves"):
            run(to=str(folder))
    file = media.parent / "file"
    file.write_text("x")
    with pytest.raises(CommandError, match="not a folder"):
        run(to=str(file))


def test_the_default_folder_is_ignored_by_git():
    from django.conf import settings

    ignored = (Path(settings.BASE_DIR) / ".gitignore").read_text(encoding="utf-8").splitlines()
    assert "/var/" in ignored
    assert backup.check_target(Path(settings.VAR_DIR) / "backups")


@pytest.mark.parametrize("options", [{"keep": 0}, {"keep_months": -1}])
def test_it_never_agrees_to_keep_nothing(live, settings, options):
    with pytest.raises(CommandError, match="must be at least"):
        run(**options)


def test_another_database_is_refused_with_the_way_out(monkeypatch, tmp_path):
    monkeypatch.setattr(connections["default"], "vendor", "postgresql")
    with pytest.raises(CommandError, match="pg_dump"):
        call_command("backup", to=str(tmp_path / "b"))
    assert not (tmp_path / "b").exists()


def test_no_database_is_an_answer_not_a_crash(monkeypatch, tmp_path):
    monkeypatch.setattr(connections["default"], "vendor", "sqlite")
    monkeypatch.setitem(
        connections["default"].settings_dict, "NAME", str(tmp_path / "none.sqlite3")
    )
    with pytest.raises(CommandError, match="There is no database"):
        call_command("backup", to=str(tmp_path / "b"))
