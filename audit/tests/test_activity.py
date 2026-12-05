from datetime import UTC, datetime

from django.db import transaction
from django.db.models import QuerySet
from django.urls import reverse

from audit.actions import Action
from audit.models import AuditEvent
from audit.services import record
from audit.views import PAGE_SIZE

URL = reverse("activity")


def _event(actor, target, action=Action.USER_APPROVE, at=None, **kwargs):
    with transaction.atomic():
        event = record(actor=actor, action=action, target=target, **kwargs)
    if at is not None:
        # Tests only: place the event at a known time. AuditEvent's queryset
        # refuses updates, so call Django's plain QuerySet.update directly.
        QuerySet.update(AuditEvent.objects.filter(pk=event.pk), at=at)
    return event


def test_every_role_can_read_activity(viewer_client):
    assert viewer_client.get(URL).status_code == 200


def test_pending_user_has_no_session(client, pending):
    client.force_login(pending)

    response = client.get(URL)

    assert response.status_code == 302
    assert response["Location"].startswith(reverse("account_login"))


def test_events_newest_first_with_credit_and_reason(viewer_client, admin_user, member):
    admin_user.subteam = "software"
    admin_user.save()
    _event(admin_user, member, at=datetime(2026, 12, 1, 9, 0, tzinfo=UTC))
    _event(
        admin_user,
        member,
        Action.USER_ROLE_CHANGE,
        at=datetime(2026, 12, 2, 9, 0, tzinfo=UTC),
        before={"role": "member"},
        after={"role": "admin"},
        reason="Leads avionics now",
    )

    response = viewer_client.get(URL)

    html = response.content.decode()
    rows = [row["event"].action for row in response.context["rows"]]
    assert rows == ["user.role_change", "user.approve"]
    assert f"{admin_user.full_name} · EEE · Software and autonomy" in html
    assert "Leads avionics now" in html
    assert "Role:</span> Member → Admin" in html
    assert "12:00" in html  # 09:00 UTC shown as Istanbul time (UTC+3)


def test_system_actor_is_named_system(viewer_client, member):
    _event(None, member, Action.USER_CREATE_SUPERUSER)

    assert "System" in viewer_client.get(URL).content.decode()


def test_filter_by_person_and_action(viewer_client, admin_user, member):
    _event(admin_user, member, Action.USER_APPROVE)
    _event(member, member, Action.USER_SIGNUP)

    by_person = viewer_client.get(URL, {"person": member.pk}).context["rows"]
    by_action = viewer_client.get(URL, {"action": "user.approve"}).context["rows"]

    assert [r["event"].actor for r in by_person] == [member]
    assert [r["event"].action for r in by_action] == ["user.approve"]


def test_date_range_uses_istanbul_days(viewer_client, member):
    # 22:30 UTC on 4 Dec is 01:30 on 5 Dec in Istanbul.
    _event(member, member, at=datetime(2026, 12, 4, 22, 30, tzinfo=UTC))
    _event(member, member, at=datetime(2026, 12, 4, 20, 30, tzinfo=UTC))  # 23:30 on 4 Dec

    on_fifth = viewer_client.get(URL, {"date_from": "2026-12-05", "date_to": "2026-12-05"})
    on_fourth = viewer_client.get(URL, {"date_from": "2026-12-04", "date_to": "2026-12-04"})

    assert len(on_fifth.context["rows"]) == 1
    assert len(on_fourth.context["rows"]) == 1


def test_reversed_date_range_is_reported(viewer_client):
    response = viewer_client.get(URL, {"date_from": "2026-12-05", "date_to": "2026-12-01"})

    assert "must not be after" in response.content.decode()


def test_activity_is_paginated(viewer_client, member):
    for _ in range(PAGE_SIZE + 1):
        _event(member, member)

    first = viewer_client.get(URL)
    second = viewer_client.get(URL, {"page": 2})

    assert len(first.context["rows"]) == PAGE_SIZE
    assert len(second.context["rows"]) == 1


def test_user_targets_link_to_person_page(viewer_client, admin_user, member):
    _event(admin_user, member)

    html = viewer_client.get(URL).content.decode()

    assert f'href="{reverse("person", args=[member.pk])}"' in html
    assert f'href="{reverse("person", args=[admin_user.pk])}"' in html  # who


def test_changes_read_as_plain_english(viewer_client, admin_user, member):
    _event(
        admin_user,
        member,
        Action.USER_APPROVE,
        before={"role": "viewer", "approved_at": None, "approved_by_id": None, "is_active": True},
        after={
            "role": "member",
            "approved_at": "2026-12-05T14:33:55Z",
            "approved_by_id": admin_user.pk,
            "is_active": False,
        },
    )

    html = viewer_client.get(URL).content.decode()

    assert "Role:</span> Viewer → Member" in html
    assert "Approved:</span> – → 2026-12-05 17:33" in html  # Istanbul time
    assert f"Approved by:</span> – → {admin_user.credit}" in html
    assert "Active:</span> Yes → No" in html
    assert "approved_by_id" not in html


def test_ip_is_not_shown_on_activity_page(viewer_client, member, rf):
    _event(member, member, request=rf.get("/", REMOTE_ADDR="10.9.8.7"))

    assert "10.9.8.7" not in viewer_client.get(URL).content.decode()


def test_activity_query_count_does_not_grow_with_rows(
    viewer_client, member, make_user, django_assert_max_num_queries
):
    for _ in range(5):
        _event(make_user(), member)

    with django_assert_max_num_queries(10):
        viewer_client.get(URL)
