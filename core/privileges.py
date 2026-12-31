"""What the site's database user may do on PostgreSQL: with audit events only add and read
(D17, D99).

The tables belong to another user, who migrates. That user runs `db_privileges` after every
migration, and the web process checks the result before it starts (config/web.py).

`APPS` names every app, so a table of a new app has no rights until somebody decides here
what the site may do with it. Rights are compared as they really are: whatever came through
PUBLIC, through another role or on single columns counts too.
"""

import re

from django.apps import apps
from django.conf import settings
from django.db import connection, transaction

READ = frozenset({"SELECT"})
APPEND = READ | {"INSERT"}
WRITE = APPEND | {"UPDATE", "DELETE"}
APPS = {
    "accounts": WRITE,
    "account": WRITE,  # allauth: e-mail addresses and confirmations
    "socialaccount": WRITE,
    "admin": WRITE,
    "arch": WRITE,
    "audit": APPEND,
    "auth": WRITE,
    "contenttypes": READ,
    "deadlines": WRITE,
    "inventory": WRITE,
    "logbook": WRITE,
    "progress": WRITE,
    "rules": WRITE,
    "score": WRITE,
    "sessions": WRITE,
}
TABLES = {"django_migrations": READ, "auth_permission": READ}  # written by migrate only

ALL = ("SELECT", "INSERT", "UPDATE", "DELETE", "TRUNCATE", "REFERENCES", "TRIGGER")
ON_COLUMNS = ("SELECT", "INSERT", "UPDATE", "REFERENCES")
ROLE_FLAGS = {
    "rolsuper": "is a superuser",
    "rolcreaterole": "may create users",
    "rolcreatedb": "may create databases",
    "rolreplication": "may copy the whole server",
    "rolbypassrls": "may bypass row security",
}
NAME = re.compile(r"[a-z_][a-z0-9_]{0,62}")


class PrivilegeError(RuntimeError):
    """Why the rights could not be set, as a sentence for the person running the command."""


def expected() -> dict[str, frozenset]:
    """{table: rights} for every table the code knows."""
    rights = {
        model._meta.db_table: APPS[model._meta.app_label]
        for model in apps.get_models(include_auto_created=True)
        if model._meta.app_label in APPS and not model._meta.proxy
    }
    caches = {cache["LOCATION"]: WRITE for cache in settings.CACHES.values() if "LOCATION" in cache}
    return rights | caches | TABLES


def _rows(cursor, query: str, params=()) -> list[tuple]:
    cursor.execute(query, params)
    return cursor.fetchall()


def _tables(cursor) -> dict[str, str]:
    """{table or view of our schema: its owner}"""
    return dict(
        _rows(
            cursor,
            "SELECT c.relname, pg_get_userbyid(c.relowner) FROM pg_class c "
            "WHERE c.relnamespace = current_schema()::regnamespace "
            "AND c.relkind IN ('r', 'p', 'v', 'm', 'f') ORDER BY c.relname",
        )
    )


def _check_vendor() -> None:
    if connection.vendor != "postgresql":
        raise PrivilegeError(
            f"The database is {connection.vendor}. Users with different rights need PostgreSQL."
        )


def _role(cursor, user: str) -> tuple:
    if not NAME.fullmatch(user):
        raise PrivilegeError(f"{user!r} is not a plain database user name (a-z, 0-9, _).")
    found = _rows(
        cursor, f"SELECT {', '.join(ROLE_FLAGS)} FROM pg_roles WHERE rolname = %s", [user]
    )
    if not found:
        raise PrivilegeError(f"There is no database user {user}. Create it first.")
    return found[0]


def grant(user: str) -> int:
    """Give `user` exactly the rights of the list, in one transaction; the number of tables.

    Run by the user who owns the tables. A running site does not notice it."""
    _check_vendor()
    rights = expected()
    with transaction.atomic(), connection.cursor() as cursor:
        _role(cursor, user)
        ((me, database, schema),) = _rows(
            cursor, "SELECT current_user, current_database(), current_schema()"
        )
        tables = _tables(cursor)
        if me == user:
            raise PrivilegeError(f"You are {user}, the site itself. Run this as the owner.")
        if other := sorted(t for t, owner in tables.items() if owner != me):
            raise PrivilegeError(f"{other[0]} belongs to {tables[other[0]]}, not to you ({me}).")
        if missing := sorted(set(rights) - set(tables)):
            raise PrivilegeError(
                f"The table {missing[0]} is not there. Run migrate and createcachetable first."
            )
        if unknown := sorted(set(tables) - set(rights)):
            raise PrivilegeError(
                f"The table {unknown[0]} is not in core/privileges.py: nobody has decided what "
                "the site may do with it."
            )
        quote = connection.ops.quote_name
        who, where = quote(user), quote(schema)
        for kind in ("TABLES", "SEQUENCES"):
            cursor.execute(f"REVOKE ALL ON ALL {kind} IN SCHEMA {where} FROM {who}, PUBLIC")
        # A right on a single column survives the line above.
        for table in tables:
            columns = ", ".join(
                quote(name)
                for (name,) in _rows(
                    cursor,
                    "SELECT attname FROM pg_attribute WHERE attrelid = %s::regclass "
                    "AND attnum > 0 AND NOT attisdropped",
                    [f"{where}.{quote(table)}"],
                )
            )
            cursor.execute(f"REVOKE ALL ({columns}) ON {where}.{quote(table)} FROM {who}, PUBLIC")
        cursor.execute(f"REVOKE ALL ON DATABASE {quote(database)} FROM {who}, PUBLIC")
        cursor.execute(f"REVOKE CREATE ON SCHEMA {where} FROM {who}, PUBLIC")
        cursor.execute(f"GRANT CONNECT ON DATABASE {quote(database)} TO {who}")
        cursor.execute(f"GRANT USAGE ON SCHEMA {where} TO {who}")
        # New ids need no right on their sequence; a backup reads where each one stands.
        cursor.execute(f"GRANT SELECT ON ALL SEQUENCES IN SCHEMA {where} TO {who}")
        for table, allowed in rights.items():
            cursor.execute(f"GRANT {', '.join(sorted(allowed))} ON {where}.{quote(table)} TO {who}")
        if left := _problems(cursor, user):  # e.g. a right that only an administrator can take
            raise PrivilegeError(f"Nothing was changed. {left[0]}")
    return len(rights)


def _table_problems(cursor, user: str) -> list[str]:
    found, rights, tables = [], expected(), _tables(cursor)
    found += [
        f"The table {t} is not there: run migrate." for t in sorted(set(rights) - set(tables))
    ]
    for table, owner in tables.items():
        if owner == user:
            found.append(f"{user} owns the table {table}, so it can do anything with it.")
            continue
        quoted = connection.ops.quote_name(table)
        asked = ", ".join(
            f"has_table_privilege(%s, %s, '{right}')"
            + (f" OR has_any_column_privilege(%s, %s, '{right}')" if right in ON_COLUMNS else "")
            for right in ALL
        )
        params = [user, quoted] * (len(ALL) + len(ON_COLUMNS))
        (answers,) = _rows(cursor, f"SELECT {asked}", params)
        has = {right for right, yes in zip(ALL, answers, strict=True) if yes}
        if table not in rights:
            found.append(f"The table {table} is not in core/privileges.py.")
        elif more := sorted(has - rights[table]):
            found.append(f"{user} may {', '.join(more)} on {table}, which it must not.")
        elif less := sorted(rights[table] - has):
            found.append(f"{user} may not {', '.join(less)} on {table}, which it needs.")
    return found


def _problems(cursor, user: str) -> list[str]:
    flags = zip(ROLE_FLAGS.values(), _role(cursor, user), strict=True)
    found = [f"{user} {what}." for what, yes in flags if yes]
    found += [
        f"{user} is a member of {role} and has its rights."
        for (role,) in _rows(
            cursor,
            "SELECT rolname FROM pg_roles WHERE rolname <> %s "
            "AND pg_has_role(%s, oid, 'MEMBER') ORDER BY rolname",
            [user, user],
        )
    ]
    ((in_schema, in_database),) = _rows(
        cursor,
        "SELECT has_schema_privilege(%s, current_schema(), 'CREATE'), "
        "has_database_privilege(%s, current_database(), 'CREATE')",
        [user, user],
    )
    if in_schema or in_database:
        found.append(f"{user} may create tables of its own.")
    # setval() on the counter of the audit table would let a later event take an old number.
    found += [
        f"{user} may change the counter {name}."
        for (name,) in _rows(
            cursor,
            "SELECT c.relname FROM pg_class c "
            "WHERE c.relnamespace = current_schema()::regnamespace "
            # CASE, because PostgreSQL may ask the second question about a table first.
            "AND CASE WHEN c.relkind = 'S' THEN has_sequence_privilege(%s, c.oid, 'UPDATE') "
            "ELSE false END ORDER BY c.relname",
            [user],
        )
    ]
    # A superuser has every right on every table: one line says it.
    return (
        found
        if any("superuser" in line for line in found)
        else (found + _table_problems(cursor, user))
    )


def problems(user: str | None = None) -> list[str]:
    """Every right too many or too few of `user`, by default the user who is connected."""
    _check_vendor()
    with connection.cursor() as cursor:
        if user is None:
            ((user,),) = _rows(cursor, "SELECT current_user")
        return _problems(cursor, user)
