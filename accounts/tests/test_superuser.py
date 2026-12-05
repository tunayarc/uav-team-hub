"""createsuperuser and the Django admin."""

import pytest
from allauth.account.models import EmailAddress
from django.core.exceptions import ValidationError
from django.core.management import CommandError, call_command
from django.urls import reverse

from accounts.management.commands.createsuperuser import Command
from accounts.models import Role, User
from audit.models import AuditEvent
from conftest import PASSWORD

pytestmark = pytest.mark.django_db


def _createsuperuser(monkeypatch, email):
    monkeypatch.setenv("DJANGO_SUPERUSER_PASSWORD", PASSWORD)
    monkeypatch.setenv("DJANGO_SUPERUSER_FIRST_NAME", "Tunay")
    monkeypatch.setenv("DJANGO_SUPERUSER_LAST_NAME", "Arıcı")
    monkeypatch.setenv("DJANGO_SUPERUSER_DEPARTMENT", "EEE")
    call_command("createsuperuser", "--noinput", "--email", email, verbosity=0)


def test_createsuperuser_makes_approved_admin_with_verified_email(monkeypatch):
    _createsuperuser(monkeypatch, "Tunay.Arici@metu.edu.tr")

    user = User.objects.get()
    assert user.email == "tunay.arici@metu.edu.tr"
    assert (user.role, user.is_superuser, user.is_staff, user.is_approved) == (
        Role.ADMIN,
        True,
        True,
        True,
    )
    assert EmailAddress.objects.get(user=user).verified
    [event] = AuditEvent.objects.all()
    assert (event.action, event.actor) == ("user.create_superuser", None)


@pytest.mark.parametrize("email", ["owner@gmail.com", "owner@ee.metu.edu.tr"])
def test_createsuperuser_refuses_other_domains(monkeypatch, email):
    with pytest.raises(CommandError, match="@metu.edu.tr"):
        _createsuperuser(monkeypatch, email)

    assert not User.objects.exists()
    assert not AuditEvent.objects.exists()


def test_createsuperuser_prompt_asks_again_for_other_domains(monkeypatch, capsys):
    command = Command()
    command.UserModel = User
    email_field = User._meta.get_field("email")
    answers = iter(["owner@gmail.com"])
    monkeypatch.setattr("builtins.input", lambda message: next(answers))

    assert command.get_input_data(email_field, "Email address: ") is None


def test_createsuperuser_prompt_lists_department_codes(monkeypatch):
    command = Command()
    command.UserModel = User
    seen = []
    monkeypatch.setattr("builtins.input", lambda message: seen.append(message) or "ASE")

    value = command.get_input_data(User._meta.get_field("department"), "Department: ")

    assert value == "ASE"
    assert "EEE = Electrical and Electronics Engineering" in seen[0]


def test_superuser_password_must_be_long_enough():
    with pytest.raises(ValidationError):
        User.objects.create_superuser(
            "owner@metu.edu.tr", "short", first_name="A", last_name="B", department="EEE"
        )


def test_superuser_needs_a_listed_department():
    with pytest.raises(ValidationError):
        User.objects.create_superuser(
            "owner@metu.edu.tr", PASSWORD, first_name="A", last_name="B", department="LAW"
        )


def test_first_superuser_can_sign_in_with_password(client, monkeypatch):
    _createsuperuser(monkeypatch, "owner@metu.edu.tr")

    response = client.post(
        reverse("account_login"), {"login": "owner@metu.edu.tr", "password": PASSWORD}
    )

    assert response["Location"] == reverse("architecture")


# --- Django admin ---


def _superuser():
    return User.objects.create_superuser(
        "root@metu.edu.tr", PASSWORD, first_name="Root", last_name="User", department="EEE"
    )


def test_admin_login_goes_through_allauth(client):
    # /admin/ -> /admin/login/ -> allauth's sign-in page, never Django's own form.
    response = client.get(reverse("admin:login"), {"next": reverse("admin:index")})

    assert response.status_code == 302
    assert response["Location"].startswith(reverse("account_login"))


def test_admin_login_form_cannot_be_posted_to(client):
    _superuser()

    client.post(reverse("admin:login"), {"username": "root@metu.edu.tr", "password": PASSWORD})

    assert "_auth_user_id" not in client.session


def test_app_admin_without_staff_cannot_open_django_admin(admin_client_app):
    index = admin_client_app.get(reverse("admin:index"))
    login = admin_client_app.get(index["Location"])

    assert index["Location"].startswith(reverse("admin:login"))
    assert login.status_code == 403


def test_django_admin_shows_users_and_audit_read_only(client):
    root = _superuser()
    client.force_login(root)
    event = AuditEvent.objects.get()

    assert client.get(reverse("admin:accounts_user_changelist")).status_code == 200
    assert client.get(reverse("admin:audit_auditevent_changelist")).status_code == 200
    assert client.get(reverse("admin:accounts_user_add")).status_code == 403
    assert client.post(reverse("admin:audit_auditevent_delete", args=[event.pk])).status_code == 403
    assert (
        client.post(
            reverse("admin:audit_auditevent_change", args=[event.pk]), {"reason": "edited"}
        ).status_code
        == 403
    )
    assert AuditEvent.objects.get().reason == ""
