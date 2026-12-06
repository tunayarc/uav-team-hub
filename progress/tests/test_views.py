"""Tick, untick, add and delete on the rail through HTTP (SPEC §5): the role is checked
by the server, forged fields are ignored, and each change writes one audit event."""

import pytest
from django.urls import reverse

from audit.actions import Action
from progress.models import Item, Origin, Phase

PAGE = reverse("architecture")


@pytest.fixture
def step(imported):
    return Item.objects.live().filter(checked_at__isnull=True).first()


def url(name, item):
    return reverse(name, args=[item.pk])


@pytest.mark.parametrize("name", ["progress-tick", "progress-untick", "progress-delete"])
def test_viewer_cannot_change_a_step(viewer_client, step, new_events, name):
    response = viewer_client.post(url(name, step), {"reason": "x"})

    assert response.status_code == 403
    assert new_events() == []


def test_anonymous_tick_goes_to_sign_in(client, step, new_events):
    response = client.post(url("progress-tick", step))

    assert response.status_code == 302
    assert reverse("account_login") in response["Location"]
    assert new_events() == []


def test_viewer_cannot_add_a_step(viewer_client, imported, new_events):
    phase = Phase.objects.first()

    response = viewer_client.post(reverse("progress-add"), {"phase": phase.pk, "text": "x"})

    assert response.status_code == 403
    assert new_events() == []


@pytest.mark.parametrize("name", ["progress-tick", "progress-untick", "progress-delete"])
def test_writes_are_post_only(member_client, step, name):
    assert member_client.get(url(name, step)).status_code == 405


def test_member_ticks_a_step(member_client, member, step, new_events):
    response = member_client.post(url("progress-tick", step), {"layer": "sa"})

    assert response.status_code == 302
    assert response["Location"] == f"{PAGE}?layer=sa#item-{step.pk}"
    step.refresh_from_db()
    assert step.checked_by == member
    assert [e.action for e in new_events()] == [Action.PROGRESS_TICK]


def test_forged_checked_by_and_origin_are_ignored(member_client, member, viewer, step, new_events):
    member_client.post(
        url("progress-tick", step), {"checked_by": viewer.pk, "checked_at": "2020-01-01"}
    )

    step.refresh_from_db()
    assert step.checked_by == member
    assert step.checked_at.year != 2020


def test_ticking_twice_writes_one_event(member_client, step, new_events):
    member_client.post(url("progress-tick", step))
    member_client.post(url("progress-tick", step))

    assert len(new_events()) == 1


def test_untick_needs_a_reason(member_client, step, new_events):
    member_client.post(url("progress-tick", step))

    response = member_client.post(url("progress-untick", step), {"reason": "  "})

    assert response.status_code == 302
    step.refresh_from_db()
    assert step.is_checked
    assert [e.action for e in new_events()] == [Action.PROGRESS_TICK]


def test_member_unticks_with_a_reason(member_client, step, new_events):
    member_client.post(url("progress-tick", step))

    member_client.post(url("progress-untick", step), {"reason": "Used the old propeller"})

    step.refresh_from_db()
    assert not step.is_checked
    events = new_events()
    assert [e.action for e in events] == [Action.PROGRESS_TICK, Action.PROGRESS_UNTICK]
    assert events[-1].reason == "Used the old propeller"


def test_member_adds_a_step_and_forged_origin_is_ignored(
    member_client, member, imported, new_events
):
    phase = Phase.objects.get(key="p1")

    response = member_client.post(
        reverse("progress-add"),
        {"phase": phase.pk, "text": "Bench-test the ESC", "origin": "model", "key": "p1z"},
    )

    item = Item.objects.get(text="Bench-test the ESC")
    assert response["Location"] == f"{PAGE}?layer=oa#item-{item.pk}"
    assert (item.origin, item.key, item.created_by) == (Origin.TEAM, None, member)
    assert [e.action for e in new_events()] == [Action.PROGRESS_ITEM_ADD]


def test_adding_an_empty_step_is_refused(member_client, imported, new_events):
    phase = Phase.objects.first()

    response = member_client.post(reverse("progress-add"), {"phase": phase.pk, "text": " "})

    assert response["Location"].endswith("#add-step")
    assert new_events() == []


def test_a_model_step_cannot_be_deleted(member_client, step, new_events):
    member_client.post(url("progress-delete", step), {"reason": "Not needed"})

    assert Item.objects.live().filter(pk=step.pk).exists()
    assert new_events() == []


def test_member_deletes_a_team_step_with_a_reason(member_client, imported, new_events):
    phase = Phase.objects.get(key="p1")
    member_client.post(reverse("progress-add"), {"phase": phase.pk, "text": "Duplicate"})
    item = Item.objects.get(text="Duplicate")

    response = member_client.post(url("progress-delete", item), {"reason": "Same as the ESC test"})

    assert response["Location"].endswith("#phase-p1")
    item.refresh_from_db()
    assert item.deleted_at is not None
    assert [e.action for e in new_events()] == [
        Action.PROGRESS_ITEM_ADD,
        Action.PROGRESS_ITEM_DELETE,
    ]


def test_a_deleted_step_is_404(member_client, imported):
    phase = Phase.objects.get(key="p1")
    member_client.post(reverse("progress-add"), {"phase": phase.pk, "text": "Gone"})
    item = Item.objects.get(text="Gone")
    member_client.post(url("progress-delete", item), {"reason": "Duplicate"})

    assert member_client.post(url("progress-tick", item)).status_code == 404


def test_a_ticked_step_shows_the_person_and_seeded_ones_say_imported(member_client, member, step):
    member_client.post(url("progress-tick", step))
    other = Item.objects.live().filter(checked_at__isnull=True).first()
    Item.objects.filter(pk=other.pk).update(checked_at=step.checked_at or "2026-12-01T10:00Z")

    html = member_client.get(PAGE).content.decode()

    assert member.full_name in html
    assert "imported" in html
