import json

import pytest
from django.core.exceptions import PermissionDenied, ValidationError

from accounts import services
from accounts.models import Role

_since = {}


@pytest.fixture(autouse=True)
def _audit_baseline(new_events):
    """Every test here asserts only the events it caused (the trail is append-only)."""
    _since["events"] = new_events


def _events(action=None):
    """Events written by this test, newest first, optionally of one action."""
    events = reversed(_since["events"]())
    return [e for e in events if action is None or e.action == action]


# --- approve ---


def test_admin_approves_pending_user_with_role(admin_user, pending):
    services.approve_user(admin_user, pending.pk, Role.MEMBER)

    pending.refresh_from_db()
    assert pending.is_approved
    assert pending.approved_by == admin_user
    assert pending.role == Role.MEMBER
    [event] = _events("user.approve")
    assert event.actor == admin_user
    assert event.target_id == str(pending.pk)
    assert event.before["approved_at"] is None
    assert event.after["role"] == "member"


def test_approval_can_set_the_subteam_as_its_own_event(admin_user, pending):
    services.approve_user(admin_user, pending.pk, Role.MEMBER, subteam="software")

    pending.refresh_from_db()
    assert pending.is_approved and pending.subteam == "software"
    [approve] = _events("user.approve")
    [subteam] = _events("user.subteam_change")
    assert subteam.before["subteam"] == "" and subteam.after["subteam"] == "software"
    assert subteam.pk > approve.pk


def test_approval_with_an_unknown_subteam_changes_nothing(admin_user, pending):
    with pytest.raises(ValidationError):
        services.approve_user(admin_user, pending.pk, Role.MEMBER, subteam="propulsion-x")

    pending.refresh_from_db()
    assert not pending.is_approved and pending.subteam == ""
    assert _events() == []


def test_approving_twice_is_refused(admin_user, member):
    with pytest.raises(ValidationError):
        services.approve_user(admin_user, member.pk, Role.ADMIN)

    member.refresh_from_db()
    assert member.role == Role.MEMBER
    assert _events() == []


def test_unknown_role_is_refused(admin_user, pending):
    with pytest.raises(ValidationError):
        services.approve_user(admin_user, pending.pk, "owner")


def test_deactivated_pending_user_cannot_be_approved(admin_user, make_user):
    user = make_user(approved=False, active=False)

    with pytest.raises(ValidationError):
        services.approve_user(admin_user, user.pk, Role.MEMBER)


# --- who may act ---

ACTIONS = {
    "approve": lambda actor, target: services.approve_user(actor, target.pk, Role.MEMBER),
    "role": lambda actor, target: services.change_role(actor, target.pk, Role.ADMIN, "why"),
    "deactivate": lambda actor, target: services.deactivate_user(actor, target.pk, "why"),
    "reactivate": lambda actor, target: services.reactivate_user(actor, target.pk, "why"),
    "subteam": lambda actor, target: services.set_subteam(actor, target.pk, "software"),
}


@pytest.mark.parametrize("action", ACTIONS)
@pytest.mark.parametrize("role", [Role.VIEWER, Role.MEMBER])
def test_non_admins_are_refused_by_every_service(make_user, pending, action, role):
    actor = make_user(role)

    with pytest.raises(PermissionDenied):
        ACTIONS[action](actor, pending)

    assert _events() == []


@pytest.mark.parametrize("action", ACTIONS)
def test_deactivated_admin_is_refused(make_user, pending, action):
    actor = make_user(Role.ADMIN, active=False)

    with pytest.raises(PermissionDenied):
        ACTIONS[action](actor, pending)


@pytest.mark.parametrize("action", ["role", "deactivate"])
def test_admin_cannot_demote_or_deactivate_themselves(admin_user, action):
    with pytest.raises(ValidationError):
        ACTIONS[action](admin_user, admin_user)


@pytest.mark.parametrize("action", ["role", "deactivate", "reactivate"])
def test_app_admin_cannot_change_a_superuser(admin_user, make_user, action):
    superuser = make_user(Role.ADMIN, is_superuser=True, is_staff=True)

    with pytest.raises(PermissionDenied):
        ACTIONS[action](admin_user, superuser)


def test_superuser_can_change_another_superuser(make_user):
    actor = make_user(Role.ADMIN, is_superuser=True, is_staff=True)
    other = make_user(Role.ADMIN, is_superuser=True, is_staff=True)

    services.deactivate_user(actor, other.pk, "left the team")

    other.refresh_from_db()
    assert not other.is_active


def test_superuser_keeps_admin_role(make_user):
    actor = make_user(Role.ADMIN, is_superuser=True, is_staff=True)
    other = make_user(Role.ADMIN, is_superuser=True, is_staff=True)

    with pytest.raises(ValidationError):
        services.change_role(actor, other.pk, Role.MEMBER, "why")


def test_last_admin_cannot_be_removed(admin_user):
    with pytest.raises(ValidationError):
        services._require_another_admin_remains(admin_user)


def test_another_admin_counts(admin_user, make_user):
    make_user(Role.ADMIN)

    services._require_another_admin_remains(admin_user)  # no error


# --- role change, deactivate, reactivate ---


def test_role_change_needs_reason(admin_user, member):
    with pytest.raises(ValidationError):
        services.change_role(admin_user, member.pk, Role.ADMIN, "  ")

    member.refresh_from_db()
    assert member.role == Role.MEMBER
    assert _events() == []


def test_role_change_is_audited_with_reason(admin_user, member):
    services.change_role(admin_user, member.pk, Role.VIEWER, "On exchange this term")

    [event] = _events("user.role_change")
    assert event.reason == "On exchange this term"
    assert event.changes() == [("role", "member", "viewer")]


def test_role_of_pending_user_is_set_on_approval_not_here(admin_user, pending):
    with pytest.raises(ValidationError):
        services.change_role(admin_user, pending.pk, Role.MEMBER, "why")


def test_deactivate_and_reactivate(admin_user, member):
    services.deactivate_user(admin_user, member.pk, "Graduated")
    member.refresh_from_db()
    assert not member.is_active

    services.reactivate_user(admin_user, member.pk, "Back for the final")
    member.refresh_from_db()
    assert member.is_active
    assert [e.action for e in _events()] == ["user.reactivate", "user.deactivate"]


def test_pending_user_can_be_deactivated(admin_user, pending):
    services.deactivate_user(admin_user, pending.pk, "Not a team member")

    pending.refresh_from_db()
    assert not pending.is_active


def test_unknown_user_is_a_validation_error(admin_user):
    with pytest.raises(ValidationError):
        services.deactivate_user(admin_user, 999999, "why")


# --- subteam ---


def test_admin_sets_and_clears_subteam(admin_user, member):
    services.set_subteam(admin_user, member.pk, "structures")
    services.set_subteam(admin_user, member.pk, "")

    member.refresh_from_db()
    assert member.subteam == ""
    events = _events("user.subteam_change")
    assert [e.changes() for e in reversed(events)] == [
        [("subteam", "", "structures")],
        [("subteam", "structures", "")],
    ]
    assert all(e.reason == "" for e in events)


def test_admin_may_set_own_and_superuser_subteam(admin_user, make_user):
    superuser = make_user(Role.ADMIN, is_superuser=True, is_staff=True)

    services.set_subteam(admin_user, admin_user.pk, "management")
    services.set_subteam(admin_user, superuser.pk, "avionics")

    assert len(_events("user.subteam_change")) == 2


def test_unknown_subteam_is_refused(admin_user, member):
    with pytest.raises(ValidationError):
        services.set_subteam(admin_user, member.pk, "catering")


# --- snapshots ---


def test_snapshots_never_contain_secrets(admin_user, pending):
    services.approve_user(admin_user, pending.pk, Role.MEMBER)
    services.change_role(admin_user, pending.pk, Role.VIEWER, "why")

    for event in _events():
        text = json.dumps([event.before, event.after])
        assert "password" not in text
        assert pending.password not in text
