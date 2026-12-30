from datetime import timedelta
from decimal import Decimal

import pytest
from django.utils import timezone

from arch.models import Capability
from inventory import services as inventory
from logbook import services as log
from logbook.models import MeasurementType
from rules.models import ScoreFormula
from score import page, services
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


def test_a_logged_weighing_is_the_empty_mass(entry, admin):
    part(admin, "airframe", "Wing", "900")
    services.set_estimate(admin, "mass", "1500")
    entry(takeoff_mass_unloaded="1700")

    mass = own_values(today())["mass"]

    assert (mass.value, mass.origin) == (1700, "data")
    assert mass.estimate.value == 1500


def test_parts_alone_are_no_empty_mass_only_a_note(admin):
    part(admin, "airframe", "Wing", "1850")

    mass = own_values(today())["mass"]

    assert (mass.value, mass.origin) == (None, "")
    assert mass.note == "Parts weighed so far: 1850 g"


def test_without_a_weighing_the_estimate_counts(admin):
    part(admin, "airframe", "Wing", "900")
    services.set_estimate(admin, "mass", "1500")

    mass = own_values(today())["mass"]

    assert (mass.value, mass.origin, mass.note) == (1500, "estimate", "")


def test_parts_heavier_than_the_estimate_replace_it(admin):
    services.set_estimate(admin, "mass", "1500")
    part(admin, "airframe", "Wing", "1850")

    mass = own_values(today())["mass"]

    assert (mass.value, mass.origin) == (1850, "estimate")
    assert "heavier than the estimate" in mass.note
    assert mass.estimate.value == 1500


@pytest.mark.parametrize(("estimate", "expected"), [(None, 1850), ("1500", 1850), ("2000", 2000)])
def test_a_weighing_lighter_than_the_parts_is_not_believed(entry, admin, estimate, expected):
    services.set_estimate(admin, "mass", estimate)
    entry(takeoff_mass_unloaded="1700")
    part(admin, "airframe", "Wing", "1850")

    mass = own_values(today())["mass"]

    assert (mass.value, mass.origin) == (expected, "estimate")
    assert "weigh again" in mass.note


def test_an_unweighed_part_does_not_lower_the_floor(admin):
    services.set_estimate(admin, "mass", "800")
    part(admin, "airframe", "Wing", "900")
    part(admin, "motor", "Motor", "")

    assert own_values(today())["mass"].value == 900


def test_adding_weighed_parts_never_makes_the_score_better(admin, rulebook):
    for quantity, value in {"mass": "1500", "payload": "1000", "box": "40"}.items():
        services.set_estimate(admin, quantity, value)

    def scored():
        values = own_values(today())
        formula = ScoreFormula.objects.get(version=rulebook)
        return page.build(formula, rulebook, values, "typical").total.at_least

    scores = [scored()]
    for name, mass in (("Wing", "900"), ("Tail", "400"), ("Motor", ""), ("Gear", "700")):
        part(admin, "airframe", name, mass)
        scores.append(scored())

    assert scores == sorted(scores, reverse=True)
    assert scores[-1] < scores[0] and max(scores) == scores[0]


def test_two_equal_payloads_are_the_payload(admin):
    part(admin, "payload", "Ball", "800", units=2)

    payload = own_values(today())["payload"]

    assert (payload.value, payload.origin, payload.note) == (1600, "data", "")


@pytest.mark.parametrize("masses", [["800", "787.5"], ["787.5", "800"]])
def test_two_payloads_that_differ_are_data_with_the_difference_noted(admin, masses):
    for index, mass in enumerate(masses):
        part(admin, "payload", f"Ball {index}", mass)

    payload = own_values(today())["payload"]

    assert (payload.value, payload.origin) == (Decimal("1587.5"), "data")
    assert payload.note == "They differ by 12.5 g. V7 asks for equal payloads (p. 27)."


@pytest.mark.parametrize(
    ("masses", "note"),
    [
        ([], "No payload part"),
        (["800"], "Only one payload"),
        (["800", "800", "800"], "3 payloads"),
        ([""], "not weighed"),
        (["800", ""], "not weighed"),
    ],
)
def test_anything_but_two_weighed_payloads_is_missing_and_says_why(admin, masses, note):
    for index, mass in enumerate(masses):
        part(admin, "payload", f"Ball {index}", mass)

    payload = own_values(today())["payload"]

    assert (payload.value, payload.origin) == (None, "")
    assert note in payload.note


def test_an_estimate_stands_in_for_a_single_payload_and_keeps_the_note(admin):
    part(admin, "payload", "Ball", "800")
    services.set_estimate(admin, "payload", "1600")

    payload = own_values(today())["payload"]

    assert (payload.value, payload.origin) == (1600, "estimate")
    assert "Only one payload" in payload.note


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
