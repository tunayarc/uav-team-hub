"""What each check type finds: at the limit, over it, with data missing or deleted. Missing
data is never compliant (docs/plans/milestone-3b.md, "Check types")."""

from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from arch.models import Capability
from deadlines import services as calendar
from inventory import services as inventory
from logbook import services as log
from logbook.models import LogEntry, MeasurementType
from rules import checks
from rules.models import CheckState, CheckType, RuleCheck


def look(check):
    found = checks.run(check, timezone.localdate())
    return found.status, found.reason


OK = ("compliant", "ok")
OVER = ("at_risk", "over")


def unknown(reason):
    return ("not_checked", reason)


# --- the take-off mass ------------------------------------------------------------------


@pytest.fixture
def mass(active_check):
    return active_check("mass_max")


@pytest.fixture
def plane(site):
    """3400 g of aircraft and two payloads of 300 g: exactly 4000 g."""
    site.airframe = site.on("airframe", "3400")
    site.payload = site.on("payload", "300", units=2)
    return site


def test_exactly_4000_g_is_allowed(mass, plane):
    entry = plane.test(measured=[("takeoff_mass", "4000")])
    found = checks.run(mass, timezone.localdate())
    assert (found.status, found.reason, found.value) == (*OK, 4000)
    assert found.evidence == [["entry", entry.pk]]


@pytest.mark.parametrize("figure", ["parts", "scale"])
def test_one_figure_over_the_limit_is_enough(mass, plane, figure):
    plane.test(measured=[("takeoff_mass", "4000.1" if figure == "scale" else "3990")])
    if figure == "parts":
        plane.on("other", "0.1")
    entry = LogEntry.objects.get()
    found = checks.run(mass, timezone.localdate())
    assert (found.status, found.reason) == OVER
    assert found.value == Decimal("4000.1")
    if figure == "scale":
        assert found.evidence == [["entry", entry.pk]]
    else:  # every weighed unit on the aircraft, heaviest first
        assert [kind for kind, _ in found.evidence] == ["unit"] * 4
        assert found.evidence[0] == ["unit", plane.airframe.pk]


def test_over_the_limit_counts_even_while_parts_are_not_weighed(mass, plane):
    plane.on("other", "0.1")
    plane.on("sensor", "")
    assert look(mass) == OVER


def test_a_weighing_over_the_limit_counts_without_any_part(mass, site):
    site.test(measured=[("takeoff_mass", "4001")])
    assert look(mass) == OVER


def test_nothing_on_the_aircraft_is_not_compliant(mass, site):
    assert look(mass) == unknown("nothing_fitted")
    site.test(measured=[("takeoff_mass", "3500")])
    assert look(mass) == unknown("nothing_fitted")


def test_a_part_that_is_not_weighed(mass, plane):
    plane.test(measured=[("takeoff_mass", "3990")])
    part = plane.on("sensor", "").part_type
    found = checks.run(mass, timezone.localdate())
    assert (found.status, found.reason) == unknown("unweighed")
    assert found.evidence == [["part", part.pk]]


def test_both_payloads_are_on(mass, plane):
    plane.test(measured=[("takeoff_mass", "3990")])
    plane.move(plane.payload, "spare")
    assert look(mass) == unknown("payloads_missing")


@pytest.mark.parametrize(
    ("status", "grams", "expected"),
    [
        ("spare", "300", OK),
        ("spare", "300.1", unknown("heavier_payload")),
        ("ground", "300.1", unknown("heavier_payload")),
        ("spare", "", unknown("heavier_payload")),
        ("retired", "900", OK),
        ("ordered", "900", OK),
    ],
)
def test_the_heavier_payload_set_is_the_one_that_counts(mass, plane, status, grams, expected):
    plane.test(measured=[("takeoff_mass", "3990")])
    plane.unit(plane.part("payload", grams), status)
    assert look(mass) == expected


def test_a_loaded_weighing_is_needed(mass, plane):
    assert look(mass) == unknown("not_logged")
    plane.test(measured=[("takeoff_mass_unloaded", "3400")])
    assert look(mass) == unknown("not_logged")


def test_an_unloaded_weighing_never_counts(mass, plane):
    """Not under the limit, and not over it either."""
    plane.test(day=1, measured=[("takeoff_mass", "3990")])
    plane.test(measured=[("takeoff_mass_unloaded", "4500")])
    assert look(mass) == OK


def test_a_weighing_in_another_unit_is_not_read(mass, plane, mtype):
    plane.test(measured=[("takeoff_mass", "3.99")])
    MeasurementType.objects.filter(code="takeoff_mass").update(unit="kg")
    mass.measurement_type.refresh_from_db()
    assert look(mass) == unknown("other_unit")


# --- counts --------------------------------------------------------------------------------


def test_one_camera(active_check, site):
    check = active_check("unit_count")
    assert look(check) == unknown("too_few")
    first = site.on("camera")
    assert look(check) == OK
    site.unit(site.part("camera"), "spare")
    assert look(check) == OK
    second = site.on("camera")
    found = checks.run(check, timezone.localdate())
    assert (found.status, found.reason, found.value) == (*OVER, 2)
    assert found.evidence == [["unit", first.pk], ["unit", second.pk]]
    inventory.delete_unit(site.member, second.part_type_id, second.pk, "Twice")
    assert look(check) == OK


# --- measurements ----------------------------------------------------------------------------


@pytest.fixture
def reaction(active_check):
    return active_check("measurement_max")


@pytest.mark.parametrize(("value", "expected"), [("5", OK), ("5.001", OVER), ("0", OK)])
def test_the_limit_itself_is_allowed(reaction, site, value, expected):
    site.test(measured=[("failsafe_reaction", value)])
    assert look(reaction) == expected


def test_nothing_logged(reaction, site):
    assert look(reaction) == unknown("not_logged")
    entry = site.test(measured=[("failsafe_reaction", "3")])
    log.delete_entry(site.member, entry.pk, "Wrong")
    assert look(reaction) == unknown("not_logged")


def test_the_latest_is_by_date_and_then_by_writing_order(reaction, site):
    site.test(day=1, measured=[("failsafe_reaction", "3")])
    site.test(day=2, measured=[("failsafe_reaction", "9")])  # typed later, happened earlier
    assert look(reaction) == OK
    site.test(day=1, measured=[("failsafe_reaction", "9")])
    assert look(reaction) == OVER


def test_of_several_values_in_one_entry_the_worst_counts(reaction, site):
    site.test(measured=[(("failsafe_reaction"), v) for v in ("3", "5.5", "4")])
    found = checks.run(reaction, timezone.localdate())
    assert (found.status, found.value) == ("at_risk", Decimal("5.5"))


def test_an_entry_dated_in_the_future_does_not_count(reaction, site):
    """The services refuse one; an old row might still be there."""
    site.test(measured=[("failsafe_reaction", "9")])
    later = site.test(measured=[("failsafe_reaction", "3")])
    LogEntry.objects.filter(pk=later.pk).update(date=timezone.localdate() + timedelta(days=1))
    assert look(reaction) == OVER


def test_the_type_has_the_unit_of_the_rule(reaction, site):
    site.test(measured=[("failsafe_reaction", "3")])
    reaction.measurement_type.unit = "ms"
    assert look(reaction) == unknown("other_unit")


# --- capabilities ----------------------------------------------------------------------------


def test_the_latest_result_of_a_capability(active_check, site):
    check = active_check("capability")
    assert look(check) == unknown("no_result")
    site.test(day=3, results=[("fs", "success")])
    assert look(check) == OK
    site.test(day=2, results=[("fs", "partial")])
    assert look(check) == ("at_risk", "partial")
    bad = site.test(day=1, results=[("fs", "failed")])
    assert look(check) == ("at_risk", "failed")
    log.delete_entry(site.member, bad.pk, "Wrong")
    site.test(results=[("land", "success")])
    assert look(check) == ("at_risk", "partial")


def test_a_capability_that_left_the_model(active_check, site):
    check = active_check("capability")
    site.test(results=[("fs", "success")])
    Capability.objects.filter(key="fs").update(retired_at=timezone.now())
    check.capability.refresh_from_db()
    assert look(check) == unknown("not_in_model")


# --- unchanged since the inspection ------------------------------------------------------------


@pytest.fixture
def motor(active_check, site, clock):
    """A motor fitted on 5 September, an inspection on the 7th, and today is the 9th."""
    site.motor = site.on("motor", revision="A", make="custom")
    clock.day(7)
    site.mark = site.inspection(date(2027, 9, 7))
    clock.day(9)
    site.check = active_check("unchanged_since_inspection")
    return site


def test_no_change_since(motor):
    found = checks.run(motor.check, timezone.localdate())
    assert (found.status, found.reason) == OK
    assert found.applies_from == datetime(2027, 9, 7, 21, tzinfo=UTC)  # midnight in Cyprus
    assert found.evidence == [["unit", motor.motor.pk]]


def test_no_date_and_a_date_still_to_come(motor, clock):
    clock.day(7, hour=20)  # 23:00 in Cyprus, still the day of the inspection
    found = checks.run(motor.check, timezone.localdate())
    assert found.status == "compliant" and found.status_on(timezone.now()) == "not_checked"
    clock.day(7, hour=21)  # midnight in Cyprus
    assert found.status_on(timezone.now()) == "compliant"
    calendar.delete_deadline(motor.admin, motor.mark.pk, "Moved")
    assert look(motor.check) == unknown("no_inspection")


def test_another_motor_after_the_inspection(motor):
    motor.move(motor.motor, "spare")
    assert look(motor.check) == unknown("part_off")
    other = motor.on("motor")
    found = checks.run(motor.check, timezone.localdate())
    assert (found.status, found.reason) == ("at_risk", "part_changed")
    assert found.evidence == [["unit", other.pk]]
    # Taken off again: the parts match, but another motor was on the aircraft.
    motor.move(other, "spare")
    motor.move(motor.motor, "on_aircraft")
    assert look(motor.check) == unknown("changed_back")


def test_the_same_motor_off_and_on_again_is_no_change(motor):
    motor.move(motor.motor, "ground")
    motor.move(motor.motor, "on_aircraft")
    assert look(motor.check) == OK


def test_an_identical_spare(motor):
    spare = motor.unit(motor.motor.part_type, "spare")
    assert look(motor.check) == OK
    motor.move(motor.motor, "faulty")
    motor.move(spare, "on_aircraft")
    assert look(motor.check) == unknown("spare_fitted")


def test_a_fitted_unit_that_was_deleted_was_there(motor):
    unit = motor.motor
    inventory.delete_unit(motor.member, unit.part_type_id, unit.pk, "Broken")
    assert look(motor.check) == unknown("part_off")
    motor.on("motor")
    assert look(motor.check) == ("at_risk", "part_changed")


def test_a_new_revision_of_a_fitted_motor(motor):
    part = motor.edit(motor.motor.part_type, revision="B")
    assert look(motor.check) == ("at_risk", "revision_changed")
    motor.edit(part, revision="A")
    assert look(motor.check) == OK


@pytest.mark.parametrize("change", [{"name": "Other motor"}, {"category": "other"}])
def test_an_edited_part_needs_a_look(motor, change):
    motor.edit(motor.motor.part_type, **change)
    assert look(motor.check) == unknown("part_edited")


def test_bought_or_own_design_is_part_of_what_a_motor_is(active_check, site, clock):
    unit = site.on("motor")
    clock.day(7)
    site.inspection(date(2027, 9, 7))
    clock.day(9)
    site.edit(unit.part_type, make="custom")
    assert look(active_check("unchanged_since_inspection")) == unknown("part_edited")


def test_writing_down_an_unknown_maker_is_no_change(motor):
    part = motor.edit(motor.motor.part_type, manufacturer="T-Motor")
    assert look(motor.check) == OK
    inventory.move_unit(motor.member, part.pk, motor.motor.pk, "on_aircraft")
    part = motor.edit(part, mass_g="120", notes="Weighed again")
    assert look(motor.check) == OK


def test_changing_the_maker_is_a_change(active_check, site, clock):
    unit = site.on("motor", manufacturer="T-Motor")
    clock.day(7)
    site.inspection(date(2027, 9, 7))
    clock.day(9)
    site.edit(unit.part_type, manufacturer="Another maker")
    assert look(active_check("unchanged_since_inspection")) == unknown("part_edited")


def test_a_change_on_the_day_itself(motor, clock):
    """Before the inspection or after it? The app cannot know."""
    clock.day(7, hour=12)
    motor.move(motor.motor, "spare")
    motor.on("motor")
    clock.day(9)
    assert look(motor.check) == unknown("changed_that_day")
    # Each motor of that day may have been the inspected one; a third was not.
    motor.on("motor")
    assert look(motor.check) == ("at_risk", "part_changed")


def test_with_the_time_a_change_on_the_day_is_before_or_after(motor, clock):
    """14:30 in Cyprus is 11:30 UTC in September."""
    calendar.update_deadline(motor.admin, motor.mark.pk, {"time": time(14, 30)})
    clock.at = datetime(2027, 9, 7, 11, 29, 59, tzinfo=UTC)
    motor.move(motor.motor, "spare")
    new = motor.on("motor")
    assert look(motor.check) == OK  # the new motor is the inspected one
    clock.at = datetime(2027, 9, 7, 11, 30, tzinfo=UTC)
    motor.move(new, "spare")
    motor.move(motor.motor, "on_aircraft")
    # Taken off before the inspection: that motor was not inspected.
    assert look(motor.check) == ("at_risk", "part_changed")
    found = checks.run(motor.check, timezone.localdate())
    assert found.status_on(timezone.now()) == "at_risk", "on the same day"


def test_what_is_shown_before_the_inspection_is_passed(motor, clock):
    def shown():
        found = checks.run(motor.check, timezone.localdate())
        now = timezone.now()
        return found.status_on(now), checks.reason_on(found.reason, found.applies_from, now)

    clock.day(6)
    assert shown() == unknown("inspection_ahead")
    clock.day(7)
    assert shown() == unknown("inspection_today")  # it asks for the time
    calendar.update_deadline(motor.admin, motor.mark.pk, {"time": time(14, 30)})
    assert shown() == unknown("inspection_ahead")
    clock.at = datetime(2027, 9, 7, 11, 30, tzinfo=UTC)
    assert shown() == OK
    for reason in ("changed_that_day", "inspection_today"):
        assert "enter the time it was passed" in checks.Reason(reason).label


def test_the_day_is_the_teams_day(motor, clock):
    clock.day(6, hour=20)  # 6 September 23:00 in Cyprus: before the day
    motor.move(motor.motor, "spare")
    new = motor.on("motor")
    clock.day(9)
    assert look(motor.check) == OK
    clock.day(7, hour=21)  # 8 September 00:00 in Cyprus: after it
    motor.move(new, "spare")
    motor.on("motor")
    clock.day(9)
    assert look(motor.check) == ("at_risk", "part_changed")


def test_other_categories_do_not_matter(motor):
    motor.on("battery")
    motor.on("camera")
    assert look(motor.check) == OK


def test_a_new_part_filed_as_a_motor_later_is_still_new(motor):
    part = motor.on("other").part_type
    assert look(motor.check) == OK
    motor.edit(part, category="motor")
    assert look(motor.check) == ("at_risk", "part_changed")


def test_no_motor_at_all(active_check, site, clock):
    clock.day(7)
    site.inspection(date(2027, 9, 7))
    clock.day(9)
    assert look(active_check("unchanged_since_inspection")) == unknown("nothing_fitted")


def test_every_type_has_a_function_and_every_reason_fits_its_column():
    assert set(checks._TYPES) == set(CheckType)
    longest = CheckState._meta.get_field("reason").max_length
    assert all(len(code) <= longest for code in checks.Reason.values)


def test_a_mass_limit_in_another_unit_is_never_met(active_check, site):
    check = active_check("mass_max")
    site.on("battery", mass="3000")
    RuleCheck.objects.filter(pk=check.pk).update(unit="kg")
    check.refresh_from_db()
    found = checks.run(check, timezone.localdate())
    assert (found.status, found.reason) == ("not_checked", "other_unit")
