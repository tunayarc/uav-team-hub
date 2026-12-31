"""`backup` and `restore_backup` on PostgreSQL: python tools/postgres_tests.py

The backup runs as the site's database user, which may only read here; the restore as the
owner, into a new database.
"""

import io
import json
import os
import shutil
import sqlite3
import subprocess
import uuid
import zipfile
from contextlib import closing
from pathlib import Path

import psycopg
import pytest
from django.core.management import CommandError, call_command
from django.db import connection
from django.test import Client

from core import backup, move, pgtools
from logbook.models import LogEntry

from .backup_site import tree
from .production import good_env, run

SITE = os.environ.get("TEST_SITE_USER", "")
pytestmark = [
    pytest.mark.skipif(not SITE, reason="needs PostgreSQL and its two users"),
    pytest.mark.django_db(transaction=True),
]


def _open(database, **other) -> psycopg.Connection:
    ours = connection.settings_dict
    params = {"host": ours["HOST"], "port": ours["PORT"], "user": ours["USER"]}
    params |= {"password": ours["PASSWORD"], "dbname": database}
    return psycopg.connect(**(params | other), autocommit=True)


def _rows(database) -> dict[str, list[str]]:
    """Every row of every table as text, but for sessions and counters."""
    with closing(_open(database)) as db:
        names = [
            r[0] for r in db.execute("SELECT tablename FROM pg_tables WHERE schemaname='public'")
        ]
        return {
            name: sorted(r[0] for r in db.execute(f'SELECT t::text FROM "{name}" t'))
            for name in names
            if name not in pgtools.without_rows()
        }


@pytest.fixture
def site(entry, member, settings, tmp_path, two_databases, fresh, monkeypatch):
    """An entry with a photo, and somebody signed in."""
    # Migrating an empty file takes seconds; test_the_job_… does it for real.
    monkeypatch.setattr(move, "new_sqlite", lambda file: shutil.copy(fresh, file))
    Client().force_login(member)
    settings.BACKUP_DIR = tmp_path / "backups"
    return entry


@pytest.fixture
def archive(site, settings) -> Path:
    call_command("backup", stdout=io.StringIO())
    (path,) = Path(settings.BACKUP_DIR).iterdir()
    return path


@pytest.fixture
def new_database(as_owner):
    name = f"test_restored_{uuid.uuid4().hex[:8]}"
    with as_owner(), closing(_open("postgres")) as db:
        db.execute(f"CREATE DATABASE {name} TEMPLATE template0")
    yield name
    with as_owner(), closing(_open("postgres")) as db:
        db.execute(f"DROP DATABASE {name} WITH (FORCE)")


def restore(archive, folder, **options) -> str:
    out = io.StringIO()
    call_command("restore_backup", str(archive), to=str(folder), stdout=out, stderr=out, **options)
    return out.getvalue()


def test_a_round_trip_gives_the_same_site(archive, media, new_database, as_owner, tmp_path):
    here = connection.settings_dict["NAME"]
    before = _rows(here)
    with zipfile.ZipFile(archive) as file:
        manifest = json.loads(file.read("manifest.json"))
        assert set(file.namelist()) == {
            "database.dump",
            "db.sqlite3",
            "manifest.json",
            *(f"media/{n}" for n in tree(media)),
        }

    with as_owner():
        said = restore(archive, tmp_path / "new", database=new_database)
        after = _rows(new_database)
        with closing(_open(new_database)) as db:
            for table in pgtools.without_rows():
                assert db.execute(f"SELECT count(*) FROM {table}").fetchone() == (0,)
            # The next id goes on where the old site stopped.
            (last,) = db.execute(
                "SELECT nextval(pg_get_serial_sequence('logbook_logentry', 'id'))"
            ).fetchone()

    assert after == before and any("ığüşöç İ" in r for r in after["logbook_logentry"])
    assert manifest["rows"] == {name: len(rows) for name, rows in before.items()}
    assert last > LogEntry.objects.latest("pk").pk
    assert tree(tmp_path / "new" / "media") == tree(media) and len(tree(media)) == 2
    assert [p.name for p in (tmp_path / "new").iterdir()] == ["media"]  # no second copy left
    assert new_database in said and "db_privileges" in said
    assert connection.settings_dict["PASSWORD"] not in said


def test_what_is_saved_during_the_backup_stays_out(
    site, settings, monkeypatch, new_database, as_owner, tmp_path
):
    """The rows counted and the rows dumped are from one moment, or the restore would fail."""
    real, here = pgtools._run, connection.settings_dict["NAME"]

    def busy(name, *args):
        if name == "pg_dump":
            with closing(_open(here)) as other:
                other.execute("UPDATE logbook_logentry SET title = 'Later'")
                other.execute("INSERT INTO auth_group (name) VALUES ('Later')")
        return real(name, *args)

    with monkeypatch.context() as patch:
        patch.setattr(pgtools, "_run", busy)
        call_command("backup", stdout=io.StringIO())
    (path,) = Path(tmp_path / "backups").iterdir()
    with as_owner():
        restore(path, tmp_path / "new", database=new_database)
        rows = _rows(new_database)
    assert not any("Later" in row for row in rows["logbook_logentry"] + rows["auth_group"])
    assert LogEntry.objects.get().title == "Later"
    # The SQLite copy was written after that change, and is from the same moment all the same.
    with zipfile.ZipFile(path) as file:
        file.extract("db.sqlite3", tmp_path)
    with closing(sqlite3.connect(tmp_path / "db.sqlite3")) as db:
        ((title,),) = db.execute("SELECT title FROM logbook_logentry").fetchall()
        assert title != "Later" and db.execute("SELECT * FROM auth_group").fetchall() == []


def test_the_archive_opens_without_postgresql(archive, media, member, tmp_path):
    """On a laptop: only the code, an SQLite DATABASE_URL and the archive (D105)."""
    folder = tmp_path / "laptop"
    env = {"SITE_ENV": "local", "SECRET_KEY": "x", "VAR_DIR": str(tmp_path), "DEBUG": "True"}
    env["DATABASE_URL"] = f"sqlite:///{(tmp_path / 'none.sqlite3').as_posix()}"
    done = run(env, "manage.py", "restore_backup", str(archive), "--to", str(folder))
    assert done.returncode == 0, done.stderr
    assert sorted(p.name for p in folder.iterdir()) == ["db.sqlite3", "media"]
    assert tree(folder / "media") == tree(media)

    env |= dict(line.split("=", 1) for line in done.stdout.splitlines() if "=" in line)
    look = (
        "from django.test import Client; from accounts.models import User;"
        "from logbook.models import LogEntry; from django.conf import settings;"
        "from django.core.files.storage import default_storage;"
        "settings.ALLOWED_HOSTS = ['testserver']; c = Client();"
        f"u = User.objects.get(email={member.email!r}); c.force_login(u);"
        "r = c.get('/log/'); e = LogEntry.objects.get();"
        "print(r.status_code, e.title in r.content.decode(),"
        " default_storage.exists(e.images.get().file),"
        " u.has_usable_password())"
    )
    seen = run(env, "manage.py", "shell", "-v0", "-c", look)
    assert seen.stdout.split() == ["200", "True", "True", "True"], seen.stderr


def test_without_the_copy_the_archive_is_kept(
    site, settings, monkeypatch, new_database, as_owner, tmp_path
):
    """A server must not go without backups because its SQLite copy fails."""

    def refuse(file):
        raise move.MoveError("no room for it.")

    monkeypatch.setattr(move, "new_sqlite", refuse)
    old = settings.BACKUP_DIR / "uav-hub-20200101T000000Z.zip"
    old.parent.mkdir()
    old.write_bytes(b"old")
    with pytest.raises(CommandError, match="has no SQLite copy: no room for it"):
        call_command("backup", stdout=io.StringIO(), keep=1, keep_months=0)
    (made,) = (p for p in settings.BACKUP_DIR.iterdir() if p != old)
    assert old.exists() and list(backup.verify(made)["files"])[0] == "database.dump"
    with as_owner():
        assert new_database in restore(made, tmp_path / "new", database=new_database)


def test_the_job_runs_with_only_its_own_settings(site, media, tmp_path):
    """As the user who makes the backups: signed in with a password, no other secret."""
    ours = connection.settings_dict
    full = good_env(tmp_path)
    env = {name: full[name] for name in ("SITE_ENV", "VAR_DIR", "BACKUP_DIR")} | {
        "COMMANDS_ONLY": "True",
        "DATABASE_URL": f"postgres://{SITE}:{ours['PASSWORD']}@{ours['HOST']}:{ours['PORT']}"
        f"/{ours['NAME']}",
        "MEDIA_ROOT": str(media),
        "POSTGRESQL_BIN": os.environ["POSTGRESQL_BIN"],
    }
    done = run(env, "manage.py", "backup")
    assert done.returncode == 0, done.stderr
    (path,) = (tmp_path / "backups").iterdir()
    manifest = backup.verify(path)
    assert manifest["rows"]["logbook_logentry"] == 1 and "db.sqlite3" in manifest["files"]
    assert ours["PASSWORD"] not in done.stdout + done.stderr


def test_the_password_is_on_no_command_line(site, monkeypatch):
    lines, real = [], subprocess.run

    def watch(command, **options):
        lines.append(command)
        return real(command, **options)

    monkeypatch.setattr(subprocess, "run", watch)
    call_command("backup", stdout=io.StringIO())
    assert sum("pg_" in Path(line[0]).name for line in lines) == 2
    assert not any(connection.settings_dict["PASSWORD"] in part for line in lines for part in line)


def test_a_dump_cut_short_is_no_backup(site, settings, monkeypatch):
    real = pgtools._run

    def cut(name, *args):
        real(name, *args)
        if name == "pg_dump":
            (target,) = (a.split("=", 1)[1] for a in args if a.startswith("--file="))
            whole = Path(target).read_bytes()
            Path(target).write_bytes(whole[: len(whole) // 2])

    monkeypatch.setattr(pgtools, "_run", cut)
    with pytest.raises(CommandError, match="pg_restore failed"):
        call_command("backup")
    assert list(Path(settings.BACKUP_DIR).iterdir()) == []


def test_missing_programs_are_named(site, settings, tmp_path):
    settings.POSTGRESQL_BIN = str(tmp_path)
    with pytest.raises(CommandError, match="There is no pg_dump in"):
        call_command("backup")


def test_a_wrong_password_is_an_answer(site, monkeypatch):
    monkeypatch.setitem(connection.settings_dict, "PASSWORD", "not-the-password")
    connection.close()
    with pytest.raises(CommandError, match="No archive was made") as refused:
        call_command("backup")
    assert "not-the-password" not in str(refused.value)
    monkeypatch.undo()
    connection.close()


# --- refused ----------------------------------------------------------------------------------


def test_a_database_with_something_in_it_is_refused(archive, as_owner, tmp_path):
    here = connection.settings_dict["NAME"]
    before = _rows(here)
    with as_owner(), pytest.raises(CommandError, match="is not empty"):
        restore(archive, tmp_path / "new", database=here)
    assert _rows(here) == before and not (tmp_path / "new").exists()


def test_an_administrator_is_refused(archive, new_database, monkeypatch, tmp_path):
    monkeypatch.setitem(connection.settings_dict, "USER", "postgres")
    monkeypatch.setitem(connection.settings_dict, "PASSWORD", os.environ["TEST_ADMIN_PASSWORD"])
    with pytest.raises(CommandError, match="administrator of PostgreSQL"):
        restore(archive, tmp_path / "new", database=new_database)


def test_it_asks_for_a_database(archive, tmp_path):
    with pytest.raises(CommandError, match="give its name with --database"):
        restore(archive, tmp_path / "new")
    with pytest.raises(CommandError, match="cannot be opened"):
        restore(archive, tmp_path / "new", database="not_there")


def test_too_few_rows_are_found(archive, new_database, as_owner, monkeypatch, tmp_path):
    real = pgtools.load

    def expect_more(source, database, expected, columns):
        return real(source, database, expected | {"logbook_logentry": 2}, columns)

    monkeypatch.setattr(pgtools, "load", expect_more)
    with as_owner(), pytest.raises(CommandError, match="logbook_logentry has 1 rows, not 2"):
        restore(archive, tmp_path / "new", database=new_database)
    assert not (tmp_path / "new").exists()
