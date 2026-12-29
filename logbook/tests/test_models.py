"""The log's tables hold their own rules: a wrong row is refused by the database."""

from datetime import date

import pytest
from django.db import IntegrityError, transaction
from django.utils import timezone

from logbook.models import (
    CapabilityResult,
    InfoRow,
    LogEntry,
    Measurement,
    MeasurementType,
    TestRules,
)


def entry(author=None, **fields):
    base = {"date": date(2026, 12, 5), "type": "decision", "title": "A title"}
    if author is None and "author_label" not in fields:
        fields["author_label"] = "Claude (from chat)"
    base.update(fields)
    return LogEntry.objects.create(author=author, **base)


def refused(**fields):
    with pytest.raises(IntegrityError), transaction.atomic():
        entry(**fields)


def test_the_types_and_the_rule_exist_after_migrating(db):
    codes = set(MeasurementType.objects.values_list("code", flat=True))

    assert codes == {
        "setup_time",
        "failsafe_reaction",
        "lap_time",
        "drop_error_2x2",
        "drop_error_4x4",
        "takeoff_mass",
        # added by the rules app, for its checks
        "takeoff_mass_unloaded",
        "prep_time",
        "task1_time",
        "task2_time",
        "power_cut_time",
        "max_altitude",
        # added by the score app, for the box volume
        "box_diameter",
        "box_length",
    }
    assert TestRules.objects.get(pk=1).verified_streak == 3


def test_the_first_types_were_recorded_as_made_by_the_system(db):
    from audit.models import AuditEvent

    events = AuditEvent.objects.filter(action="measurement_type.create")

    assert events.count() == 14
    assert all(e.actor_id is None for e in events)


def test_a_blank_title_is_refused(db):
    refused(title="   ")


def test_a_type_outside_the_list_is_refused(db):
    refused(type="chat")


def test_a_flight_must_be_a_test(db):
    refused(is_flight=True, type="decision")


def test_an_entry_needs_exactly_one_source_of_author(db, member):
    refused(author_label="")  # no author and no label
    with pytest.raises(IntegrityError), transaction.atomic():
        entry(member, author_label="also a label")  # two sources


def test_a_seed_key_is_only_for_an_entry_without_an_author(db, member):
    with pytest.raises(IntegrityError), transaction.atomic():
        entry(member, seed_key="l1")


def test_a_deleted_entry_needs_who_and_why(db, member):
    with pytest.raises(IntegrityError), transaction.atomic():
        entry(deleted_at=timezone.now(), deleted_by=member, delete_reason="  ")
    with pytest.raises(IntegrityError), transaction.atomic():
        entry(deleted_at=timezone.now(), delete_reason="Duplicate")


def test_one_result_per_capability_on_an_entry(imported, cap, member):
    e = entry(member, type="test")
    CapabilityResult.objects.create(entry=e, capability=cap("fs"), result="success")

    with pytest.raises(IntegrityError), transaction.atomic():
        CapabilityResult.objects.create(entry=e, capability=cap("fs"), result="failed")


def test_a_result_outside_the_three_is_refused(imported, cap, member):
    e = entry(member, type="test")

    with pytest.raises(IntegrityError), transaction.atomic():
        CapabilityResult.objects.create(entry=e, capability=cap("fs"), result="great")


def test_a_measurement_cannot_be_negative_and_positions_are_unique(member, mtype):
    e = entry(member, type="test")
    Measurement.objects.create(entry=e, type=mtype("lap_time"), value=41.5, order=0)

    with pytest.raises(IntegrityError), transaction.atomic():
        Measurement.objects.create(entry=e, type=mtype("lap_time"), value=-1, order=1)
    with pytest.raises(IntegrityError), transaction.atomic():
        Measurement.objects.create(entry=e, type=mtype("lap_time"), value=40, order=0)


def test_a_flight_may_log_several_laps(member, mtype):
    e = entry(member, type="test")
    for n in range(3):
        Measurement.objects.create(entry=e, type=mtype("lap_time"), value=40 + n, order=n)

    assert e.measurements.count() == 3


def test_an_other_value_needs_a_name(member):
    e = entry(member)

    with pytest.raises(IntegrityError), transaction.atomic():
        InfoRow.objects.create(entry=e, key=" ", value="x", order=0)


def test_the_rule_is_one_row_between_one_and_twenty(db):
    with pytest.raises(IntegrityError), transaction.atomic():
        TestRules.objects.create(pk=2, verified_streak=3)
    for bad in (0, 21):
        with pytest.raises(IntegrityError), transaction.atomic():
            TestRules.objects.filter(pk=1).update(verified_streak=bad)


def test_a_measurement_code_never_changes(mtype):
    kind = mtype("lap_time")
    kind.code = "lap"

    with pytest.raises(ValueError):
        kind.save()


def test_two_types_cannot_share_a_name_in_any_case(db):
    with pytest.raises(IntegrityError), transaction.atomic():
        MeasurementType.objects.create(code="other", label="LAP TIME", unit="s")
