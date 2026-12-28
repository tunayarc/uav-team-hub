"""Alerts are raised once, cleared once, only when the rule is shown to be met, and nobody
can make one go away in another manner (D43, D72)."""

from datetime import date
from decimal import Decimal
from io import StringIO

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.management import call_command
from django.db import OperationalError, connection, transaction
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from audit.models import AuditEvent
from deadlines import services as calendar
from logbook import services as log
from logbook.models import Measurement
from rules import checks, services
from rules.models import Alert, CheckState, RulebookVersion


def recheck(source="rules", cause=None):
    with transaction.atomic():
        return services.recheck(source, cause)


def last_event():
    return AuditEvent.objects.order_by("-pk").first()


def open_alerts():
    return Alert.objects.filter(cleared_at__isnull=True).count()


def actions(events):
    return [event.action for event in events if event.action.startswith(("alert", "check"))]


@pytest.fixture
def reaction(active_check):
    return active_check("measurement_max")


def state(check):
    return CheckState.objects.get(check_row=check)


# --- raised once, cleared once ------------------


def test_an_alert_from_raised_to_cleared(reaction, site, new_events):
    start = len(new_events())
    entry = site.test(day=2, measured=[("failsafe_reaction", "6.2")])
    alert = Alert.objects.get()
    assert (alert.raised_value, alert.raised_limit) == (Decimal("6.2"), 5)

    # Another failing value is no new alert and no new event; the state follows it.
    site.test(day=1, measured=[("failsafe_reaction", "7")])
    assert state(reaction).value == 7
    assert open_alerts() == 1

    good = site.test(measured=[("failsafe_reaction", "4")])
    alert.refresh_from_db()
    assert (alert.cleared_value, alert.clear_reason) == (4, "compliant")
    result = recheck("log")
    assert not result.raised and not result.cleared

    events = [event for event in new_events()[start:] if event.action.startswith("alert")]
    assert actions(events) == ["alert.raise", "alert.clear"]
    raised, cleared = events
    assert raised.actor is None and cleared.actor is None
    assert raised.after == {
        "rule": reaction.rule.code,
        "version": "2026 V7",
        "check": "Failsafe reaction time",
        "limit": "5",
        "unit": "s",
        "value": "6.2",
        "reason": "over",
        "cause": AuditEvent.objects.get(action="log.create", target_id=str(entry.pk)).pk,
        "cause_actor": site.member.pk,
    }
    cause = AuditEvent.objects.get(action="log.create", target_id=str(good.pk))
    assert cleared.after["cause"] == cause.pk and cleared.after["value"] == "4"


def test_a_state_that_did_not_change_is_not_written(reaction, site):
    site.test(measured=[("failsafe_reaction", "4")])
    recheck("log")
    first = state(reaction).checked_at
    recheck("log")
    assert state(reaction).checked_at == first


def test_only_the_checks_of_the_source_run(active_check, site):
    log_check, unit_check = active_check("measurement_max"), active_check("unit_count")
    recheck("log")
    assert CheckState.objects.filter(check_row=log_check).exists()
    assert not CheckState.objects.filter(check_row=unit_check).exists()
    assert recheck("inventory").checked == 1
    assert recheck("rules").checked == 2


def test_only_the_active_version_is_checked(rows, mtype, site):
    fields = {"limit": 5, "unit": "s", "measurement_type": mtype("failsafe_reaction")}
    rows.check(rows.rule(), type="measurement_max", **fields)  # in a draft
    version = rows.active()
    rows.check(rows.rule(version), type="measurement_max", **fields, **rows.deleted())
    rows.check(rows.rule(version, **rows.deleted()), type="measurement_max", **fields)
    site.test(measured=[("failsafe_reaction", "9")])
    assert recheck("log").checked == 0 and not Alert.objects.exists()


def test_recheck_needs_the_transaction_of_the_change(monkeypatch):
    class Outside:
        in_atomic_block = False

    monkeypatch.setattr(services.transaction, "get_connection", Outside)
    with pytest.raises(RuntimeError, match="inside the transaction"):
        services.recheck("log")


def test_a_change_that_fails_leaves_no_alert(reaction, site):
    with pytest.raises(ZeroDivisionError), transaction.atomic():
        site.test(measured=[("failsafe_reaction", "9")])
        services.recheck("log")
        raise ZeroDivisionError
    assert not Alert.objects.exists() and not CheckState.objects.exists()


# --- an alert cannot be silenced ------------------


def silenced(check, source="rules"):
    """Run the checks again; the alert must stay open."""
    result = recheck(source)
    assert not result.cleared and open_alerts() == 1
    return state(check)


def test_deleting_the_entry_leaves_the_alert_open(reaction, site):
    entry = site.test(measured=[("failsafe_reaction", "9")])
    recheck("log")
    log.delete_entry(site.member, entry.pk, "Wrong")
    found = silenced(reaction, "log")
    assert (found.status, found.reason) == ("not_checked", "not_logged")


def test_emptying_a_mass_leaves_the_alert_open(active_check, site):
    check = active_check("mass_max")
    heavy = site.on("airframe", "4100")
    recheck("inventory")
    assert open_alerts() == 1
    site.edit(heavy.part_type, mass_g="")
    assert silenced(check, "inventory").reason == "unweighed"
    site.move(heavy, "spare")
    assert silenced(check, "inventory").reason == "nothing_fitted"


def test_retiring_a_capability_leaves_the_alert_open(active_check, site):
    check = active_check("capability")
    site.test(results=[("fs", "failed")])
    recheck("log")
    type(check.capability).objects.filter(key="fs").update(retired_at=timezone.now())
    assert silenced(check, "model").reason == "not_in_model"


@pytest.fixture
def swapped(active_check, site, clock):
    """Another motor was fitted on 8 September, after the inspection of the 7th."""
    check = active_check("unchanged_since_inspection")
    old = site.on("motor")
    clock.day(7)
    site.mark = site.inspection(date(2027, 9, 7))
    clock.day(8)
    site.move(old, "spare")
    new = site.on("motor")
    recheck("inventory", last_event())
    assert open_alerts() == 1
    clock.day(12)
    site.check, site.old, site.new = check, old, new
    return site


@pytest.mark.parametrize(
    ("day", "reason"),
    [(20, "ok"), (10, "date_moved"), (8, "changed_that_day")],
    ids=["ahead", "after the change", "the day of the change"],
)
def test_moving_the_inspection_leaves_the_alert_open(swapped, clock, day, reason):
    swapped.move_inspection(swapped.mark, date(2027, 9, day))
    found = silenced(swapped.check, "calendar")
    assert found.status_on(timezone.localdate()) == "not_checked"
    assert found.reason == reason
    if day == 20:  # the new day passes, and the parts are still not the inspected ones
        clock.day(25)
        assert silenced(swapped.check, "inventory").reason == "date_moved"


def test_a_new_mark_or_none_leaves_the_alert_open(swapped):
    calendar.delete_deadline(swapped.admin, swapped.mark.pk, "Wrong")
    assert silenced(swapped.check, "calendar").reason == "no_inspection"
    swapped.inspection(date(2027, 9, 10))
    assert silenced(swapped.check, "calendar").reason == "date_moved"


def test_changing_the_category_leaves_the_alert_open(swapped):
    swapped.edit(swapped.new.part_type, category="other")
    assert silenced(swapped.check, "inventory").status == "not_checked"


def test_changing_back_leaves_the_alert_open(swapped):
    swapped.move(swapped.new, "spare")
    swapped.move(swapped.old, "on_aircraft")
    assert silenced(swapped.check, "inventory").reason == "changed_back"


def test_undoing_a_mistyped_revision_clears_the_alert(active_check, site, clock):
    active_check("unchanged_since_inspection")
    unit = site.on("motor", make="custom", revision="A")
    clock.day(7)
    site.inspection(date(2027, 9, 7))
    clock.day(9)
    part = site.edit(unit.part_type, revision="B")
    assert open_alerts() == 1
    site.edit(part, revision="A")
    assert open_alerts() == 0 and Alert.objects.count() == 1


def test_a_date_moved_before_the_change_still_shows_it(swapped):
    swapped.move_inspection(swapped.mark, date(2027, 9, 6))
    assert silenced(swapped.check, "calendar").status == "at_risk"


# --- a check that cannot run ------------------


def test_a_program_error_keeps_the_save_the_result_and_the_alert(
    reaction, site, monkeypatch, new_events
):
    site.test(measured=[("failsafe_reaction", "9")])
    recheck("log")
    start = len(new_events())

    def broken(check, today):
        raise KeyError("a bug")

    monkeypatch.setitem(checks._TYPES, "measurement_max", broken)
    with transaction.atomic():
        entry = site.test(measured=[("failsafe_reaction", "3")])
        assert [c.pk for c in services.recheck("log", last_event()).failed] == [reaction.pk]
    recheck("log")  # it still fails: no second event

    entry.refresh_from_db()  # the member's entry is saved
    found = state(reaction)
    assert (found.status, found.value) == ("at_risk", 9) and found.error_at
    assert open_alerts() == 1
    [event] = [e for e in new_events()[start:] if e.action == "check.error"]
    assert (
        event.after["rule"] == reaction.rule.code and event.after["cause_actor"] == site.member.pk
    )

    monkeypatch.undo()
    assert len(recheck("log").cleared) == 1
    assert state(reaction).error_at is None


def test_the_first_run_can_fail_too(reaction, site, monkeypatch):
    def broken(check, today):
        raise KeyError("a bug")

    monkeypatch.setitem(checks._TYPES, "measurement_max", broken)
    recheck("log")
    found = state(reaction)
    assert (found.status, found.reason) == ("not_checked", "error") and found.error_at


def test_a_database_error_in_a_check_does_not_break_the_save(reaction, site, monkeypatch):
    """On PostgreSQL the rest of the transaction would fail without the savepoint."""

    def broken(check, today):
        with connection.cursor() as cursor:
            cursor.execute("INSERT INTO rules_ruleguard (id) VALUES (1)")

    monkeypatch.setitem(checks._TYPES, "measurement_max", broken)
    with transaction.atomic():
        entry = site.test()
        assert len(services.recheck("log").failed) == 1
    assert log.LogEntry.objects.filter(pk=entry.pk).exists()


def test_a_lost_connection_is_not_swallowed(reaction, site, monkeypatch):
    def broken(check, today):
        raise OperationalError("deadlock detected")

    monkeypatch.setitem(checks._TYPES, "measurement_max", broken)
    with pytest.raises(OperationalError):
        recheck("log")


# --- one check at the end of an import ------------------


def test_a_batch_checks_once_at_the_end(reaction, active_check, site):
    active_check("unit_count")
    with transaction.atomic(), services.batched():
        for value in ("9", "3"):  # over the limit in between only
            site.test(measured=[("failsafe_reaction", value)])
            services.recheck("log", last_event())
        with services.batched():
            services.recheck("inventory")
        assert not CheckState.objects.exists()
    assert not Alert.objects.exists()
    assert CheckState.objects.count() == 2


def test_a_batch_that_fails_checks_nothing(reaction, site, monkeypatch):
    monkeypatch.setattr(services, "_run", lambda *args: pytest.fail("checked"))
    with pytest.raises(ZeroDivisionError), transaction.atomic(), services.batched():
        services.recheck("log")
        raise ZeroDivisionError
    with transaction.atomic(), services.batched():
        pass  # nothing changed, nothing to check


# --- activating a version ------------------


def second_version(rows, mtype, limit):
    version = rows.version(year=2027, revision="V1")
    kind = mtype("failsafe_reaction")
    fields = {"limit": limit, "unit": "s", "measurement_type": kind}
    rows.check(rows.rule(version), type="measurement_max", **fields)
    return version


@pytest.mark.parametrize(("limit", "still"), [(4, True), (10, False)])
def test_activating_a_version_checks_the_site_anew(
    reaction, rows, mtype, site, new_events, limit, still
):
    site.test(measured=[("failsafe_reaction", "6")])
    recheck("log")
    old = RulebookVersion.objects.get(status="active")
    new = second_version(rows, mtype, limit)
    start = len(new_events())

    result = services.activate_version(site.admin, new.pk, "The 2027 rulebook is out")

    old.refresh_from_db()
    new.refresh_from_db()
    assert (old.status, new.status, new.activated_by) == ("archived", "active", site.admin)
    closed = Alert.objects.get(check_row=reaction)
    assert closed.clear_reason == "version" and closed.cleared_value is None
    assert len(result.raised) == open_alerts() == int(still)
    events = new_events()[start:]
    expected = ["rulebook.archive", "alert.clear", "rulebook.activate"]
    assert [e.action for e in events] == expected + ["alert.raise"] * still
    assert events[2].reason == "The 2027 rulebook is out"
    assert events[2].before == {"status": "draft"}

    # The wrong one was chosen: back to the first.
    services.activate_version(site.admin, old.pk, "Too early")
    assert services.active_version() == old and open_alerts() == 1


def test_filing_a_second_camera_elsewhere_does_not_close_the_alert(active_check, site):
    check = active_check("unit_count")
    site.on("camera")
    second = site.on("camera")
    assert open_alerts() == 1
    site.edit(second.part_type, category="sensor")
    assert (state(check).status, state(check).reason) == ("not_checked", "refiled")
    assert state(check).evidence == [["unit", second.pk]]
    # Nor does any later save.
    site.on("motor")
    recheck()
    assert open_alerts() == 1
    site.move(second, "ground")
    assert open_alerts() == 0 and state(check).status == "compliant"


def test_filed_elsewhere_while_still_over(active_check, site):
    active_check("unit_count")
    _, second, third = (site.on("camera") for _ in range(3))
    site.edit(second.part_type, category="sensor")
    site.move(third, "spare")
    assert open_alerts() == 1
    second.part_type.refresh_from_db()
    site.edit(second.part_type, category="camera")
    site.move(second, "spare")
    assert open_alerts() == 0


def test_filing_the_heavier_payload_elsewhere_does_not_close_the_alert(active_check, site):
    check = active_check("mass_max")
    site.on("battery", mass="3300")
    site.on("payload", mass="200")
    heavy = site.on("payload", mass="600")
    assert open_alerts() == 1
    site.on("payload", mass="200")
    site.move(heavy, "ground")
    site.test(measured=[("takeoff_mass", "3700")])
    assert state(check).reason == "heavier_payload"
    site.edit(heavy.part_type, category="other")
    assert state(check).reason == "refiled" and open_alerts() == 1
    site.move(heavy, "retired")
    assert open_alerts() == 0


def test_a_check_must_be_readable_to_activate(rows, site, mtype):
    draft = rows.version()
    kind = mtype("lap_time")
    check = rows.check(
        rows.rule(draft),
        type="measurement_max",
        limit=5,
        unit=kind.unit,
        measurement_type=kind,
    )
    log.retire_measurement_type(site.admin, kind.pk)
    with pytest.raises(ValidationError, match="which is retired"):
        services.activate_version(site.admin, draft.pk, "Now")
    log.restore_measurement_type(site.admin, kind.pk)
    log.edit_measurement_type(site.admin, kind.pk, kind.label, "h")
    with pytest.raises(ValidationError, match="is measured in h"):
        services.activate_version(site.admin, draft.pk, "Now")
    assert services.active_version() is None
    log.edit_measurement_type(site.admin, kind.pk, kind.label, check.unit)
    services.activate_version(site.admin, draft.pk, "Now")
    assert services.active_version() == draft


def test_who_and_what_can_be_activated(rows, site, make_user, new_events):
    empty = rows.version()
    draft = rows.version()
    rows.rule(draft)
    start = len(new_events())
    for user in (None, make_user(Role.VIEWER), make_user(Role.MEMBER)):
        with pytest.raises(PermissionDenied):
            services.activate_version(user, draft.pk, "Now")
    for pk, reason, message in (
        (draft.pk, " ", "Say why"),
        (draft.pk, "x" * 501, "500 characters"),
        (empty.pk, "Now", "has no rules"),
        (0, "Now", "no longer exists"),
    ):
        with pytest.raises(ValidationError, match=message):
            services.activate_version(site.admin, pk, reason)
    assert new_events()[start:] == [] and services.active_version() is None
    services.activate_version(site.admin, draft.pk, "Now")
    with pytest.raises(ValidationError, match="already the active"):
        services.activate_version(site.admin, draft.pk, "Again")


# --- the command, the Activity page and the cost ------------------


def run_command():
    out, err = StringIO(), StringIO()
    call_command("check_rules", stdout=out, stderr=err)
    return out.getvalue() + err.getvalue()


def test_check_rules_says_what_changed(rows, active_check, site, monkeypatch):
    assert "No rulebook version is active" in run_command()
    check = active_check("measurement_max")
    site.test(day=1, measured=[("failsafe_reaction", "9")])
    # As if the row had come back with a restored backup, without its check.
    CheckState.objects.all().delete()
    Alert.objects.all().delete()
    text = run_command()
    assert "2026 V7: 1 checks, 1 with a new result." in text
    assert f"Raised: {check.rule.code} (Failsafe reaction time)" in text
    assert "0 with a new result" in run_command()
    Measurement.objects.update(value=3)
    assert f"Cleared: {check.rule.code}" in run_command()
    monkeypatch.setitem(checks._TYPES, "measurement_max", lambda *args: 1 / 0)
    assert "Could not run" in run_command()


def test_the_activity_page_tells_it(client, reaction, site, monkeypatch):
    client.force_login(site.member)

    def sentence(action):
        event = AuditEvent.objects.filter(action=action).order_by("-pk").first()
        return client.get(reverse("activity-event", args=[event.pk])).content.decode()

    site.test(day=1, measured=[("failsafe_reaction", "6.2")])
    html = sentence("alert.raise")
    name = site.member.full_name
    code = reaction.rule.code
    assert f"raised an alert for <b>{code}</b> after a change by {name}: " in html
    assert "Failsafe reaction time 6.2 s, limit 5 s" in html
    Measurement.objects.update(value=4)
    recheck("log")
    html = sentence("alert.clear")
    assert f"cleared the alert for <b>{code}</b> in a routine check: " in html
    assert "The rule is met" in html
    monkeypatch.setitem(checks._TYPES, "measurement_max", lambda *args: 1 / 0)
    recheck("log")
    assert f"could not check <b>{code}</b>" in sentence("check.error")


def test_a_recheck_costs_a_few_queries(active_check, site):
    for kind in ("mass_max", "measurement_max", "capability"):
        active_check(kind)
    site.test(measured=[("failsafe_reaction", "3"), ("takeoff_mass", "3900")])
    recheck("log")
    with transaction.atomic(), CaptureQueriesContext(connection) as captured:
        services.recheck("log")
    queries = [q for q in captured if "SAVEPOINT" not in q["sql"]]
    assert len(queries) <= 10
