"""Moves the whole site between SQLite and PostgreSQL, row by row (`move_database`, D104).

The source is only read. The target must be as a fresh `migrate` leaves it; its rows are
replaced in one transaction, with the ids, dates and deleted rows of the source, and every
value is then read back and compared before anything is kept.
"""

import os
import secrets
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.core.management.color import no_style
from django.db import DEFAULT_DB_ALIAS, Error, connections, transaction
from django.db.migrations.executor import MigrationExecutor
from django.db.migrations.recorder import MigrationRecorder

from .logs import clean, describe
from .pgtools import without_rows

SOURCE, TARGET = "move_source", "move_target"
# What a fresh `migrate` fills; core/tests/test_move.py compares it with one.
SEEDED = {
    "audit_auditevent",
    "auth_permission",
    "deadlines_deadline",
    "django_content_type",
    "logbook_measurementtype",
    "logbook_testrules",
    "rules_ruleguard",
    "score_basevalue",
}
BATCH = 500


class MoveError(RuntimeError):
    """What stopped the move, as a sentence for the person running the command."""


def sqlite(path: Path, *, read_only: bool) -> dict:
    """The settings of an SQLite file as a Django database."""
    name = f"{Path(path).resolve().as_uri()}?mode={'ro' if read_only else 'rw'}"
    return {"ENGINE": "django.db.backends.sqlite3", "NAME": name}


def connect(alias: str, database: dict) -> None:
    """Make a database known under `alias`, for this process."""
    disconnect(alias)
    # The settings of "default" stand beside it only because Django wants them there.
    full = connections.configure_settings({"default": {}, alias: dict(database)})
    connections.settings[alias] = full[alias]


def disconnect(alias: str) -> None:
    if alias in connections.settings:
        connections[alias].close()
        del connections[alias]
        del connections.settings[alias]


def _models() -> list:
    """Every table of the code, link tables too; who is signed in stays out."""
    return [
        model
        for model in apps.get_models(include_auto_created=True)
        if not model._meta.proxy
        and model._meta.managed
        and model._meta.db_table not in without_rows()
    ]


def _tables(alias: str) -> set[str]:
    return set(connections[alias].introspection.table_names())


def _applied(alias: str) -> set[tuple[str, str]]:
    return set(MigrationRecorder(connections[alias]).applied_migrations())


def _rows(model, alias: str) -> Iterator[tuple]:
    fields = [field.attname for field in model._meta.concrete_fields]
    rows = model._base_manager.using(alias).order_by("pk").values_list(*fields)
    return rows.iterator(chunk_size=BATCH)


def _check_versions(source: str, target: str) -> None:
    executor = MigrationExecutor(connections[target])
    if executor.migration_plan(executor.loader.graph.leaf_nodes()):
        raise MoveError("The target is not up to date. Run migrate and createcachetable on it.")
    if _applied(source) != _applied(target):
        raise MoveError(
            "The source belongs to another version of the site. Run the version that wrote it, "
            "bring it up to date there with migrate, and make a new backup."
        )
    known = {m._meta.db_table for m in _models()} | without_rows() | {"django_migrations"}
    for name, alias in (("source", source), ("target", target)):
        there = _tables(alias)
        if missing := sorted(known - there - without_rows()):
            raise MoveError(f"The {name} has no table {missing[0]}.")
        if unknown := sorted(there - known):
            raise MoveError(f"The {name} has a table the site does not know: {unknown[0]}.")


def _check_fresh(target: str) -> None:
    for model in _models():
        table = model._meta.db_table
        if table not in SEEDED and model._base_manager.using(target).exists():
            raise MoveError(
                f"The target is in use: {table} has rows. Only a new database can be filled; "
                "nothing was changed."
            )


def _check_owner(target: str) -> None:
    db = connections[target]
    if db.vendor != "postgresql":
        return
    with db.cursor() as cursor:
        cursor.execute(
            "SELECT current_user, pg_get_userbyid(relowner) FROM pg_class "
            "WHERE oid = 'audit_auditevent'::regclass"
        )
        ((me, owner),) = cursor.fetchall()
    if me != owner:
        raise MoveError(f"You are {me}. Run this as {owner}, the owner of the tables.")


def _empty(target: str) -> None:
    """The rows `migrate` put there. Plain SQL: the model of the audit trail refuses, and
    these events are replaced by the real ones in the same transaction."""
    db = connections[target]
    with db.cursor() as cursor:
        for model in _models():
            cursor.execute(f"DELETE FROM {db.ops.quote_name(model._meta.db_table)}")


def _copy(model, source: str, target: str) -> int:
    count = 0
    for row in model._base_manager.using(source).order_by("pk").iterator(chunk_size=BATCH):
        try:
            # raw: exactly these values, no "last changed now", no rule of a model's save()
            row.save_base(raw=True, force_insert=True, using=target)
        except (Error, ValueError) as error:  # e.g. a NUL in a text, which PostgreSQL refuses
            raise MoveError(
                f"{model._meta.db_table}, id {row.pk}: the target refuses this row: "
                f"{describe(error)}. Nothing was changed."
            ) from error
        count += 1
    return count


def compare(source: str, target: str) -> int:
    """Read every row on both sides and compare each value; the number of rows."""
    total = 0
    for model in _models():
        table = model._meta.db_table
        names = [field.attname for field in model._meta.concrete_fields]
        pk = names.index(model._meta.pk.attname)
        there = _rows(model, target)
        for ours in _rows(model, source):
            theirs = next(there, None)
            if theirs is None or ours[pk] != theirs[pk]:
                raise MoveError(f"{table}: the row with id {ours[pk]} did not arrive.")
            for name, a, b in zip(names, ours, theirs, strict=True):
                if a != b or type(a) is not type(b):
                    raise MoveError(f"{table}, id {ours[pk]}: {name} is not the same.")
            total += 1
        if next(there, None) is not None:
            raise MoveError(f"{table}: the target has a row too many.")
    return total


def move(source: str, target: str) -> int:
    """Fill `target` with everything in `source`; the number of rows, all compared."""
    _check_versions(source, target)
    _check_owner(target)
    into = connections[target]
    # A caller that holds a transaction has chosen its moment already (core/pgtools.py).
    choose = connections[source].vendor == "postgresql" and not connections[source].in_atomic_block
    with transaction.atomic(using=source), transaction.atomic(using=target):
        if choose:  # one moment for all tables
            with connections[source].cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        _check_fresh(target)
        _empty(target)
        for model in _models():
            _copy(model, source, target)
        with into.cursor() as cursor:  # the next new row gets the next free id
            for statement in into.ops.sequence_reset_sql(no_style(), _models()):
                cursor.execute(statement)
        into.check_constraints()
        return compare(source, target)


# --- a new SQLite file --------------------------------------------------------------------------


def new_sqlite(file: Path) -> None:
    """An SQLite file as a fresh `migrate` leaves it. In a process of its own: our migrations
    write to the default database, which here is the one we must only read."""
    keep = {n: v for n, v in os.environ.items() if n.upper() in ("PATH", "SYSTEMROOT")}
    file.touch(mode=0o600)
    with tempfile.TemporaryDirectory() as work:
        env = keep | {
            "SITE_ENV": "local",
            "SECRET_KEY": secrets.token_urlsafe(50),
            "DATABASE_URL": f"sqlite:///{file.as_posix()}",
            "VAR_DIR": work,
            "ALLOWED_HOSTS": "localhost",
            "PYTHONUTF8": "1",
        }
        for command in ("migrate", "createcachetable"):
            done = subprocess.run(
                [sys.executable, str(settings.BASE_DIR / "manage.py"), command, "-v", "0"],
                cwd=settings.BASE_DIR,
                env=env,
                capture_output=True,
                encoding="utf-8",
            )
            if done.returncode:
                last = (done.stderr.strip().splitlines() or ["no message"])[-1]
                raise MoveError(f"{command} failed on the new file: {clean(last)}")


def fill_sqlite(file: Path) -> int:
    """Everything in the site's database into a file that `new_sqlite` made."""
    connect(TARGET, sqlite(file, read_only=False))
    try:
        return move(DEFAULT_DB_ALIAS, TARGET)
    finally:
        disconnect(TARGET)
