"""The rights of the site's database user (core/privileges.py).

Most of these need PostgreSQL and its two users: `python tools/postgres_tests.py`. There the
whole suite runs as the site's user, which shows that every app can still save.
"""

import os

import pytest
from django.core.management import CommandError, call_command
from django.db import DatabaseError, IntegrityError, OperationalError, connection, transaction

from accounts.models import User
from audit.actions import Action
from audit.models import AuditEvent
from audit.services import record
from config import web
from core.privileges import APPEND, APPS, WRITE, PrivilegeError, expected, grant, problems

SITE = os.environ.get("TEST_SITE_USER", "")
on_postgresql = pytest.mark.skipif(not SITE, reason="needs PostgreSQL and its two users")


def _run(sql, params=None):
    with transaction.atomic(), connection.cursor() as cursor:
        cursor.execute(sql, params)


# --- on any database ------------------------------------------------------------------------


def test_somebody_decided_about_every_table(db):
    assert set(connection.introspection.table_names()) == set(expected())


def test_only_the_audit_trail_is_append_only():
    rights = expected()
    assert rights["audit_auditevent"] == APPEND == {"SELECT", "INSERT"}
    assert [app for app, allowed in APPS.items() if allowed == APPEND] == ["audit"]
    assert rights["django_cache"] == rights["logbook_logentry"] == WRITE


@pytest.mark.skipif(connection.vendor != "sqlite", reason="about SQLite")
@pytest.mark.parametrize("options", [{}, {"check": True}])
def test_sqlite_has_no_users(db, options):
    with pytest.raises(CommandError, match="need PostgreSQL"):
        call_command("db_privileges", **options)


# --- as the site's user -----------------------------------------------------------------------


@on_postgresql
def test_the_tests_run_as_the_site(db):
    with connection.cursor() as cursor:
        cursor.execute("SELECT current_user")
        assert cursor.fetchone() == (SITE,)
    assert problems() == [] and web._database() is None


@on_postgresql
@pytest.mark.parametrize(
    "sql",
    [
        "UPDATE audit_auditevent SET reason = 'other'",
        "UPDATE audit_auditevent SET reason = 'other' WHERE false",
        "DELETE FROM audit_auditevent",
        "TRUNCATE audit_auditevent",
        "TRUNCATE audit_auditevent, accounts_user CASCADE",
        "ALTER TABLE audit_auditevent ADD COLUMN x integer",
        "ALTER TABLE audit_auditevent DISABLE TRIGGER ALL",
        "ALTER TABLE audit_auditevent OWNER TO CURRENT_USER",
        "DROP TABLE audit_auditevent",
        "CREATE RULE r AS ON INSERT TO audit_auditevent DO INSTEAD NOTHING",
        "CREATE TABLE own (id integer)",
        "SELECT setval(pg_get_serial_sequence('audit_auditevent', 'id'), 1)",
        "INSERT INTO audit_auditevent SELECT * FROM audit_auditevent "
        "ON CONFLICT (id) DO UPDATE SET reason = 'other'",
        "SET ROLE uavhub_owner",
        "DELETE FROM django_migrations",
    ],
)
def test_the_site_cannot_change_history(member, sql):
    event = record(actor=member, action=Action.USER_SIGNUP, target=member, reason="first")
    with pytest.raises(DatabaseError) as refused:
        _run(sql)
    assert refused.value.__cause__.sqlstate == "42501"  # insufficient_privilege
    assert AuditEvent.objects.get(pk=event.pk).reason == "first"


@on_postgresql
@pytest.mark.parametrize(
    "sql",
    [
        f"GRANT UPDATE ON audit_auditevent TO {SITE}",
        "GRANT DELETE ON audit_auditevent TO PUBLIC",
    ],
)
def test_the_site_cannot_give_itself_rights(db, sql):
    # PostgreSQL refuses, or warns and grants nothing.
    try:
        _run(sql)
    except DatabaseError as refused:
        assert refused.__cause__.sqlstate == "42501"
    assert problems() == []


@on_postgresql
def test_a_failed_statement_leaves_no_value_in_postgresqls_log(make_user):
    """tools/postgres_tests.py searches the log for this value at the end."""
    user = make_user(email=os.environ["TEST_PRIVATE_TEXT"])
    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.bulk_create([User(email=user.email, first_name="A", last_name="B")])


# --- too much and too little ------------------------------------------------------------------


@on_postgresql
@pytest.mark.django_db(transaction=True)
@pytest.mark.parametrize(
    ("change", "message"),
    [
        (f"GRANT DELETE ON audit_auditevent TO {SITE}", "may DELETE on audit_auditevent"),
        (f"GRANT UPDATE (reason) ON audit_auditevent TO {SITE}", "may UPDATE on audit_auditevent"),
        ("GRANT UPDATE ON audit_auditevent TO PUBLIC", "may UPDATE on audit_auditevent"),
        (f"REVOKE INSERT ON logbook_logentry FROM {SITE}", "may not INSERT on logbook_logentry"),
        (f"GRANT CREATE ON SCHEMA public TO {SITE}", "may create tables"),
        (
            f"GRANT UPDATE ON SEQUENCE audit_auditevent_id_seq TO {SITE}",
            "may change the counter audit_auditevent_id_seq",
        ),
    ],
)
def test_a_wrong_right_is_reported_and_repaired(as_owner, change, message):
    with as_owner():
        _run(change)
    (found,) = problems()
    assert message in found and message in web._database()
    with pytest.raises(CommandError, match="1 wrong"):
        call_command("db_privileges", user=SITE, check=True)
    with as_owner():
        call_command("db_privileges", user=SITE)
    assert problems() == []


@on_postgresql
@pytest.mark.django_db(transaction=True)
def test_a_table_nobody_decided_about(as_owner):
    with as_owner():
        _run("CREATE TABLE new_app_thing (id integer)")
        try:
            with pytest.raises(PrivilegeError, match="new_app_thing is not in core/privileges.py"):
                grant(SITE)
            assert any("new_app_thing" in line for line in problems(SITE))
        finally:
            _run("DROP TABLE new_app_thing")


@on_postgresql
def test_other_users_are_seen_through(db):
    assert any("is a superuser" in line for line in problems("postgres"))
    assert any("owns the table audit_auditevent" in line for line in problems("uavhub_owner"))
    assert any("is a member of" in line for line in problems("pg_monitor"))
    for user, message in (("nobody_here", "no database user"), ('x" OR', "not a plain")):
        with pytest.raises(PrivilegeError, match=message):
            problems(user)


@on_postgresql
def test_the_site_cannot_run_the_command(db):
    with pytest.raises(CommandError, match="Run this as the owner"):
        call_command("db_privileges", user=SITE)


def test_a_database_that_does_not_answer(monkeypatch):
    def fail():
        raise OperationalError("password authentication failed for user 'uavhub' at 10.0.0.7")

    monkeypatch.setattr(web, "problems", fail)
    monkeypatch.setattr(web.connection, "close", lambda: None)
    said = web._database()
    assert "does not answer" in said and "10.0.0.7" not in said
