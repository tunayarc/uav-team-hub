import pytest
from django.contrib.admin.sites import site
from django.core.exceptions import ValidationError
from django.db import transaction
from django.test import RequestFactory

from audit.actions import Action
from audit.admin import AuditEventAdmin
from audit.models import AppendOnlyError, AuditEvent
from audit.services import AuditUsageError, record
from core.address import client_ip


def _record(user, **kwargs):
    kwargs.setdefault("action", Action.USER_APPROVE)
    with transaction.atomic():
        return record(actor=user, target=user, **kwargs)


def test_record_writes_every_field(member):
    request = RequestFactory().post("/", REMOTE_ADDR="10.1.2.3")

    event = _record(
        member,
        action=Action.USER_ROLE_CHANGE,
        before={"role": "viewer"},
        after={"role": "member"},
        reason="  joined avionics  ",
        request=request,
    )

    event.refresh_from_db()
    assert event.actor == member
    assert event.action == "user.role_change"
    assert (event.target_type, event.target_id) == ("accounts.user", str(member.pk))
    assert event.before == {"role": "viewer"}
    assert event.after == {"role": "member"}
    assert event.reason == "joined avionics"
    assert event.ip == "10.1.2.3"
    assert event.at is not None


def test_snapshots_may_hold_dates(member):
    event = _record(member, after={"approved_at": member.approved_at})

    event.refresh_from_db()
    assert event.after["approved_at"].startswith(member.approved_at.date().isoformat())


def test_actor_none_means_system(member):
    with transaction.atomic():
        event = record(actor=None, action=Action.USER_CREATE_SUPERUSER, target=member)

    assert event.actor is None


def test_reason_required_actions_refuse_blank_reason(member, new_events):
    with pytest.raises(ValidationError):
        _record(member, action=Action.USER_DEACTIVATE, reason="   ")

    assert new_events() == []


def test_unknown_action_is_refused(member):
    with pytest.raises(ValueError):
        _record(member, action="user.teleport")


@pytest.mark.django_db(transaction=True)
def test_record_outside_a_transaction_is_refused(member):
    # A real (non-wrapped) test: there is no surrounding transaction here.
    before = AuditEvent.objects.count()

    with pytest.raises(AuditUsageError):
        record(actor=member, action=Action.USER_APPROVE, target=member)

    assert AuditEvent.objects.count() == before


def test_existing_event_cannot_be_saved_again(member):
    event = _record(member)
    event.reason = "rewritten"

    with pytest.raises(AppendOnlyError):
        event.save()


def test_event_cannot_be_deleted(member):
    event = _record(member)

    with pytest.raises(AppendOnlyError):
        event.delete()


@pytest.mark.parametrize(
    "operation",
    [
        lambda qs: qs.update(reason="x"),
        lambda qs: qs.delete(),
        lambda qs: qs.bulk_update(list(qs), ["reason"]),
        lambda qs: qs.update_or_create(id=1, defaults={"reason": "x"}),
    ],
    ids=["update", "delete", "bulk_update", "update_or_create"],
)
def test_bulk_changes_are_refused(member, operation):
    event = _record(member)

    with pytest.raises(AppendOnlyError):
        operation(AuditEvent.objects.all())

    assert AuditEvent.objects.get(pk=event.pk).reason == ""


def test_admin_is_read_only(rf, member):
    model_admin = AuditEventAdmin(AuditEvent, site)
    request = rf.get("/")
    request.user = member

    assert not model_admin.has_add_permission(request)
    assert not model_admin.has_change_permission(request)
    assert not model_admin.has_delete_permission(request)


@pytest.mark.parametrize(
    "remote, expected",
    [("192.168.1.5", "192.168.1.5"), ("::1", "::1"), ("", None), ("not-an-ip", None)],
)
def test_client_ip_takes_remote_addr_only(rf, remote, expected):
    request = rf.get("/", REMOTE_ADDR=remote, HTTP_X_FORWARDED_FOR="1.2.3.4")

    assert client_ip(request) == expected


def test_changes_lists_only_changed_fields():
    event = AuditEvent(
        before={"role": "viewer", "is_active": True},
        after={"role": "member", "is_active": True},
    )

    assert event.changes() == [("role", "viewer", "member")]
