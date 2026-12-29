"""Every constraint of the score tables is broken here once, straight through the ORM, so the
same file proves them on SQLite and on PostgreSQL. And what the migrations put in."""

import importlib
from decimal import Decimal

import pytest
from django.apps import apps
from django.db import IntegrityError, connection, transaction

from audit.models import AuditEvent
from logbook.models import MeasurementType
from score.models import (
    FIELD_QUANTITIES,
    OWN_QUANTITIES,
    UNITS,
    BaseValue,
    Estimate,
    Quantity,
    slots_of,
)
from score.services import order_problem

pytestmark = pytest.mark.django_db
values = importlib.import_module("score.migrations.0002_starting_base_values")
types = importlib.import_module("score.migrations.0003_box_measurement_types")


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
        ("score_base_quantity_valid", {"quantity": "setup1"}),
        ("score_base_slot_valid", {"slot": "high"}),
        ("score_base_slot_of_quantity", {"quantity": "video", "slot": "weak"}),
        ("score_base_slot_of_quantity", {"quantity": "payload", "slot": "low"}),
        ("score_base_value_positive", {"value": 0}),
        ("score_base_video_step", {"quantity": "video", "slot": "step", "value": 11}),
        ("score_base_status_valid", {"status": "fact"}),
        ("score_base_source_not_blank", {"source": " "}),
    ],
)
def test_base_value_constraints(name, fields):
    BaseValue.objects.all().delete()
    row = {"quantity": "box", "slot": "weak", "value": 60, "source": "Judgement", **fields}
    broken(name, lambda: BaseValue.objects.create(**row))


def test_a_base_value_is_there_once():
    row = {"quantity": "box", "slot": "weak", "value": 60, "source": "Judgement"}
    broken("score_base_one_per_slot", lambda: BaseValue.objects.create(**row))


@pytest.mark.parametrize(
    ("name", "quantity", "value"),
    [
        ("score_estimate_quantity_valid", "setup", 100),
        ("score_estimate_not_negative", "payload", -1),
        ("score_estimate_divisor_positive", "box", 0),
        ("score_estimate_divisor_positive", "setup1", 0),
        ("score_estimate_divisor_positive", "setup2", 0),
        ("score_estimate_divisor_positive", "mass", 0),
        ("score_estimate_divisor_positive", "time1", 0),
        ("score_estimate_divisor_positive", "time2", 0),
        ("score_estimate_video_range", "video", 11),
        ("score_estimate_autonomous_yes_no", "autonomous", "0.7"),
    ],
)
def test_estimate_constraints(member, name, quantity, value):
    broken(name, lambda: Estimate.objects.create(quantity=quantity, value=value, updated_by=member))


def test_an_estimate_can_be_empty_or_zero_where_that_means_something(member):
    for quantity in OWN_QUANTITIES:
        Estimate.objects.create(quantity=quantity, value=None, updated_by=member)
    zero = ("payload", "drop_4x4", "drop_2x2", "video", "autonomous")
    assert Estimate.objects.filter(quantity__in=zero).update(value=0) == 5
    broken("quantity", lambda: Estimate.objects.create(quantity="box", value=1, updated_by=member))


def test_every_quantity_has_a_unit_and_a_use():
    assert set(UNITS) == set(Quantity.values) == set(FIELD_QUANTITIES) | set(OWN_QUANTITIES)


# --- the starting numbers ------------------------------------------------------------------------


def test_the_starting_numbers_are_complete_in_order_and_assumptions():
    rows = BaseValue.objects.all()
    assert len(rows) == 40
    assert {row.status for row in rows} == {"assumption"}
    assert {row.updated_by for row in rows} == {None}
    for quantity in FIELD_QUANTITIES:
        numbers = {row.slot: row.value for row in rows if row.quantity == quantity}
        assert tuple(numbers) == slots_of(quantity)
        assert order_problem(quantity, numbers) == ""


def test_the_seeds_wrote_one_event_per_quantity_and_type():
    events = AuditEvent.objects.filter(target_type="score.basevalue")
    assert {(e.target_id, e.action, e.actor) for e in events} == {
        (quantity, "score.base_value", None) for quantity in FIELD_QUANTITIES
    }
    for code in ("box_diameter", "box_length"):
        kind = MeasurementType.objects.get(code=code)
        assert kind.unit == "mm"
        assert AuditEvent.objects.filter(
            target_type="logbook.measurementtype", target_id=str(kind.pk)
        ).exists()


def test_running_the_seed_again_keeps_what_an_admin_changed(new_events):
    BaseValue.objects.filter(quantity="box", slot="weak").update(value=70)
    values.add(apps, None)
    assert new_events() == []
    BaseValue.objects.filter(quantity="box", slot="step").delete()
    values.add(apps, None)
    [event] = new_events()
    assert (event.target_id, list(event.after)) == ("box", ["step"])
    assert BaseValue.objects.get(quantity="box", slot="weak").value == Decimal(70)


def test_the_types_skip_what_exists_and_go_back_only_unused(new_events, capsys):
    types.create(apps, None)
    assert new_events() == []
    types.remove(apps, None)
    assert not MeasurementType.objects.filter(code__startswith="box_").exists()
    MeasurementType.objects.create(
        code="box", label="storage box DIAMETER, outermost", unit="cm", order=50
    )
    types.create(apps, None)
    assert "box_diameter was not added" in capsys.readouterr().out
    assert MeasurementType.objects.get(code="box_length").order == 52  # its place
    [event] = new_events()
    assert event.after["code"] == "box_length"
