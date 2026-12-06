import pytest
from django.core.exceptions import PermissionDenied, ValidationError

from audit.actions import Action
from progress import services
from progress.models import Item, Origin, Phase


def item(key="p1a"):
    return Item.objects.get(key=key)


def test_tick_is_one_tap_and_idempotent(imported, member, new_events):
    services.tick(member, item().pk)
    services.tick(member, item().pk)

    ticked = item()
    assert ticked.checked_by == member and ticked.checked_at is not None
    [event] = new_events()
    assert event.action == Action.PROGRESS_TICK
    assert event.after["phase"] == "p1"


def test_untick_needs_a_reason(imported, member, new_events):
    services.tick(member, item().pk)
    with pytest.raises(ValidationError):
        services.untick(member, item().pk, "  ")
    assert item().is_checked

    services.untick(member, item().pk, "The test was on the old prop")

    assert not item().is_checked and item().checked_by is None
    tick_event, untick_event = new_events()
    assert untick_event.action == Action.PROGRESS_UNTICK
    assert untick_event.reason == "The test was on the old prop"
    assert untick_event.before["checked_by"] == member.pk


def test_untick_of_an_unticked_step_writes_nothing(imported, member, new_events):
    services.untick(member, item().pk, "why not")
    assert new_events() == []


def test_viewer_cannot_change_the_rail(imported, viewer):
    for call in (
        lambda: services.tick(viewer, item().pk),
        lambda: services.untick(viewer, item().pk, "x"),
        lambda: services.add_item(viewer, Phase.objects.first(), "Step"),
        lambda: services.delete_item(viewer, item().pk, "x"),
    ):
        with pytest.raises(PermissionDenied):
            call()


def test_add_and_delete_a_team_step(imported, member, new_events):
    phase = Phase.objects.get(key="p2")
    step = services.add_item(member, phase, "  Bench-test\x07 the   ESC ")

    assert (step.text, step.origin, step.created_by, step.key) == (
        "Bench-test the ESC",
        Origin.TEAM,
        member,
        None,
    )
    assert step.order > max(i.order for i in phase.items.exclude(pk=step.pk))
    with pytest.raises(ValidationError):
        services.delete_item(member, step.pk, "")

    services.delete_item(member, step.pk, "Duplicate of p2c")

    step.refresh_from_db()
    assert step.deleted_at is not None and step.deleted_by == member
    assert not Item.objects.live().filter(pk=step.pk).exists()
    assert [e.action for e in new_events()] == [
        Action.PROGRESS_ITEM_ADD,
        Action.PROGRESS_ITEM_DELETE,
    ]


def test_model_steps_cannot_be_deleted(imported, member):
    with pytest.raises(ValidationError, match="model.json"):
        services.delete_item(member, item().pk, "Not needed")


def test_deleted_step_cannot_be_ticked(imported, member):
    step = services.add_item(member, Phase.objects.get(key="p2"), "Temporary")
    services.delete_item(member, step.pk, "Gone")
    with pytest.raises(ValidationError):
        services.tick(member, step.pk)


@pytest.mark.parametrize("text", ["", "   ", "x" * 201])
def test_step_text_is_checked(imported, member, text):
    with pytest.raises(ValidationError):
        services.add_item(member, Phase.objects.first(), text)


def test_rail_counts(imported, member):
    services.tick(member, item("p1a").pk)
    rail = services.rail()
    assert rail.total == 53
    assert rail.done == 1
    assert rail.percent == 2
    assert rail.phase("p1").done == 1
    assert [p.phase.key for p in rail.phases] == ["p0", "pD", "p1", "p2", "p3", "p4"]
