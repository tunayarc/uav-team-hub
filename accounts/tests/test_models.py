import pytest
from django.db import IntegrityError, transaction
from django.test import override_settings
from django.utils import timezone

from accounts.models import Role, User


def _create(**fields):
    defaults = {
        "email": "new@metu.edu.tr",
        "first_name": "Ayşe",
        "last_name": "Yılmaz",
        "department": "EEE",
    }
    defaults.update(fields)
    with transaction.atomic():
        return User.objects.create(**defaults)


pytestmark = pytest.mark.django_db


def test_email_is_stored_lowercase():
    user = _create(email="  Ayse.Yilmaz@METU.edu.tr ")

    assert user.email == "ayse.yilmaz@metu.edu.tr"


def test_email_is_unique_regardless_of_case():
    _create(email="ayse@metu.edu.tr")

    with pytest.raises(IntegrityError):
        _create(email="AYSE@metu.edu.tr")


def test_database_refuses_uppercase_email_written_around_the_model():
    user = _create()

    with pytest.raises(IntegrityError), transaction.atomic():
        User.objects.filter(pk=user.pk).update(email="Upper@metu.edu.tr")


@pytest.mark.parametrize(
    "fields",
    [
        {"role": "owner"},
        {"first_name": " "},
        {"last_name": ""},
        {"department": ""},
        {"is_superuser": True, "role": Role.MEMBER},
    ],
    ids=["unknown-role", "blank-first-name", "blank-last-name", "no-department", "superuser"],
)
def test_database_constraints(fields):
    with pytest.raises(IntegrityError):
        _create(**fields)


def test_approver_requires_approval_time(make_user):
    approver = make_user(Role.ADMIN)

    with pytest.raises(IntegrityError):
        _create(approved_by=approver, approved_at=None)


def test_new_user_is_pending_viewer():
    user = _create()

    assert user.role == Role.VIEWER
    assert user.is_pending
    assert not user.has_role(Role.VIEWER)


def test_has_role_follows_rank_and_state(make_user):
    member = make_user(Role.MEMBER)

    assert member.has_role(Role.VIEWER)
    assert member.has_role(Role.MEMBER)
    assert not member.has_role(Role.ADMIN)
    member.is_active = False
    assert not member.has_role(Role.VIEWER)


def test_credit_uses_department_code_and_short_subteam_name():
    user = _create(first_name="Tunay", last_name="Arıcı", department="EEE")

    assert user.credit == "Tunay Arıcı · EEE"
    user.subteam = "avionics"
    assert user.credit == "Tunay Arıcı · EEE · Avionics"
    user.subteam = "aerodynamics"
    assert user.credit == "Tunay Arıcı · EEE · Aero"
    assert user.get_subteam_display() == "Aerodynamics"  # full name elsewhere
    assert str(user) == user.credit


@override_settings(TEAM_SUBTEAMS=[("payload", "Payload and camera")], TEAM_SUBTEAM_SHORT_NAMES={})
def test_credit_falls_back_to_subteam_label_without_short_name():
    user = _create(first_name="Tunay", last_name="Arıcı", department="EEE", subteam="payload")

    assert user.credit == "Tunay Arıcı · EEE · Payload and camera"


@override_settings(TEAM_DEPARTMENTS=[("EEE", "Electrical"), ("PHYS", "Physics")])
def test_department_list_comes_from_settings():
    user = _create(department="PHYS", approved_at=timezone.now())

    assert user.get_department_display() == "Physics"
