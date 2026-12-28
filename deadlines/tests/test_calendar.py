"""The Calendar page and its changes: admins only, audited, soft delete with a reason."""

import re
from datetime import date, time

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse

from audit.models import AuditEvent
from deadlines import services
from deadlines.models import Deadline

URL = reverse("calendar")
GOOD = {
    "name": "Internal design review",
    "kind": "team",
    "start_date": "2027-02-10",
    "end_date": "",
    "status": "official",
    "note": "",
    "order": "0",
}


def test_seed_has_the_eight_estimated_2027_stages_audited_as_system(db):
    seeded = list(Deadline.objects.live())

    assert [d.name for d in seeded][0] == "Application deadline"
    assert len(seeded) == 8
    assert all(d.is_estimated and d.kind == "official" for d in seeded)
    assert seeded[-1].name == "Competition week"
    assert (seeded[-1].start_date, seeded[-1].end_date) == (date(2027, 9, 8), date(2027, 9, 13))
    assert "Malatya Tulga Airport" in seeded[-1].note
    events = AuditEvent.objects.filter(action="deadline.create", target_type="deadlines.deadline")
    assert events.count() == 8
    assert all(e.actor is None for e in events)


def test_everyone_signed_in_reads_the_calendar(viewer_client):
    html = viewer_client.get(URL).content.decode()

    assert "Competition week" in html
    assert "Estimated" in html
    assert reverse("calendar-add") not in html  # no editing controls for viewers


@pytest.mark.parametrize("name", ["calendar-add", "calendar-edit", "calendar-delete"])
@pytest.mark.parametrize("role", ["viewer", "member"])
def test_non_admins_get_403_on_every_change(client, make_user, name, role, new_events):
    client.force_login(make_user(role))
    target = Deadline.objects.first()
    url = reverse(name) if name == "calendar-add" else reverse(name, args=[target.pk])

    response = client.post(url, {**GOOD, "reason": "x"})

    assert response.status_code == 403
    assert Deadline.objects.live().count() == 8
    assert new_events() == []


@pytest.mark.parametrize("name", ["calendar-add", "calendar-edit", "calendar-delete"])
def test_changes_need_post(admin_client_app, name):
    target = Deadline.objects.first()
    url = reverse(name) if name == "calendar-add" else reverse(name, args=[target.pk])

    assert admin_client_app.get(url).status_code == 405


def test_admin_adds_a_team_milestone(admin_client_app, admin_user, new_events):
    response = admin_client_app.post(reverse("calendar-add"), GOOD)

    added = Deadline.objects.get(name="Internal design review")
    assert response["Location"] == f"{URL}#date-{added.pk}"
    [event] = new_events()
    assert (event.action, event.actor, event.after["kind"]) == (
        "deadline.create",
        admin_user,
        "team",
    )
    # It now shows in the phase bar, as a team milestone.
    html = admin_client_app.get(reverse("log")).content.decode()
    assert "Team milestone: Internal design review" in html


def test_end_before_start_is_refused_with_the_form_kept(admin_client_app):
    response = admin_client_app.post(
        reverse("calendar-add"), {**GOOD, "start_date": "2027-03-10", "end_date": "2027-03-01"}
    )

    assert response.status_code == 400
    assert "The last day cannot be before the first day." in response.content.decode()
    assert not Deadline.objects.filter(name=GOOD["name"]).exists()


def test_admin_marks_a_date_official(admin_client_app, admin_user, new_events):
    target = Deadline.objects.get(name="PSR results")
    data = {
        **GOOD,
        "name": target.name,
        "kind": "official",
        "start_date": "2027-04-13",
        "end_date": "2027-04-17",
        "status": "official",
        "note": target.note,
        "order": target.order,
    }

    admin_client_app.post(reverse("calendar-edit", args=[target.pk]), data)

    target.refresh_from_db()
    assert target.status == "official"
    [event] = new_events()
    assert (event.before, event.after) == ({"status": "estimated"}, {"status": "official"})
    html = admin_client_app.get(reverse("activity-event", args=[event.pk])).content.decode()
    assert f"</i>{admin_user.full_name}</span> marked <b>PSR results</b> Official</span>" in html
    assert '<dt>Date is</dt><dd><span class="old">Estimated</span>' in html


def test_saving_without_changes_writes_no_event(admin_user, new_events):
    target = Deadline.objects.first()
    data = {f: getattr(target, f) for f in services.FIELDS}

    services.update_deadline(admin_user, target.pk, data)

    assert new_events() == []


def test_delete_is_soft_and_needs_a_reason(admin_client_app, admin_user, new_events):
    target = Deadline.objects.get(name="PSR results")

    admin_client_app.post(reverse("calendar-delete", args=[target.pk]), {"reason": ""})
    assert Deadline.objects.live().filter(pk=target.pk).exists()

    admin_client_app.post(reverse("calendar-delete", args=[target.pk]), {"reason": "Merged"})

    target.refresh_from_db()
    assert (
        target.deleted_at and target.deleted_by == admin_user and target.delete_reason == "Merged"
    )
    assert f'id="date-{target.pk}"' not in admin_client_app.get(URL).content.decode()
    [event] = new_events()
    assert (event.action, event.reason) == ("deadline.delete", "Merged")


def test_services_refuse_non_admins(member):
    target = Deadline.objects.first()
    with pytest.raises(PermissionDenied):
        services.create_deadline(member, {"name": "x", "start_date": date(2027, 1, 1)})
    with pytest.raises(PermissionDenied):
        services.update_deadline(member, target.pk, {"name": "y"})
    with pytest.raises(PermissionDenied):
        services.delete_deadline(member, target.pk, "why")


def test_deleted_date_cannot_be_edited(admin_user):
    target = Deadline.objects.first()
    services.delete_deadline(admin_user, target.pk, "Gone")

    with pytest.raises(ValidationError):
        services.update_deadline(admin_user, target.pk, {"name": "Back"})


def test_add_and_edit_forms_carry_the_time_of_day(admin_client_app, admin_user):
    # Without the field in the form, saving an edit would post no time and erase it.
    target = Deadline.objects.get(name="Application deadline")
    services.update_deadline(admin_user, target.pk, {"time": time(23, 59)})

    html = admin_client_app.get(reverse("calendar")).content.decode()

    assert html.count('name="time"') == Deadline.objects.live().count() + 1  # each edit + add
    assert 'name="time" value="23:59"' in html


def test_calendar_forms_have_unique_ids(admin_client_app):
    html = admin_client_app.get(reverse("calendar")).content.decode()
    ids = re.findall(r'\sid="([^"]+)"', html)
    assert ids and len(ids) == len(set(ids)), sorted(i for i in ids if ids.count(i) > 1)


# --- the technical inspection (SPEC §10e, D48) ------------------------------------------------

INSPECTION = {**GOOD, "name": "Technical inspection", "is_inspection": "on"}
TAKEN = "Another date is already marked as the technical inspection"


@pytest.fixture
def inspection(admin_user):
    return services.create_deadline(
        admin_user,
        {
            "name": "Technical inspection",
            "kind": "team",
            "start_date": date(2027, 9, 7),
            "is_inspection": True,
        },
    )


def test_admin_marks_the_inspection(admin_client_app, admin_user, new_events):
    admin_client_app.post(reverse("calendar-add"), INSPECTION)

    added = Deadline.objects.get(is_inspection=True)
    [event] = new_events()
    assert event.after["is_inspection"] is True
    page = admin_client_app.get(URL).content.decode()
    assert '<span class="badge">Technical inspection</span>' in page

    # Saving it again keeps the mark: it is not "another" inspection.
    edit = reverse("calendar-edit", args=[added.pk])
    assert admin_client_app.post(edit, {**INSPECTION, "note": "Bring the box"}).status_code == 302
    added.refresh_from_db()
    assert added.is_inspection and added.note == "Bring the box"

    # Without the tick the mark is gone, and the history says so.
    admin_client_app.post(edit, {**GOOD, "name": added.name, "note": added.note})
    added.refresh_from_db()
    event = new_events()[-1]
    assert not added.is_inspection
    assert (event.before, event.after) == ({"is_inspection": True}, {"is_inspection": False})
    html = admin_client_app.get(reverse("activity-event", args=[event.pk])).content.decode()
    assert "changed inspection mark" in html
    assert '<dt>Technical inspection</dt><dd><span class="old">Yes</span>' in html


@pytest.mark.parametrize(
    "change", [{"kind": "official"}, {"end_date": "2027-02-11"}], ids=["competition", "range"]
)
def test_the_inspection_is_one_day_of_our_team(admin_client_app, change):
    response = admin_client_app.post(reverse("calendar-add"), {**INSPECTION, **change})

    assert response.status_code == 400
    assert "Only a team milestone on a single day" in response.content.decode()
    assert not Deadline.objects.filter(is_inspection=True).exists()


def test_there_is_one_inspection_at_a_time(admin_client_app, admin_user, inspection):
    response = admin_client_app.post(reverse("calendar-add"), {**INSPECTION, "name": "Second"})
    assert response.status_code == 400 and TAKEN in response.content.decode()

    services.delete_deadline(admin_user, inspection.pk, "Moved")
    assert admin_client_app.post(reverse("calendar-add"), INSPECTION).status_code == 302


def test_a_second_mark_at_the_same_moment_gets_the_same_message(
    admin_user, inspection, monkeypatch
):
    """The other admin's mark arrives after the check and before the save."""
    monkeypatch.setattr(Deadline, "full_clean", lambda self, **kwargs: None)
    with pytest.raises(ValidationError, match=TAKEN):
        services.create_deadline(
            admin_user,
            {
                "name": "Second",
                "kind": "team",
                "start_date": date(2027, 9, 6),
                "is_inspection": True,
            },
        )
    assert Deadline.objects.live().filter(is_inspection=True).get() == inspection


@pytest.mark.parametrize("change", [{"kind": "official"}, {"end_date": date(2027, 9, 9)}])
def test_the_database_refuses_another_kind_of_inspection(inspection, change):
    with pytest.raises(IntegrityError), transaction.atomic():
        Deadline.objects.filter(pk=inspection.pk).update(**change)


def test_a_new_date_that_is_no_inspection_does_not_mention_it(admin_client_app, new_events):
    admin_client_app.post(reverse("calendar-add"), GOOD)
    [event] = new_events()
    html = admin_client_app.get(reverse("activity-event", args=[event.pk])).content.decode()
    assert "<dt>Technical inspection</dt>" not in html


def test_a_role_taken_away_during_the_request_counts(admin_user, inspection, new_events):
    start = len(new_events())
    type(admin_user).objects.filter(pk=admin_user.pk).update(role="member")
    assert admin_user.is_app_admin  # as the request still has it
    data = {"name": "Late", "kind": "team", "start_date": date(2027, 9, 1)}
    for work in (
        lambda: services.create_deadline(admin_user, data),
        lambda: services.update_deadline(admin_user, inspection.pk, {"name": "Late"}),
        lambda: services.delete_deadline(admin_user, inspection.pk, "Late"),
    ):
        with pytest.raises(PermissionDenied):
            work()
    assert new_events()[start:] == []


def test_text_is_cleaned_before_it_reaches_the_audit_trail(admin_user, new_events):
    data = {"name": "Test\u202e day", "kind": "team", "start_date": date(2027, 9, 1)}
    row = services.create_deadline(admin_user, {**data, "note": "One\x00\r\nTwo\u200b"})
    assert (row.name, row.note) == ("Test day", "One\nTwo")
    with pytest.raises(ValidationError, match="Keep the note"):
        services.update_deadline(admin_user, row.pk, {"note": "x" * 2001})
    with pytest.raises(ValidationError, match="500 characters"):
        services.delete_deadline(admin_user, row.pk, "x" * 501)
    services.delete_deadline(admin_user, row.pk, "Twice\u202e\n over")
    assert new_events()[-1].reason == "Twice over"
