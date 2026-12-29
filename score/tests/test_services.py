"""Changing base values and estimates: the right role on the server, sensible numbers, one
audit event each, and words for the Activity page."""

from decimal import Decimal

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.urls import reverse

from accounts.models import Role, User
from score.models import BaseValue, Estimate
from score.services import set_base_value, set_estimate

pytestmark = pytest.mark.django_db


def base(actor, quantity="mass", slot="typical", value="1700", **fields):
    fields = {"status": "assumption", "source": "Judgement", **fields}
    return set_base_value(actor, quantity, slot, value=value, **fields)


def value_of(quantity, slot) -> Decimal:
    return BaseValue.objects.get(quantity=quantity, slot=slot).value


# --- base values ---------------------------------------------------------------------------------


def test_an_admin_changes_a_base_value_in_one_event(admin_user, new_events):
    row = base(admin_user, value="1650,5", status="calibrated", source="Team X, 2026-12-30")
    row.refresh_from_db()
    assert (row.value, row.status, row.updated_by) == (Decimal("1650.5"), "calibrated", admin_user)
    [event] = new_events()
    assert (event.action, event.actor) == ("score.base_value", admin_user)
    assert (event.target_type, event.target_id) == ("score.basevalue", "mass")
    assert event.before["typical"]["value"] == "1600"
    assert event.after == {
        "typical": {"value": "1650.5", "status": "calibrated", "source": "Team X, 2026-12-30"}
    }
    base(admin_user, value="1650.50", status="calibrated", source="Team X, 2026-12-30")
    assert len(new_events()) == 1  # nothing changed


@pytest.mark.parametrize("role", [Role.VIEWER, Role.MEMBER])
def test_only_an_admin_changes_base_values(make_user, new_events, role):
    user = make_user(role)
    with pytest.raises(PermissionDenied):
        base(user)
    assert value_of("mass", "typical") == 1600 and new_events() == []


def test_the_role_is_read_from_the_database(admin_user, new_events):
    User.objects.filter(pk=admin_user.pk).update(role=Role.MEMBER)
    with pytest.raises(PermissionDenied):
        base(admin_user)  # the object still says admin
    User.objects.filter(pk=admin_user.pk).update(is_active=False)
    for actor in (admin_user, None):
        with pytest.raises(PermissionDenied):
            set_estimate(actor, "box", "50")
    assert new_events() == []


@pytest.mark.parametrize(
    ("quantity", "slot", "value", "message"),
    [
        ("mass", "typical", "2300", "must go down"),
        ("mass", "strong", "1700", "must go down"),
        ("mass", "strong", "1100", "lowest realistic"),
        ("mass", "low", "1201", "lowest realistic"),
        ("payload", "typical", "2500", "must go up"),
        ("video", "step", "11", "10 points"),
        ("mass", "typical", "0", "above 0"),
        ("mass", "typical", "-5", "from 0"),
        ("mass", "typical", "NaN", "Enter a number"),
        ("mass", "typical", "", "Enter a number"),
        ("mass", "typical", "1600.0001", "3 decimals"),
        ("payload", "low", "100", "no such base value"),
        ("wings", "low", "100", "no such base value"),
    ],
)
def test_a_wrong_base_value_changes_nothing(admin_user, new_events, quantity, slot, value, message):
    before = list(BaseValue.objects.values_list("pk", "value"))
    with pytest.raises(ValidationError, match=message):
        base(admin_user, quantity, slot, value)
    assert list(BaseValue.objects.values_list("pk", "value")) == before and new_events() == []


@pytest.mark.parametrize("fields", [{"source": " "}, {"source": "x" * 301}, {"status": "fact"}])
def test_a_base_value_needs_a_source_and_a_status(admin_user, new_events, fields):
    with pytest.raises(ValidationError):
        base(admin_user, **fields)
    assert new_events() == []


# --- estimates ----------------------------------------------------------------------


def test_a_member_estimates_changes_and_takes_back(member, new_events):
    row = set_estimate(member, "box", "50", "From the CAD model")
    assert (row.value, row.note, row.updated_by) == (50, "From the CAD model", member)
    set_estimate(member, "box", "50", "From the CAD model")  # nothing changed
    set_estimate(member, "box", "45.5", "Smaller lid")
    set_estimate(member, "box", "")
    row = Estimate.objects.get()
    assert (row.value, row.note) == (None, "")
    assert [(e.action, e.before["value"], e.after["value"]) for e in new_events()] == [
        ("score.estimate", None, "50"),
        ("score.estimate", "50", "45.5"),
        ("score.estimate", "45.5", None),
    ]
    assert "CAD" not in str([(e.before, e.after, e.reason) for e in new_events()])


def test_there_is_nothing_to_take_back(member, new_events):
    assert set_estimate(member, "box", None) is None
    assert not Estimate.objects.exists() and new_events() == []


def test_a_viewer_cannot_estimate(viewer, new_events):
    with pytest.raises(PermissionDenied):
        set_estimate(viewer, "box", "50")
    assert not Estimate.objects.exists() and new_events() == []


@pytest.mark.parametrize(
    ("quantity", "value", "note", "message"),
    [
        ("box", "0", "", "divides by it"),
        ("time2", "0", "", "divides by it"),
        ("video", "10.5", "", "0 to 10"),
        ("autonomous", "0.7", "", "yes or no"),
        ("mass", "2 kg", "", "Enter a number"),
        ("mass", "Infinity", "", "Enter a number"),
        ("mass", "1e12", "", "from 0"),
        ("setup", "100", "", "no such value"),
        ("box", "50", "x" * 301, "300 characters"),
    ],
)
def test_a_wrong_estimate_changes_nothing(member, new_events, quantity, value, note, message):
    with pytest.raises(ValidationError, match=message):
        set_estimate(member, quantity, value, note)
    assert not Estimate.objects.exists() and new_events() == []


def test_the_drop_and_the_payload_can_be_zero(member):
    assert set_estimate(member, "drop_2x2", "0").value == 0
    assert set_estimate(member, "autonomous", "1").value == 1


# --- the Activity page --------------------------------------------------------------


def test_the_activity_page_says_what_changed(admin_client_app, admin_user, new_events):
    base(admin_user, value="1700", source="Team <b>X</b>")
    set_estimate(admin_user, "setup1", "160")
    set_estimate(admin_user, "autonomous", "1")
    set_estimate(admin_user, "autonomous", "")
    pages = [
        admin_client_app.get(reverse("activity-event", args=[event.pk])).content.decode()
        for event in new_events()
    ]
    for text in ("changed the base values of", "Empty mass", "Typical field"):
        assert text in pages[0]
    assert "1600 g (assumption: Judgement, around our own" in pages[0]
    assert "1700 g (assumption: Team &lt;b&gt;X&lt;/b&gt;)" in pages[0]
    assert "our setup time, Task 1" in pages[1] and "160 s" in pages[1]
    assert "autonomous take-off and landing" in pages[2] and "Yes" in pages[2]
    assert "took back the estimate of" in pages[3]
    assert admin_client_app.get(reverse("activity")).status_code == 200
