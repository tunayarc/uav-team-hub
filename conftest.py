"""Shared test fixtures: users in each role, and clients signed in as them."""

import itertools
import os
from contextlib import contextmanager

import pytest
from allauth.account.models import EmailAddress
from django.utils import timezone

from accounts.models import Role, User

PASSWORD = "correct-horse-battery-9"
_numbers = itertools.count(1)


def _connect_as(user, password):
    from django.db import connection

    connection.close()
    connection.settings_dict.update(USER=user, PASSWORD=password)  # other threads share it


_owner = {}


@contextmanager
def connected_as_owner():
    """For what the site's user may not do. Only in tests with real commits."""
    _connect_as(*_owner["owner"])
    try:
        yield
    finally:
        _connect_as(*_owner["site"])


@pytest.fixture
def as_owner():
    return connected_as_owner


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    """On PostgreSQL the tests run as on a server (tools/postgres_tests.py): the owner creates
    and migrates the test database, then every test connects as the site's own user."""
    site = os.environ.get("TEST_SITE_USER"), os.environ.get("TEST_SITE_PASSWORD")
    if not site[0]:
        yield
        return
    from django.db import connection
    from django.test import TransactionTestCase

    from core.privileges import grant

    owner = connection.settings_dict["USER"], connection.settings_dict["PASSWORD"]
    _owner.update(owner=owner, site=site)
    empty_the_tables = TransactionTestCase._fixture_teardown

    def teardown(self):  # after a test with real commits; the site's user may not do this
        with connected_as_owner():
            empty_the_tables(self)

    with pytest.MonkeyPatch.context() as patch, django_db_blocker.unblock():
        patch.setattr(TransactionTestCase, "_fixture_teardown", teardown)
        with connected_as_owner():
            grant(site[0])
        yield
        _connect_as(*owner)  # who drops the test database


@pytest.fixture
def new_events(db):
    """Audit events written after this fixture was set up, oldest first.

    The audit trail is append-only, in tests too: tests never delete events
    (the calendar seed writes some). They assert the delta instead: call
    `new_events()` after the action. Request the fixture after the fixtures
    that set up the scene, so their own events (if any) are not counted.
    """
    from django.db.models import Max

    from audit.models import AuditEvent

    start = AuditEvent.objects.aggregate(last=Max("pk"))["last"] or 0
    return lambda: list(AuditEvent.objects.filter(pk__gt=start).order_by("pk"))


@pytest.fixture
def make_user(db):
    """Create a user; approved and active with a verified email unless told otherwise."""

    def make(
        role=Role.MEMBER,
        *,
        approved=True,
        active=True,
        verified=True,
        email=None,
        password=PASSWORD,
        **fields,
    ):
        n = next(_numbers)
        fields.setdefault("first_name", f"Ayşe{n}")
        fields.setdefault("last_name", f"Yılmaz{n}")
        fields.setdefault("department", "EEE")
        user = User.objects.create_user(
            email or f"user{n}@metu.edu.tr",
            password,
            role=role,
            is_active=active,
            approved_at=timezone.now() if approved else None,
            **fields,
        )
        EmailAddress.objects.create(user=user, email=user.email, verified=verified, primary=True)
        return user

    return make


@pytest.fixture
def viewer(make_user):
    return make_user(Role.VIEWER)


@pytest.fixture
def member(make_user):
    return make_user(Role.MEMBER)


@pytest.fixture
def admin_user(make_user):
    return make_user(Role.ADMIN)


@pytest.fixture
def pending(make_user):
    return make_user(Role.VIEWER, approved=False)


def _client_for(client, user):
    client.force_login(user)
    return client


@pytest.fixture
def viewer_client(client, viewer):
    return _client_for(client, viewer)


@pytest.fixture
def member_client(client, member):
    return _client_for(client, member)


@pytest.fixture
def admin_client_app(client, admin_user):
    """Signed in as an app admin (role admin, not a Django superuser)."""
    return _client_for(client, admin_user)
