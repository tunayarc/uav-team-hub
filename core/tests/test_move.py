"""`move_database`: every row arrives as it was, or nothing changes.

The rules are tested between two SQLite files, on any computer. The real way, to PostgreSQL
and back, runs with `python tools/postgres_tests.py`.
"""

import io
import os
import shutil
import sqlite3
import subprocess
import sys
import uuid
from contextlib import closing
from pathlib import Path

import psycopg
import pytest
from django.conf import settings
from django.core.management import CommandError, call_command
from django.db import connection, connections
from django.db.backends.base.base import BaseDatabaseWrapper

from audit.models import AuditEvent
from core import move
from core.backup import named_files
from logbook import services as log
from logbook.models import LogEntry, MeasurementType

SITE = os.environ.get("TEST_SITE_USER", "")
S, T = move.SOURCE, move.TARGET
DATA = settings.BASE_DIR / "data"


def migrate(url: str, var: Path) -> None:
    """`migrate` and `createcachetable` on another database, as an admin runs them."""
    env = os.environ | {"DATABASE_URL": url, "VAR_DIR": str(var), "SITE_ENV": "local"}
    for command in ("migrate", "createcachetable"):
        done = subprocess.run(
            [sys.executable, "manage.py", command, "-v0"],
            cwd=settings.BASE_DIR,
            env=env,
            capture_output=True,
            encoding="utf-8",
        )
        assert done.returncode == 0, done.stderr


@pytest.fixture(scope="module")
def fresh(tmp_path_factory) -> Path:
    """An SQLite file as a new `migrate` leaves it."""
    folder = tmp_path_factory.mktemp("fresh")
    migrate(f"sqlite:///{(folder / 'fresh.sqlite3').as_posix()}", folder)
    return folder / "fresh.sqlite3"


@pytest.fixture
def full(entry, member, admin_user, fresh):
    """A site in use: the model, the seed, the rules, an entry with a photo, a deleted one."""
    if not MeasurementType.objects.exists():  # emptied by an earlier test that commits
        with closing(sqlite3.connect(fresh)) as db:
            db.row_factory = sqlite3.Row
            for row in db.execute("SELECT * FROM logbook_measurementtype ORDER BY id"):
                MeasurementType.objects.create(**{k: v for k, v in dict(row).items() if k != "id"})
    out = io.StringIO()
    call_command("import_model", str(DATA / "model.json"), stdout=out)
    call_command("import_seed", str(DATA / "seed_state.json"), stdout=out)
    call_command(
        "import_rules", str(DATA / "rules/2026-v7.json"), actor=admin_user.email, stdout=out
    )
    gone = log.create_entry(member, {"date": entry.date, "type": "issue", "title": "Silinen İş"})
    log.delete_entry(member, gone.pk, reason="yanlış")
    return entry


@pytest.fixture
def two_databases(db, monkeypatch):
    """Django's tests refuse a database that joins later; let the two of the move in."""
    guarded = BaseDatabaseWrapper.ensure_connection

    def ensure(self):
        if self.alias not in (S, T):
            guarded(self)
        elif self.connection is None:
            self.connect()

    monkeypatch.setattr(BaseDatabaseWrapper, "ensure_connection", ensure)


# --- the rules, between two SQLite files --------------------------------------------------------


@pytest.fixture
def pair(full, fresh, two_databases, tmp_path):
    """(source file, target file), known as S and T."""
    if connection.vendor != "sqlite":
        pytest.skip("between two SQLite files")
    source, target = tmp_path / "source.sqlite3", tmp_path / "target.sqlite3"
    source.write_bytes(connection.connection.serialize())
    shutil.copy(fresh, target)
    move.connect(S, move.sqlite(source, read_only=True))
    move.connect(T, move.sqlite(target, read_only=False))
    yield source, target
    move.disconnect(S)
    move.disconnect(T)


def _sql(path, *statements) -> None:
    connections[S].close()
    connections[T].close()
    with closing(sqlite3.connect(path)) as db:
        for statement in statements:
            db.execute(statement)
        db.commit()


def _state(path) -> dict[str, list]:
    with closing(sqlite3.connect(path)) as db:
        names = [r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")]
        skip = {"django_session", "django_cache", "sqlite_sequence", "django_migrations"}
        return {
            n: sorted(map(repr, db.execute(f'SELECT * FROM "{n}"'))) for n in names if n not in skip
        }


def test_what_a_fresh_migrate_fills_is_known(fresh):
    filled = {name for name, rows in _state(fresh).items() if rows}
    assert filled == move.SEEDED


def test_everything_arrives_as_it_was(pair):
    source, target = pair
    before = source.read_bytes()
    rows = move.move(S, T)
    assert _state(target) == _state(source) and source.read_bytes() == before
    assert rows == sum(len(found) for found in _state(source).values()) > 700
    entries = LogEntry._base_manager.using(T)
    assert entries.filter(deleted_at__isnull=False, title="Silinen İş").count() == 1
    old = LogEntry._base_manager.using(S).get(title="Silinen İş")
    new = entries.get(pk=old.pk)
    assert (new.updated_at, new.created_at) == (old.updated_at, old.created_at)


def test_a_target_in_use_is_refused(pair):
    _, target = pair
    move.move(S, T)
    before = _state(target)
    with pytest.raises(move.MoveError, match="The target is in use"):
        move.move(S, T)
    assert _state(target) == before


@pytest.mark.parametrize(
    ("which", "statement", "message"),
    [
        (0, "DELETE FROM django_migrations WHERE app = 'score'", "another version"),
        (0, "INSERT INTO django_migrations (app, name, applied) VALUES ('x', 'y', 0)", "another"),
        (1, "DELETE FROM django_migrations WHERE name = '0004_scenarios'", "not up to date"),
        (0, "CREATE TABLE odd (id INTEGER)", "does not know: odd"),
        (0, "DROP TABLE score_scenariovalue", "no table score_scenariovalue"),
    ],
)
def test_databases_that_do_not_fit(pair, which, statement, message):
    before = _state(pair[1])
    _sql(pair[which], statement)
    with pytest.raises(move.MoveError, match=message):
        move.move(S, T)
    assert _state(pair[1]) == before


def test_a_row_that_is_refused_leaves_the_target_as_it_was(pair):
    source, target = pair
    before = _state(target)
    _sql(
        source,
        "PRAGMA ignore_check_constraints = ON",
        "UPDATE logbook_logentry SET type = 'nonsense' WHERE title = 'Silinen İş'",
    )
    with pytest.raises(move.MoveError, match=r"logbook_logentry, id \d+: the target refuses"):
        move.move(S, T)
    assert _state(target) == before


@pytest.mark.parametrize(
    ("statement", "message"),
    [
        ("UPDATE logbook_logentry SET title = title || ' ' WHERE id = 1", "title is not the same"),
        ("UPDATE audit_auditevent SET at = '2020-01-01 00:00:00' WHERE id = 3", "at is not the"),
        ("DELETE FROM audit_auditevent WHERE id = 5", "id 5 did not arrive"),
        ("INSERT INTO auth_group (id, name) VALUES (9, 'x')", "a row too many"),
    ],
)
def test_the_comparison_finds_one_changed_value(pair, statement, message):
    move.move(S, T)
    _sql(pair[1], statement)
    with pytest.raises(move.MoveError, match=message):
        move.compare(S, T)


@pytest.mark.skipif(connection.vendor != "sqlite", reason="about SQLite")
def test_the_command_needs_postgresql(db, tmp_path):
    with pytest.raises(CommandError, match="must name the PostgreSQL database"):
        call_command("move_database", target=str(tmp_path / "x.sqlite3"))


# --- to PostgreSQL and back ---------------------------------------------------------------------


postgresql = [
    pytest.mark.skipif(not SITE, reason="needs PostgreSQL and its two users"),
    pytest.mark.django_db(transaction=True),
]


def _admin(sql: str) -> None:
    ours = connection.settings_dict
    params = {"host": ours["HOST"], "port": ours["PORT"], "user": ours["USER"]}
    with closing(
        psycopg.connect(**params, password=ours["PASSWORD"], dbname="postgres", autocommit=True)
    ) as db:
        db.execute(sql)


@pytest.fixture
def second(as_owner, tmp_path):
    """A second, freshly migrated PostgreSQL database; inside, it is the default one."""
    ours, here = connection.settings_dict, connection.settings_dict["NAME"]
    name = f"test_moved_{uuid.uuid4().hex[:8]}"
    with as_owner():
        _admin(f"CREATE DATABASE {name} TEMPLATE template0")
        where = f"{ours['USER']}:{ours['PASSWORD']}@{ours['HOST']}:{ours['PORT']}"
        migrate(f"postgres://{where}/{name}", tmp_path)
        try:
            connection.close()
            ours["NAME"] = name
            yield here
        finally:
            connection.close()
            ours["NAME"] = here
            _admin(f"DROP DATABASE {name} WITH (FORCE)")


def _command(**options) -> str:
    out = io.StringIO()
    call_command("move_database", stdout=out, **options)
    return out.getvalue()


@pytest.fixture
def written(full, two_databases, as_owner, tmp_path) -> Path:
    """The PostgreSQL site as an SQLite file."""
    file = tmp_path / "Yedek ığ" / "back.sqlite3"
    with as_owner():
        assert "every value compared" in _command(target=str(file))
    assert [p.name for p in file.parent.iterdir()] == ["back.sqlite3"]
    return file


class TestPostgresql:
    pytestmark = postgresql

    def test_there_and_back(self, full, written, second, tmp_path, make_user):
        before = _state(written)
        assert len(before["logbook_logentry"]) > 5 and named_files(written)
        _command(source=str(written))
        assert _state(written) == before
        again = tmp_path / "again.sqlite3"
        _command(target=str(again))
        assert _state(again) == before

        # The first save after the move gets a new id, in the audit trail too.
        last = LogEntry._base_manager.latest("pk").pk, AuditEvent.objects.latest("pk").pk
        entry = log.create_entry(make_user(), {"date": full.date, "type": "issue", "title": "Neu"})
        assert entry.pk > last[0] and AuditEvent.objects.latest("pk").pk > last[1]
        with pytest.raises(CommandError, match="The target is in use"):
            _command(source=str(written))

    def test_a_text_postgresql_refuses(self, written, second):
        with closing(sqlite3.connect(written)) as db:
            ((pk,),) = db.execute("SELECT max(id) FROM logbook_logentry").fetchall()
            db.execute("UPDATE logbook_logentry SET text = ? WHERE id = ?", ("a\0b", pk))
            db.commit()
        with pytest.raises(CommandError, match=f"logbook_logentry, id {pk}: the target refuses"):
            _command(source=str(written))
        assert not LogEntry._base_manager.exists()

    def test_the_site_itself_may_not_move(self, two_databases, fresh):
        with pytest.raises(CommandError, match="Run this as uavhub_owner"):
            _command(source=str(fresh))

    def test_a_file_that_is_there_is_not_overwritten(self, tmp_path):
        (tmp_path / "x.sqlite3").write_text("mine")
        with pytest.raises(CommandError, match="exists already"):
            _command(target=str(tmp_path / "x.sqlite3"))
        assert (tmp_path / "x.sqlite3").read_text() == "mine"
        with pytest.raises(CommandError, match="inside the code repository"):
            _command(target=str(settings.BASE_DIR / "x.sqlite3"))
        with pytest.raises(CommandError, match="There is no file"):
            _command(source=str(tmp_path / "none.sqlite3"))
