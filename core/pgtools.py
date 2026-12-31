"""PostgreSQL's own tools, for backups: `pg_dump` and `pg_restore` (D103).

Both sign in the way the site does. The password goes to them in their environment, never on
a command line, where every user of the machine could read it.
"""

import os
import shutil
import subprocess
from collections.abc import Callable
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

import psycopg
from django.conf import settings
from django.db import connection, transaction

from .logs import clean

DUMP = "database.dump"
# Settings of the connection that may stand in DATABASE_URL, e.g. ?sslmode=require
PASSED_ON = ("sslmode", "sslrootcert", "sslcert", "sslkey", "service", "passfile")


class BackupError(RuntimeError):
    """What went wrong, as a sentence for the person running the command."""


def refused(error: OSError) -> str:
    """Why a file or folder cannot be used, e.g. because it belongs to another Linux user."""
    return f"{error.strerror or error}: {error.filename or 'a file'}."


def check_readable(path: Path) -> None:
    """Really open it. `Path.is_file()` raises or says False, depending on the Python (D107)."""
    try:
        with path.open("rb"):
            pass
    except OSError as error:
        raise BackupError(refused(error)) from None


@dataclass(frozen=True)
class Dumped:
    rows: dict[str, int]  # {table: rows}, from the same moment as the dump
    named: set[str]  # every stored file a row names
    migrations: dict[str, str]  # {app: its last migration}
    version: str


def without_rows() -> set[str]:
    """Tables whose rows stay out: who is signed in, and the counters of the limits."""
    caches = {cache["LOCATION"] for cache in settings.CACHES.values() if "LOCATION" in cache}
    return caches | {"django_session"}


def _environment() -> dict[str, str]:
    ours = connection.settings_dict
    found = {
        "PGHOST": ours.get("HOST"),
        "PGPORT": ours.get("PORT"),
        "PGUSER": ours.get("USER"),
        "PGPASSWORD": ours.get("PASSWORD"),
    }
    options = ours.get("OPTIONS") or {}
    found |= {f"PG{name.upper()}": options.get(name) for name in PASSED_ON}
    keep = {name: value for name, value in os.environ.items() if not name.startswith("PG")}
    return keep | {name: str(value) for name, value in found.items() if value}


def _run(name: str, *args: str) -> None:
    folder = settings.POSTGRESQL_BIN
    program = shutil.which(name, path=folder or None)
    if not program:
        where = f"in {folder} (POSTGRESQL_BIN)" if folder else "on this machine"
        raise BackupError(
            f"There is no {name} {where}. Install PostgreSQL's client programs, of the "
            "server's version or newer."
        )
    done = subprocess.run(
        [program, "--no-password", *args],
        env=_environment(),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    if done.returncode:
        # Only the first line: the ones after it can quote a row.
        first = next((line for line in done.stderr.splitlines() if "error:" in line), "")
        raise BackupError(f"{name} failed: {clean(first.split('error:', 1)[-1]).strip()}")


def _tables(cursor) -> list[str]:
    cursor.execute(
        "SELECT relname FROM pg_class WHERE relnamespace = current_schema()::regnamespace "
        "AND relkind IN ('r', 'p') ORDER BY relname"
    )
    return [name for (name,) in cursor.fetchall()]


def _count(cursor, tables: list[str]) -> dict[str, int]:
    rows = {}
    for table in tables:
        cursor.execute(f"SELECT count(*) FROM {connection.ops.quote_name(table)}")
        ((rows[table],),) = cursor.fetchall()
    return rows


def _named(cursor, tables: list[str], columns: list[tuple[str, str]]) -> set[str]:
    names, quote = set(), connection.ops.quote_name
    for table, column in columns:
        if table in tables:  # an older archive may not have it yet
            cursor.execute(f"SELECT {quote(column)} FROM {quote(table)}")
            names.update(name for (name,) in cursor.fetchall())
    return names


def size() -> int:
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_database_size(current_database())")
        return cursor.fetchone()[0]


def dump(target: Path, path_columns: list[tuple[str, str]], beside: Callable = None) -> Dumped:
    """The whole database in one file. The rows are counted at the same moment: `pg_dump`
    uses the snapshot this transaction holds, whatever people save meanwhile. `beside` runs
    in the same transaction, so what it reads is from that moment too."""
    with transaction.atomic(durable=True), connection.cursor() as cursor:
        cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
        cursor.execute("SELECT pg_export_snapshot(), current_setting('server_version')")
        ((snapshot, version),) = cursor.fetchall()
        tables = _tables(cursor)
        rows = _count(cursor, [t for t in tables if t not in without_rows()])
        cursor.execute("SELECT app, name FROM django_migrations ORDER BY app, id")
        found = Dumped(rows, _named(cursor, tables, path_columns), dict(cursor), version)
        _run(
            "pg_dump",
            "--format=custom",
            "--no-owner",
            "--no-privileges",
            f"--snapshot={snapshot}",
            *(f"--exclude-table-data={table}" for table in sorted(without_rows())),
            f"--file={target}",
            f"--dbname={connection.settings_dict['NAME']}",
        )
        if beside:
            beside()
    _run("pg_restore", f"--file={os.devnull}", str(target))  # reads and unpacks all of it
    return found


# --- the way back ----------------------------------------------------------------------------


def _connect(database: str) -> psycopg.Connection:
    params = connection.get_connection_params() | {"dbname": database}
    params.pop("cursor_factory", None)
    params.pop("context", None)
    try:
        return psycopg.connect(**params, autocommit=True)
    except psycopg.OperationalError:
        raise BackupError(
            f"The database {database} cannot be opened. Is it there, and does it belong to the "
            "user in DATABASE_URL?"
        ) from None


def check_empty(database: str) -> None:
    """Refuse a database with anything in it, and PostgreSQL's administrator: an archive can
    run SQL, and it should not run with every right on the server."""
    with closing(_connect(database)) as db:
        ((user, superuser),) = db.execute(
            "SELECT rolname, rolsuper FROM pg_roles WHERE rolname = current_user"
        ).fetchall()
        if superuser:
            raise BackupError(
                f"{user} is an administrator of PostgreSQL. Restore as the owner of the "
                "site's tables."
            )
        ((there,),) = db.execute(
            "SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE n.nspname NOT LIKE 'pg\\_%' AND n.nspname <> 'information_schema'"
        ).fetchall()
    if there:
        raise BackupError(f"The database {database} is not empty. Nothing is overwritten.")


def load(source: Path, database: str, expected: dict, path_columns) -> set[str]:
    """Fill an empty database from a dump, all or nothing, and compare the number of rows.
    Gives every stored file its rows name."""
    check_empty(database)
    _run(
        "pg_restore",
        "--no-owner",
        "--no-privileges",
        "--single-transaction",
        "--exit-on-error",
        f"--dbname={database}",
        str(source),
    )
    with closing(_connect(database)) as db, db.cursor() as cursor:
        tables = _tables(cursor)
        found = _count(cursor, tables)
        wanted = {table: expected.get(table, 0) for table in tables}
        if found != wanted or set(expected) - set(tables):
            wrong = sorted(
                t for t in set(found) | set(expected) if found.get(t) != expected.get(t, 0)
            )
            raise BackupError(
                f"The table {wrong[0]} has {found.get(wrong[0])} rows, not "
                f"{expected.get(wrong[0], 0)}. Do not use the database {database}: drop it."
            )
        named = _named(cursor, tables, path_columns)
        cursor.execute("ANALYZE")  # so that the first pages are not slow
    return named
