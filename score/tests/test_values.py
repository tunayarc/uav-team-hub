from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from arch.models import Capability
from inventory import services as inventory
from logbook import services as log
from logbook.models import MeasurementType
from score import services
from score.values import as_own, own_values

pytestmark = pytest.mark.django_db


def today():
    return timezone.localdate()


@pytest.fixture
def capabilities(model):
    return {key: Capability.objects.get(key=key) for key in ("to", "land")}


@pytest.fixture
def entry(admin, model):
    def make(*, days=0, results=(), deleted=False, **measured):
        data = {"date": today() - timedelta(days=days), "type": "test", "title": "Run"}
        # A test entry needs a result: one that says nothing about the score.
        results = list(results) or [(Capability.objects.get(key="fs"), "success")]
        rows = []
        for code, values in measured.items():
            kind = MeasurementType.objects.get(code=code)
            rows += [(kind, value) for value in str(values).split("/")]
        made = log.create_entry(admin, data, results, rows)
        if deleted:
            log.delete_entry(admin, made.pk, "Wrong")
        return made

    return make


def part(admin, category, name, mass, units=1):
    data = {"category": category, "name": name, "make": "cots", "mass_g": mass}
    made = inventory.create_part_type(admin, data)
    for _ in range(units):
        inventory.add_unit(admin, made.pk, "", "on_aircraft")


def test_nothing_logged_and_nothing_entered_is_all_missing():
    values = own_values(today())

    assert all(one.value is None and not one.origin for one in values.values())
    own = as_own(values)
    assert own.mass is None and own.autonomous1 is None


def test_the_latest_live_entry_counts_and_its_worst_value(entry):
    entry(days=5, task1_time="70")
    latest = entry(days=1, task1_time="80/85")
    entry(task1_time="60", deleted=True)

    time1 = own_values(today())["time1"]

    assert (time1.value, time1.origin) == (Decimal("85"), "data")
    assert time1.sources[0].entry_id == latest.pk


def test_data_wins_and_the_estimate_is_kept_beside_it(entry, admin):
    services.set_estimate(admin, "time1", "50")
    assert own_values(today())["time1"].origin == "estimate"

    entry(task1_time="80")
    time1 = own_values(today())["time1"]

    assert (time1.value, time1.origin) == (Decimal("80"), "data")
    assert time1.estimate.value == Decimal("50")


def test_task_2_setup_comes_from_a_task_2_entry_else_from_task_1(entry):
    entry(days=2, setup_time="200", task2_time="300")
    entry(days=1, setup_time="150", task1_time="80")

    values = own_values(today())
    assert (values["setup1"].value, values["setup2"].value) == (150, 200)


def test_task_2_setup_falls_back_with_a_note(entry):
    entry(setup_time="150")

    setup2 = own_values(today())["setup2"]

    assert setup2.value == 150 and "Task 1" in setup2.note


def test_a_logged_time_of_0_is_not_a_value(entry):
    entry(task1_time="0")

    assert own_values(today())["time1"].value is None


def test_box_volume_needs_both_measures(entry):
    entry(box_diameter="220")
    assert own_values(today())["box"].value is None

    entry(box_length="950")

    assert own_values(today())["box"].value == Decimal("36.113")


def test_a_type_whose_unit_was_changed_is_not_read(entry):
    entry(task1_time="80")
    MeasurementType.objects.filter(code="task1_time").update(unit="min")

    assert own_values(today())["time1"].value is None


def test_empty_mass_is_the_heavier_of_weighing_and_parts_without_payloads(entry, admin):
    part(admin, "airframe", "Wing", "900")
    part(admin, "payload", "Ball", "800", units=2)
    values = own_values(today())
    assert (values["mass"].value, values["payload"].value) == (900, 1600)

    entry(takeoff_mass_unloaded="1700")

    assert own_values(today())["mass"].value == 1700


def test_an_unweighed_part_gives_no_mass_from_the_parts(admin):
    part(admin, "airframe", "Wing", "900")
    part(admin, "motor", "Motor", "")

    mass = own_values(today())["mass"]

    assert mass.value is None and "not weighed" in mass.note


def test_an_unweighed_payload_gives_no_payload_but_still_an_empty_mass(admin):
    part(admin, "airframe", "Wing", "900")
    part(admin, "payload", "Ball", "")

    values = own_values(today())

    assert (values["mass"].value, values["payload"].value) == (900, None)


@pytest.mark.parametrize(
    ("results", "expected"),
    [
        ({"to": "success", "land": "success"}, 1),
        ({"to": "success", "land": "failed"}, 0),
        ({"to": "partial"}, 0),
        ({"to": "success"}, None),  # nothing logged for the landing: not a manual flight
    ],
)
def test_autonomy_from_the_latest_results(entry, capabilities, results, expected):
    entry(results=[(capabilities[key], value) for key, value in results.items()])

    assert own_values(today())["autonomous"].value == expected


def test_the_number_of_queries_does_not_grow(entry, admin, django_assert_num_queries):
    with django_assert_num_queries(5):
        own_values(today())
    for days in range(5):
        entry(days=days, task1_time="80", setup_time="100")
    part(admin, "airframe", "Wing", "900", units=3)

    with django_assert_num_queries(5):
        own_values(today())
