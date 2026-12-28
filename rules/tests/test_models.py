"""Every constraint of the rules tables is broken here once, straight through the ORM, so
the same file proves them on SQLite and on PostgreSQL (DATABASE_URL)."""

import importlib
from datetime import timedelta

import pytest
from django.apps import apps
from django.db import IntegrityError, connection, transaction
from django.utils import timezone

from arch.models import Capability
from audit.models import AuditEvent
from logbook.models import MeasurementType
from rules.models import RuleGuard

pytestmark = pytest.mark.django_db
seed = importlib.import_module("rules.migrations.0002_measurement_types")


def broken(name, make):
    with pytest.raises(IntegrityError) as error, transaction.atomic():
        make()
    message = str(error.value)
    # SQLite names the columns, not the constraint, for a unique constraint on plain columns.
    plain_unique = connection.vendor == "sqlite" and "UNIQUE constraint failed" in message
    assert name in message or plain_unique, message


@pytest.mark.parametrize(
    ("name", "fields"),
    [
        ("rules_version_revision_not_blank", {"revision": " "}),
        ("rules_version_source_not_blank", {"source_name": ""}),
        ("rules_version_year_range", {"year": 26}),
        ("rules_version_status_valid", {"status": "old", "activated_at": timezone.now()}),
        ("rules_version_sha256", {"source_sha256": "AB" * 32}),
        ("rules_version_activation_complete", {"activated_at": timezone.now()}),
        ("rules_version_activation_complete", {"status": "active"}),
    ],
)
def test_version_constraints(rows, name, fields):
    if name == "rules_version_status_valid":
        fields = {**fields, "activated_by": rows.user}
    broken(name, lambda: rows.version(**fields))


def test_only_a_draft_can_be_deleted(rows):
    rows.version(**rows.deleted())
    broken("rules_version_only_drafts_deleted", lambda: rows.active(**rows.deleted()))
    broken(
        "rules_rulebookversion_delete_is_complete",
        lambda: rows.version(**rows.deleted(delete_reason=" ")),
    )


def test_a_version_is_unique_by_year_and_revision_and_one_is_active(rows):
    rows.active(revision="V7")
    broken("rules_version_year_revision", lambda: rows.version(revision="v7"))
    rows.version(year=2027, revision="V7")
    broken("rules_version_one_active", rows.active)


def test_a_discarded_draft_frees_its_name(rows):
    rows.version(revision="V8", **rows.deleted())
    rows.version(revision="V8")


@pytest.mark.parametrize(
    ("name", "fields"),
    [
        ("rules_rule_quote_not_blank", {"quote_tr": " "}),
        ("rules_rule_summary_not_blank", {"summary_en": ""}),
        ("rules_rule_code_format", {"code": "Mass Limit"}),
        ("rules_rule_code_format", {"code": "mass\n"}),
        ("rules_rule_other_pages_format", {"other_pages": "26,61"}),
        ("rules_rule_section_valid", {"section": "x"}),
        ("rules_rule_outcome_valid", {"outcome": "x"}),
        (
            "rules_rule_discretionary_elimination",
            {"discretionary": True, "outcome": "penalty"},
        ),
    ],
)
def test_rule_constraints(rows, name, fields):
    broken(name, lambda: rows.rule(**fields))


def test_a_rule_code_is_unique_in_its_version_even_when_deleted(rows):
    version = rows.version()
    rows.rule(version, code="mass-limit", other_pages="26, 61", **rows.deleted())
    broken("rules_rule_code_unique", lambda: rows.rule(version, code="mass-limit"))
    rows.rule(code="mass-limit")
    broken("rules_rule_delete_is_complete", lambda: rows.rule(deleted_at=timezone.now()))


def test_a_rule_code_never_changes(rows):
    rule = rows.rule()
    rule.code = "other"
    with pytest.raises(ValueError, match="never changes"):
        rule.save()


@pytest.fixture
def parameters(mtype):
    """Every parameter, and which of them each check type takes."""
    capability = Capability.objects.create(key="fs", label="Failsafe")
    values = {
        "limit": 4000,
        "unit": "g",
        "category": "payload",
        "units": 2,
        "measurement_type": mtype("takeoff_mass"),
        "capability": capability,
    }
    from rules.models import CHECK_FIELDS

    return values, CHECK_FIELDS


KINDS = ["mass_max", "unit_count", "measurement_max", "capability", "unchanged_since_inspection"]


@pytest.mark.parametrize("kind", KINDS)
def test_a_check_has_exactly_its_own_parameters(rows, parameters, kind):
    values, needed = parameters
    good = {field: values[field] for field in needed[kind]}
    empty = {"unit": "", "category": ""}
    rows.check(type=kind, **{"category": "", "units": None, **good})
    for field in values:
        if field in good:
            wrong = {**good, field: empty.get(field)}
        else:
            wrong = {**good, field: values[field]}
        broken(f"rules_check_{kind}_fields", lambda wrong=wrong: rows.check(type=kind, **wrong))
    if "limit" in good:
        broken(f"rules_check_{kind}_fields", lambda: rows.check(type=kind, **{**good, "limit": 0}))
    if "units" in good:
        broken(f"rules_check_{kind}_fields", lambda: rows.check(type=kind, **{**good, "units": 0}))


@pytest.mark.parametrize("kind", KINDS)
def test_a_rule_has_the_same_check_once(rows, parameters, kind):
    values, needed = parameters
    good = {field: values[field] for field in needed[kind]}
    rule = rows.rule()
    rows.check(rule, type=kind, **good, **rows.deleted())
    rows.check(rule, type=kind, **good)
    broken(f"rules_check_{kind}_once", lambda: rows.check(rule, type=kind, **good))


def test_check_choices(rows):
    broken("rules_check_type_valid", lambda: rows.check(type="x"))
    broken("rules_check_category_valid", lambda: rows.check(category="x"))
    broken("rules_rulecheck_delete_is_complete", lambda: rows.check(deleted_at=timezone.now()))


def test_confirmation_constraints(rows):
    rule = rows.rule()
    now = timezone.now()
    broken("rules_confirmation_note_not_blank", lambda: rows.confirmation(note=" "))
    withdrawn = {"withdrawn_at": now, "withdrawn_by": rows.user, "withdraw_reason": "Changed"}
    for wrong in (
        {**withdrawn, "withdrawn_at": None},
        {**withdrawn, "withdrawn_by": None},
        {**withdrawn, "withdraw_reason": " "},
        {**withdrawn, "withdrawn_at": now - timedelta(days=1)},
    ):
        broken(
            "rules_confirmation_withdrawal_complete",
            lambda wrong=wrong: rows.confirmation(rule, confirmed_at=now, **wrong),
        )
    rows.confirmation(rule, confirmed_at=now, **withdrawn)
    rows.confirmation(rule)
    broken("rules_confirmation_one_open", lambda: rows.confirmation(rule))


def test_alert_constraints(rows):
    check = rows.check()
    now = timezone.now()
    for wrong in (
        {"cleared_at": now},
        {"clear_reason": "compliant"},
        {"cleared_value": 1},
        {"cleared_at": now, "clear_reason": "x"},
        {"cleared_at": now - timedelta(days=1), "clear_reason": "compliant"},
    ):
        broken(
            "rules_alert_clearing_complete",
            lambda wrong=wrong: rows.alert(check, raised_at=now, **wrong),
        )
    rows.alert(check, raised_at=now, cleared_at=now, clear_reason="compliant")
    rows.alert(check)
    broken("rules_alert_one_open", lambda: rows.alert(check))


def test_state_and_guard(rows):
    broken("rules_state_status_valid", lambda: rows.state(status="fine"))
    state = rows.state()
    broken("check_id", lambda: rows.state(state.check_row))
    assert RuleGuard.objects.get().pk == 1
    broken("rules_guard_single_row", lambda: RuleGuard.objects.create(pk=2))


# --- the measurement types ----------------------------------------------------------


def test_loaded_and_unloaded_mass_are_two_types(mtype):
    assert mtype("takeoff_mass").label == "Take-off mass, loaded (heaviest payload set)"
    assert mtype("takeoff_mass_unloaded").label == "Take-off mass, unloaded (Task 1)"
    for code, _, unit in seed.TYPES:
        assert mtype(code).unit == unit


def test_the_types_can_be_added_twice_and_taken_back(new_events):
    seed.create(apps, None)
    assert new_events() == []
    seed.remove(apps, None)
    assert not MeasurementType.objects.filter(code="prep_time").exists()
    assert MeasurementType.objects.get(code="takeoff_mass").label == "Take-off mass"
    seed.create(apps, None)
    assert MeasurementType.objects.filter(code="prep_time").exists()
    assert AuditEvent.objects.filter(action="measurement_type.create").exists()


def test_a_weighing_that_exists_is_never_renamed(member, mtype, capsys, new_events):
    from logbook.models import LogEntry, Measurement

    kind = mtype("takeoff_mass")
    MeasurementType.objects.filter(pk=kind.pk).update(label="Take-off mass")
    entry = LogEntry.objects.create(date="2026-12-01", type="test", title="Weighing", author=member)
    Measurement.objects.create(entry=entry, type=kind, value=3000)
    seed.create(apps, None)
    assert mtype("takeoff_mass").label == "Take-off mass"
    assert f"[{entry.pk}]" in capsys.readouterr().out
    assert new_events() == []


def test_a_name_that_is_taken_is_reported(capsys):
    MeasurementType.objects.filter(code="prep_time").update(code="our_prep")
    seed.create(apps, None)
    assert not MeasurementType.objects.filter(code="prep_time").exists()
    assert "prep_time was not added" in capsys.readouterr().out


def test_going_back_keeps_a_type_that_a_check_uses(rows, mtype):
    rows.check(type="measurement_max", limit=480, unit="s", measurement_type=mtype("prep_time"))
    seed.remove(apps, None)
    assert MeasurementType.objects.filter(code="prep_time").exists()
