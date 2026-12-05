"""Shared test fixtures: users in each role, and clients signed in as them."""

import itertools

import pytest
from allauth.account.models import EmailAddress
from django.utils import timezone

from accounts.models import Role, User

PASSWORD = "correct-horse-battery-9"
_numbers = itertools.count(1)


@pytest.fixture(autouse=True)
def _empty_audit_trail(request):
    """Start each database test with no audit events.

    The calendar seed migration (D32) writes eight system events; most tests
    assert on exactly the events they cause. Raw SQL inside the test's own
    transaction, rolled back afterwards: the app itself has no delete path.
    Mark a test `keep_seed_audit` to see the seeded events.
    """
    if "keep_seed_audit" in request.keywords or not (
        "db" in request.fixturenames or request.node.get_closest_marker("django_db")
    ):
        return
    request.getfixturevalue("db")
    from django.db import connection

    with connection.cursor() as cursor:
        cursor.execute("DELETE FROM audit_auditevent")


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
