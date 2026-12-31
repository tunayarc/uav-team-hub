"""`restore_backup`: a backup nobody has restored is not a backup."""

import io
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import environ
import pytest
from django.conf import settings as django_settings
from django.core.management import CommandError, call_command
from django.db import connection

from core import backup

from .backup_site import dump, tree
from .production import SECRET, run


@pytest.fixture
def archive(live, settings) -> Path:
    call_command("backup", stdout=io.StringIO())
    (path,) = Path(settings.BACKUP_DIR).iterdir()
    return path


def restore(archive, folder) -> str:
    out = io.StringIO()
    call_command("restore_backup", str(archive), to=str(folder), stdout=out, stderr=out)
    return out.getvalue()


@pytest.mark.parametrize("exists", [False, True], ids=["new folder", "empty folder"])
def test_a_round_trip_gives_the_same_site(archive, live, media, tmp_path, exists):
    folder = tmp_path / "Geri yükleme ığ 1"
    if exists:
        folder.mkdir()
    before = (dump(live), tree(media))

    said = restore(archive, folder)

    assert (dump(folder / "db.sqlite3"), tree(folder / "media")) == before
    assert (dump(live), tree(media)) == before  # the live site is as it was
    assert any("Kanat ölçüsü: ığüşöç İ" in line for line in before[0]) and len(before[1]) == 2
    if os.name == "posix":  # the site writes them, and the backup's user reads as its group
        modes = {p.is_dir(): p.stat().st_mode & 0o777 for p in (folder / "media").rglob("*")}
        assert modes == {True: 0o750, False: 0o640}
        assert (folder / "media").stat().st_mode & 0o777 == 0o750
    # The two lines for .env lead to the restored site.
    lines = dict(line.split("=", 1) for line in said.splitlines() if "=" in line)
    assert Path(environ.Env.db_url_config(lines["DATABASE_URL"])["NAME"]) == folder / "db.sqlite3"
    assert Path(lines["MEDIA_ROOT"]) == folder / "media"
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith(".partial")] == []


def test_a_restored_site_can_be_backed_up_again(archive, tmp_path, settings, monkeypatch):
    folder = tmp_path / "again"
    restore(archive, folder)
    monkeypatch.setattr(backup, "database_path", lambda: folder / "db.sqlite3")
    settings.MEDIA_ROOT = folder / "media"
    settings.BACKUP_DIR = tmp_path / "second"
    call_command("backup", stdout=io.StringIO())
    (second,) = settings.BACKUP_DIR.iterdir()
    assert backup.verify(second)["files"].keys() == backup.verify(archive)["files"].keys()


@pytest.mark.parametrize("closed", ["backups", "target"])
def test_a_folder_of_another_user_is_named_without_a_traceback(archive, tmp_path, closed):
    """E.g. the owner of the tables and an archive that only uavhub-backup may read."""
    (tmp_path / "target").mkdir()
    env = {"SITE_ENV": "local", "SECRET_KEY": SECRET, "VAR_DIR": str(tmp_path / "v")}
    env["DATABASE_URL"] = f"sqlite:///{(tmp_path / 'other.sqlite3').as_posix()}"
    program = ("core/tests/closed.py", str(tmp_path / closed), "manage.py", "restore_backup")
    done = run(env, *program, str(archive), "--to", str(tmp_path / "target/site"))
    assert done.returncode != 0 and "Permission denied" in done.stderr, done.stderr
    assert "Traceback" not in done.stderr and closed in done.stderr


def test_a_folder_with_anything_in_it_is_refused(archive, live, tmp_path):
    before = live.read_bytes()
    with pytest.raises(CommandError, match="not empty"):
        restore(archive, live.parent)
    assert live.read_bytes() == before and tree(live.parent).keys() == {"db.sqlite3"}


def test_the_code_repository_and_the_uploads_are_refused(archive, media):
    with pytest.raises(CommandError, match="inside the code repository"):
        restore(archive, Path(django_settings.BASE_DIR) / "restored")
    with pytest.raises(CommandError, match="files the site serves"):
        restore(archive, media / "restored")


@pytest.mark.parametrize(
    "name", ["media/../../evil.txt", "/evil.txt", "media/C:/evil.txt", "media/a\\..\\evil", "evil"]
)
def test_a_path_that_leaves_the_folder_is_refused(archive, tmp_path, name):
    """The manifest agrees, so only the check of the path stands in the way."""
    import hashlib
    import json

    with zipfile.ZipFile(archive) as old:
        files = {n: old.read(n) for n in old.namelist()}
    manifest = json.loads(files["manifest.json"])
    digest = hashlib.sha256(b"x").hexdigest()
    manifest["files"][name] = {"size": 1, "sha256": digest}
    files["manifest.json"] = json.dumps(manifest).encode()
    crafted = tmp_path / "crafted.zip"
    with zipfile.ZipFile(crafted, "w") as new:
        for key, data in files.items():
            new.writestr(key, data)
        info = zipfile.ZipInfo("x")
        info.filename = name  # as written: ZipInfo itself would tidy it
        new.writestr(info, b"x")

    with pytest.raises(CommandError, match="refused path|not the ones"):
        restore(crafted, tmp_path / "out")
    assert not (tmp_path / "out").exists() and not list(tmp_path.rglob("evil*"))


def test_a_damaged_archive_restores_nothing(archive, tmp_path):
    data = bytearray(archive.read_bytes())
    data[len(data) // 2] ^= 0xFF
    archive.write_bytes(data)
    with pytest.raises(CommandError, match="damaged"):
        restore(archive, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_a_failure_half_way_leaves_no_folder(archive, tmp_path, monkeypatch):
    def full(*args):
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(backup, "_unpack", full)
    with pytest.raises(CommandError, match="the disk is full"):
        restore(archive, tmp_path / "out")
    assert not (tmp_path / "out").exists()
    assert [p.name for p in tmp_path.iterdir() if p.name.startswith(".partial")] == []


def test_files_missing_at_the_time_are_named(live, media, settings, tmp_path):
    lost = next(p for p in media.rglob("*_t.webp"))
    lost.unlink()
    with pytest.raises(CommandError, match="already missing"):
        call_command("backup", stdout=io.StringIO(), stderr=io.StringIO())
    (path,) = Path(settings.BACKUP_DIR).iterdir()
    assert f"missing when the backup was made: {lost.relative_to(media).as_posix()}" in restore(
        path, tmp_path / "out"
    )


def test_an_sqlite_archive_needs_no_database(archive, tmp_path):
    with pytest.raises(CommandError, match="leave out --database"):
        call_command("restore_backup", str(archive), to=str(tmp_path / "n"), database="uavhub_new")
    assert not (tmp_path / "n").exists()


@pytest.mark.skipif(connection.vendor == "postgresql", reason="about other databases")
def test_a_postgresql_archive_needs_postgresql():
    with pytest.raises(backup.BackupError, match="names another kind of "):
        backup._needs({"format": 2, "files": {"database.dump": {}}}, None)


def test_it_works_with_no_database_at_all(archive, tmp_path):
    """After a lost laptop there is only the code, a new .env and the archive."""
    gone = tmp_path / "gone" / "db.sqlite3"
    done = subprocess.run(
        [sys.executable, "manage.py", "restore_backup", str(archive), "--to", str(tmp_path / "n")],
        cwd=django_settings.BASE_DIR,
        env={
            **os.environ,
            "DATABASE_URL": f"sqlite:///{gone.as_posix()}",
            "SECRET_KEY": "x",
            "PYTHONUTF8": "1",
        },
        capture_output=True,
        encoding="utf-8",
        timeout=60,
    )
    assert done.returncode == 0, done.stderr
    assert (tmp_path / "n" / "db.sqlite3").is_file() and not gone.exists()
