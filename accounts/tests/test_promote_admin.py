import pytest
from allauth.account.models import EmailAddress
from django.core.management import CommandError, call_command

from accounts.models import Role
from audit.models import AuditEvent


def test_promote_admin_makes_pending_user_superuser_and_audits(make_user):
    user = make_user(Role.VIEWER, approved=False, verified=False, email="e1@metu.edu.tr")

    call_command("promote_admin", "E1@metu.edu.tr", "--reason", "First admin", verbosity=0)

    user.refresh_from_db()
    assert (user.role, user.is_staff, user.is_superuser, user.is_approved) == (
        Role.ADMIN,
        True,
        True,
        True,
    )
    assert EmailAddress.objects.get(user=user).verified
    [event] = AuditEvent.objects.all()
    assert (event.action, event.actor, event.reason) == (
        "user.promote_superuser",
        None,
        "First admin",
    )
    assert event.before["email_verified"] is False and event.after["email_verified"] is True


@pytest.mark.parametrize(
    "setup, email",
    [
        ({}, "nobody@metu.edu.tr"),
        ({"active": False}, "e2@metu.edu.tr"),
        ({"email": "x@gmail.com"}, "x@gmail.com"),
    ],
    ids=["unknown", "deactivated", "other-domain"],
)
def test_promote_admin_refusals(make_user, setup, email):
    make_user(**{"email": "e2@metu.edu.tr", **setup})

    with pytest.raises(CommandError):
        call_command("promote_admin", email, verbosity=0)

    assert not AuditEvent.objects.exists()


def test_promote_admin_twice_is_refused(make_user):
    make_user(email="e3@metu.edu.tr")
    call_command("promote_admin", "e3@metu.edu.tr", verbosity=0)

    with pytest.raises(CommandError, match="already"):
        call_command("promote_admin", "e3@metu.edu.tr", verbosity=0)
