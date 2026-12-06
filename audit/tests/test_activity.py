"""The Activity timeline: who may read it, how events read, merging, filters and
the per-event address. Tests never assume an empty audit trail: the calendar seed
writes events, and the trail is append-only in tests too (D36)."""

import re
from datetime import UTC, date, datetime, timedelta

from django.db import transaction
from django.db.models import QuerySet
from django.urls import reverse

from audit.actions import Action
from audit.models import AuditEvent
from audit.services import record
from audit.views import PAGE_SIZE
from core.dates import day_label

URL = reverse("activity")


def _event(actor, target, action=Action.USER_APPROVE, at=None, **kwargs):
    with transaction.atomic():
        event = record(actor=actor, action=action, target=target, **kwargs)
    if at is not None:
        # Tests only: place the event at a known time. AuditEvent's queryset
        # refuses updates, so call Django's plain QuerySet.update directly.
        QuerySet.update(AuditEvent.objects.filter(pk=event.pk), at=at)
        event.refresh_from_db()
    return event


def _items(response):
    return [item for day in response.context["days"] for item in day.items]


def _mine(response, *events):
    """The timeline items that hold any of `events` (other events may exist)."""
    pks = {e.pk for e in events}
    return [i for i in _items(response) if pks & {r.event.pk for r in i.records}]


def test_every_role_can_read_activity(viewer_client):
    assert viewer_client.get(URL).status_code == 200


def test_pending_user_has_no_session(client, pending):
    client.force_login(pending)

    response = client.get(URL)

    assert response.status_code == 302
    assert response["Location"].startswith(reverse("account_login"))


def test_events_read_as_one_sentence_with_reason(viewer_client, admin_user, member):
    admin_user.subteam = "software"
    admin_user.save()
    event = _event(
        admin_user,
        member,
        Action.USER_ROLE_CHANGE,
        before={"role": "member"},
        after={"role": "admin"},
        reason="Leads avionics now",
    )

    html = viewer_client.get(URL).content.decode()

    assert (
        f'<i class="dot-s sub-software" aria-hidden="true"></i>{admin_user.full_name}</span>'
        f" made <b>{member.full_name}</b> Admin</span>"
    ) in html
    assert '<span class="tl-tag">Role</span>' in html
    assert '<span class="tl-why">Leads avionics now</span>' in html
    assert f'id="event-{event.pk}"' in html
    assert '<dt>Role</dt><dd><span class="old">Member</span>' in html


def test_days_are_grouped_newest_first(viewer_client, member, new_events):
    old = _event(member, member, at=datetime(2026, 11, 2, 9, 0, tzinfo=UTC))
    new = _event(member, member, at=datetime(2026, 11, 3, 9, 0, tzinfo=UTC))

    days = viewer_client.get(URL).context["days"]

    mine = [(d.label, i.pk) for d in days for i in d.items if i.pk in (old.pk, new.pk)]
    assert [pk for _, pk in mine] == [new.pk, old.pk]
    assert mine[0][0] != mine[1][0]  # two day headings


def test_times_are_cyprus_time_winter_and_summer(viewer_client, member):
    winter = _event(member, member, at=datetime(2026, 12, 5, 18, 33, tzinfo=UTC))
    summer = _event(member, member, at=datetime(2026, 7, 14, 18, 33, tzinfo=UTC))

    winter_html = viewer_client.get(reverse("activity-event", args=[winter.pk])).content
    summer_html = viewer_client.get(reverse("activity-event", args=[summer.pk])).content

    assert ">20:33</time>" in winter_html.decode()  # UTC+2
    assert "Saturday 5 December 2026, 20:33 (UTC+2)" in winter_html.decode()
    assert ">21:33</time>" in summer_html.decode()  # UTC+3
    assert "Tuesday 14 July 2026, 21:33 (UTC+3)" in summer_html.decode()


def test_related_events_merge_into_one_sentence(viewer_client, admin_user, make_user):
    admin_user.first_name, admin_user.last_name = "Tunay", "Arıcı"
    admin_user.save()
    can = make_user(first_name="Can", last_name="Yıldız", approved=False)
    at = datetime(2026, 12, 5, 18, 33, tzinfo=UTC)
    approve = _event(
        admin_user,
        can,
        Action.USER_APPROVE,
        at=at,
        before={"role": "viewer", "approved_by_id": None, "approved_at": None},
        after={"role": "member", "approved_by_id": admin_user.pk, "approved_at": at.isoformat()},
    )
    subteam = _event(
        admin_user,
        can,
        Action.USER_SUBTEAM_CHANGE,
        at=at + timedelta(seconds=40),
        before={"subteam": ""},
        after={"subteam": "software"},
    )

    response = viewer_client.get(URL)

    [item] = _mine(response, approve, subteam)
    assert [r.event.pk for r in item.records] == [approve.pk, subteam.pk]
    html = response.content.decode()
    assert "Tunay Arıcı</span> approved <b>Can Yıldız</b> as Member · Software</span>" in html
    assert "Approved by" not in html  # the actor already says who
    assert "5 Dec, 20:33" in html  # human values, local time
    assert "2026-12-05" not in re.sub(r"<[^>]+>", "", html)  # no ISO strings in the text
    # Each record shows its time like the rest of the page: hours and minutes.
    assert re.findall(r'<p class="tl-rh">[^<]*<a [^>]*><time [^>]*>([^<]*)</time>', html) == [
        "20:33",
        "20:33",
    ]


def test_events_further_apart_are_not_merged(viewer_client, admin_user, member):
    at = datetime(2026, 12, 5, 9, 0, tzinfo=UTC)
    first = _event(admin_user, member, Action.USER_APPROVE, at=at)
    later = _event(admin_user, member, Action.USER_SUBTEAM_CHANGE, at=at + timedelta(minutes=3))

    assert len(_mine(viewer_client.get(URL), first, later)) == 2


def test_event_address_opens_it_expanded(viewer_client, member):
    event = _event(member, member, Action.USER_SIGNUP)

    response = viewer_client.get(reverse("activity-event", args=[event.pk]))

    html = response.content.decode()
    assert response.status_code == 200
    assert f'<li class="tl-i" id="event-{event.pk}">\n      <details open>' in html
    assert "<summary autofocus>" in html
    assert html.count("<details open>") == 1


def test_event_address_finds_the_page_holding_an_old_event(viewer_client, member):
    old = _event(member, member, at=datetime(2020, 1, 1, tzinfo=UTC))
    for _ in range(PAGE_SIZE):
        _event(member, member)

    response = viewer_client.get(reverse("activity-event", args=[old.pk]))

    assert response.context["page"].number >= 2
    assert _mine(response, old)[0].open


def test_unknown_event_is_404(viewer_client):
    assert viewer_client.get(reverse("activity-event", args=[999999])).status_code == 404


def test_system_actor_is_named_system(viewer_client, member):
    event = _event(None, member, Action.USER_CREATE_SUPERUSER)

    html = viewer_client.get(reverse("activity-event", args=[event.pk])).content.decode()

    assert '<span class="tl-who">System</span> created the superuser account of' in html


def test_filter_by_person_and_action(viewer_client, admin_user, member):
    _event(admin_user, member, Action.USER_APPROVE)
    _event(member, member, Action.USER_SIGNUP)

    by_person = _items(viewer_client.get(URL, {"person": member.pk}))
    by_action = _items(viewer_client.get(URL, {"action": "user.signup"}))

    assert {i.actor for i in by_person} == {member}
    assert {i.lead.tag for i in by_action} == {"Sign-up"}


def test_date_range_uses_cyprus_days(viewer_client, member, new_events):
    # 22:30 UTC on 4 Nov is 00:30 on 5 Nov in Cyprus (UTC+2).
    late = _event(member, member, at=datetime(2026, 11, 4, 22, 30, tzinfo=UTC))
    early = _event(member, member, at=datetime(2026, 11, 4, 21, 30, tzinfo=UTC))  # 23:30, 4 Nov

    fifth = viewer_client.get(URL, {"date_from": "2026-11-05", "date_to": "2026-11-05"})
    fourth = viewer_client.get(URL, {"date_from": "2026-11-04", "date_to": "2026-11-04"})

    assert [i.pk for i in _items(fifth)] == [late.pk]
    assert [i.pk for i in _items(fourth)] == [early.pk]


def test_reversed_date_range_is_reported(viewer_client):
    response = viewer_client.get(URL, {"date_from": "2026-12-05", "date_to": "2026-12-01"})

    assert "must not be after" in response.content.decode()


def test_filters_have_no_filter_button_but_work_without_js(viewer_client):
    html = viewer_client.get(URL).content.decode()

    assert "data-auto" in html  # site.js applies them on change
    assert '<button class="btn sm apply" type="submit">Apply</button>' in html  # hidden with JS
    assert ">Filter</button>" not in html


def test_activity_is_paginated(viewer_client, member):
    for _ in range(PAGE_SIZE + 1):
        _event(member, member)

    first = viewer_client.get(URL)
    second = viewer_client.get(URL, {"page": 2})

    assert sum(len(i.records) for i in _items(first)) == PAGE_SIZE
    assert second.context["page"].number == 2


def test_actor_and_target_link_to_person_pages(viewer_client, admin_user, member):
    _event(admin_user, member)

    html = viewer_client.get(URL).content.decode()

    assert f'href="{reverse("person", args=[member.pk])}"' in html
    assert f'href="{reverse("person", args=[admin_user.pk])}"' in html


def test_changes_read_as_plain_english(viewer_client, admin_user, member):
    event = _event(
        admin_user,
        member,
        Action.USER_APPROVE,
        before={"role": "viewer", "is_active": True},
        after={"role": "member", "is_active": False, "approved_by_id": member.pk},
    )

    html = viewer_client.get(reverse("activity-event", args=[event.pk])).content.decode()

    assert '<dt>Role</dt><dd><span class="old">Viewer</span>' in html
    assert '<dt>Active</dt><dd><span class="old">Yes</span>' in html
    assert '<dt>Approved by</dt><dd><span class="old">–</span>' in html  # not the actor
    assert member.credit in html
    assert "approved_by_id" not in html


def test_ip_is_shown_to_admins_only(client, make_user, member, rf):
    from accounts.models import Role

    event = _event(member, member, request=rf.get("/", REMOTE_ADDR="10.9.8.7"))
    url = reverse("activity-event", args=[event.pk])

    client.force_login(make_user(Role.MEMBER))
    as_member = client.get(url).content.decode()
    client.force_login(make_user(Role.ADMIN))
    as_admin = client.get(url).content.decode()

    assert "10.9.8.7" not in as_member
    assert "<dt>IP</dt><dd>10.9.8.7</dd>" in as_admin


def test_activity_query_count_does_not_grow_with_rows(
    viewer_client, member, make_user, django_assert_max_num_queries
):
    for _ in range(5):
        _event(make_user(), member)

    with django_assert_max_num_queries(12):
        viewer_client.get(URL)


def test_a_change_to_yourself_reads_without_repeating_the_name(viewer_client, admin_user):
    event = _event(
        admin_user,
        admin_user,
        Action.USER_SUBTEAM_CHANGE,
        before={"subteam": ""},
        after={"subteam": "avionics"},
    )

    html = viewer_client.get(reverse("activity-event", args=[event.pk])).content.decode()

    assert f"{admin_user.full_name}</span> moved to Avionics</span>" in html


def test_day_header_has_full_date_and_dimension_line_with_count(viewer_client, admin_user, member):
    at = datetime(2026, 11, 26, 9, 0, tzinfo=UTC)  # a day no other test event falls on
    _event(admin_user, member, Action.USER_APPROVE, at=at)
    _event(admin_user, member, Action.USER_SUBTEAM_CHANGE, at=at + timedelta(seconds=30))
    _event(member, member, Action.USER_SIGNUP, at=at - timedelta(hours=1))

    response = viewer_client.get(URL, {"date_from": "2026-11-26", "date_to": "2026-11-26"})

    [day] = response.context["days"]
    assert len(day.items) == 2 and day.count_text == "3 events"  # merged records still count
    html = response.content.decode()
    assert '<p class="dim"><span>3 events</span></p>' in html
    label, sub = day_label(date(2026, 11, 26))  # depends on today's date
    assert f">{label} <small>{sub}</small></h2>" in html
    assert sub.startswith("Thursday 26 November")
