"""Every change of data that a rule reads runs the checks, in the same transaction."""

import ast
import json
from datetime import date

import pytest
from django.conf import settings
from django.core.exceptions import ValidationError
from django.urls import reverse
from django.utils import timezone

from arch import importer as model
from audit.models import AuditEvent
from deadlines import services as calendar
from inventory import seed as inventory_seed
from inventory import services as inventory
from logbook import seed as log_seed
from logbook import services as log
from progress import seed
from rules import services
from rules.models import Alert, CheckState, RulebookVersion

MODEL = settings.BASE_DIR / "data/model.json"
SEED = settings.BASE_DIR / "data/seed_state.json"


# --- which services call it --------------------------------------------------------------


@pytest.fixture
def calls(site, monkeypatch):
    """[(source, action of the causing event)] of every recheck, one list per use."""
    seen = []
    monkeypatch.setattr(
        services, "recheck", lambda source, cause=None: seen.append((source, cause.action))
    )

    def during(work):
        seen.clear()
        result = work()
        return result, list(seen)

    return during


def test_the_inventory(site, calls):
    who = site.member
    data = {"category": "motor", "name": "Motor", "make": "cots", "mass_g": "90"}
    part, seen = calls(lambda: inventory.create_part_type(who, data))
    assert seen == [("inventory", "part_type.create")]
    change = {**data, "mass_g": "91"}
    _, seen = calls(lambda: inventory.update_part_type(who, part.pk, change))
    assert seen == [("inventory", "part_type.edit")]
    _, seen = calls(lambda: inventory.update_part_type(who, part.pk, change))
    assert seen == []  # nothing changed
    unit, seen = calls(lambda: inventory.add_unit(who, part.pk))
    assert seen == [("inventory", "unit.create")]
    _, seen = calls(lambda: inventory.update_unit(who, part.pk, unit.pk, "#1", "SN 1"))
    assert seen == [("inventory", "unit.edit")]
    _, seen = calls(lambda: inventory.move_unit(who, part.pk, unit.pk, "on_aircraft"))
    assert seen == [("inventory", "unit.move")]
    _, seen = calls(lambda: inventory.delete_unit(who, part.pk, unit.pk, "Lost"))
    assert seen == [("inventory", "unit.delete")]
    _, seen = calls(lambda: inventory.delete_part_type(who, part.pk, "Lost"))
    assert seen == [("inventory", "part_type.delete")]


def test_the_log(site, calls):
    who = site.member
    data = {"date": timezone.localdate(), "type": "issue", "title": "Servo"}
    entry, seen = calls(lambda: log.create_entry(who, data))
    assert seen == [("log", "log.create")]
    _, seen = calls(lambda: log.update_entry(who, entry.pk, {**data, "title": "Servo 2"}))
    assert seen == [("log", "log.edit")]
    _, seen = calls(lambda: log.delete_entry(who, entry.pk, "Twice"))
    assert seen == [("log", "log.delete")]


def test_the_calendar_only_for_the_inspection(site, calls):
    who, day = site.admin, date(2027, 9, 7)
    data = {"name": "Review", "kind": "team", "start_date": day}
    plain, seen = calls(lambda: calendar.create_deadline(who, data))
    assert seen == []
    _, seen = calls(lambda: calendar.update_deadline(who, plain.pk, {"is_inspection": True}))
    assert seen == [("calendar", "deadline.update")]
    _, seen = calls(lambda: calendar.update_deadline(who, plain.pk, {"is_inspection": False}))
    assert seen == [("calendar", "deadline.update")]
    _, seen = calls(lambda: calendar.delete_deadline(who, plain.pk, "Off"))
    assert seen == []
    mark, seen = calls(lambda: site.inspection(day))
    assert seen == [("calendar", "deadline.create")]
    _, seen = calls(lambda: calendar.delete_deadline(who, mark.pk, "Off"))
    assert seen == [("calendar", "deadline.delete")]


def test_the_imports(site, calls):
    data, sha = model.load(MODEL)
    _, seen = calls(lambda: model.apply(data, file_sha256=sha))
    assert seen == []  # nothing changed
    data["caps"] = [cap for cap in data["caps"] if cap[0] != "fs"]
    _, seen = calls(lambda: model.apply(data))
    assert seen == [("model", "model.import")]
    state = seed.load(SEED)
    _, seen = calls(lambda: inventory_seed.apply(state["inv"]))
    assert set(seen) == {("inventory", "part_type.create"), ("inventory", "unit.create")} or (
        set(seen) == {("inventory", "unit.create")}
    )


# The audit actions that change what a check reads.
READ = {
    "inventory/services.py": {
        "PART_TYPE_CREATE",
        "PART_TYPE_EDIT",
        "PART_TYPE_DELETE",
        "UNIT_CREATE",
        "UNIT_EDIT",
        "UNIT_MOVE",
        "UNIT_DELETE",
    },
    "logbook/services.py": {"LOG_CREATE", "LOG_EDIT", "LOG_DELETE"},
    "logbook/seed.py": {"LOG_CREATE"},
    "deadlines/services.py": {"DEADLINE_CREATE", "DEADLINE_UPDATE", "DEADLINE_DELETE"},
    "arch/importer.py": {"MODEL_IMPORT"},
}


def test_no_function_that_records_such_a_change_forgets_the_checks():
    """Read from the code, so that a function added later cannot forget it either."""
    found = {}
    for path in settings.BASE_DIR.glob("*/*.py"):
        name = path.relative_to(settings.BASE_DIR).as_posix()
        if name.startswith((".", "visual/", "rules/", "audit/")):
            continue
        for function in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if not isinstance(function, ast.FunctionDef):
                continue
            calls = [node for node in ast.walk(function) if isinstance(node, ast.Call)]
            recorded = {
                keyword.value.attr
                for call in calls
                if getattr(call.func, "id", "") == "record"
                for keyword in call.keywords
                if keyword.arg == "action" and isinstance(keyword.value, ast.Attribute)
            }
            recorded &= set().union(*READ.values())
            if recorded:
                found.setdefault(name, set()).update(recorded)
                rechecks = [c for c in calls if getattr(c.func, "attr", "") == "recheck"]
                assert rechecks, f"{name}: {function.name} records {recorded}, checks nothing"
    assert found == READ


# --- end to end ----------------------------------------------------------------------------


def test_a_save_on_the_page_raises_and_clears_the_alert(client, site, active_check):
    active_check("unit_count")
    client.force_login(site.member)
    part = site.on("camera").part_type
    assert CheckState.objects.get().status == "compliant"
    client.post(reverse("inventory-unit-add", args=[part.pk]), {"status": "on_aircraft"})
    alert = Alert.objects.get()
    assert alert.cleared_at is None and alert.raised_value == 2
    raised = AuditEvent.objects.get(action="alert.raise")
    assert raised.actor is None and raised.after["cause_actor"] == site.member.pk
    cause = AuditEvent.objects.get(pk=raised.after["cause"])
    assert cause.action == "unit.create" and cause.actor == site.member

    site.move(part.units.last(), "spare")
    alert.refresh_from_db()
    assert alert.clear_reason == "compliant"


def test_a_model_import_that_drops_a_capability(site, active_check):
    active_check("capability")
    site.test(results=[("fs", "success")])
    assert CheckState.objects.get().status == "compliant"
    data, _ = model.load(MODEL)
    data["caps"] = [cap for cap in data["caps"] if cap[0] != "fs"]
    model.apply(data)
    assert CheckState.objects.get().reason == "not_in_model"


def test_the_seed_is_checked_once_at_its_end(site, active_check, monkeypatch):
    active_check("mass_max")
    runs, run = [], services._run
    monkeypatch.setattr(services, "_run", lambda *args: runs.append(args) or run(*args))
    state = json.loads(SEED.read_text(encoding="utf-8"))
    seed.apply({"log": state["log"], "inv": state["inv"]})
    assert len(runs) == 1
    assert CheckState.objects.count() == 1
    log_seed.apply(state["log"])  # nothing new: nothing to check
    assert len(runs) == 1


# --- a measurement type that a rule reads ------------------------------------------------------


def test_a_type_that_a_rule_reads_stays(client, site, active_check):
    kind = active_check("measurement_max").measurement_type
    site.test(measured=[("failsafe_reaction", "9")])
    with pytest.raises(ValidationError, match="A rule of 2026 V7 reads this type"):
        log.retire_measurement_type(site.admin, kind.pk)
    with pytest.raises(ValidationError, match="keep the unit"):
        log.edit_measurement_type(site.admin, kind.pk, kind.label, "ms")
    log.edit_measurement_type(site.admin, kind.pk, "Failsafe reaction", "s", 3)
    kind.refresh_from_db()
    assert (kind.label, kind.unit, kind.retired_at) == ("Failsafe reaction", "s", None)
    assert Alert.objects.get().cleared_at is None

    client.force_login(site.admin)
    client.post(reverse("analysis-type-retire", args=[kind.pk]))
    assert (
        "reads this type, so it cannot be retired"
        in client.get(reverse("analysis")).content.decode()
    )


def test_other_types_and_other_versions_are_free(site, active_check, mtype):
    kind = active_check("measurement_max").measurement_type
    other = mtype("lap_time")
    log.retire_measurement_type(site.admin, other.pk)
    RulebookVersion.objects.update(status="archived")
    log.retire_measurement_type(site.admin, kind.pk)
    kind.refresh_from_db()
    assert kind.retired_at
