"""The plan's worked example and its table of gains. No database."""

from dataclasses import replace
from decimal import Decimal
from types import SimpleNamespace

import pytest

from score import formulas
from score.advice import AT_LOW, BEST, advise

D = Decimal
FORMULA = SimpleNamespace(
    structure="fixed_wing_2026",
    video_max=D(10),
    task1_box=D(6),
    task1_setup=D(6),
    task1_mass=D(6),
    task1_time=D(12),
    task2_box=D(4),
    task2_setup=D(4),
    task2_mass=D(4),
    task2_payload=D(20),
    task2_drop_4x4=D(10),
    task2_drop_2x2=D(20),
    task2_time=D(8),
    manual_factor=D("0.7"),
    pole_penalty=D(10),
    conduct_penalty_max=D(5),
)
FIELD = formulas.Field(
    box=D(40),
    setup=D(120),
    mass=D(1500),
    payload=D(2000),
    time1=D(60),
    time2=D(150),
    drop_4x4=D("0.5"),
    drop_2x2=D("0.5"),
)
OWN = formulas.Own(
    box=D(50),
    setup1=D(160),
    setup2=D(200),
    mass=D(2000),
    payload=D(1600),
    time1=D(80),
    time2=D(200),
    drop_4x4=D(1),
    drop_2x2=D(2),
    video=D(8),
)
LIMITS = formulas.Limits(
    mass_g=D(4000), setup_s=D(480), time1_s=D(300), time2_s=D(600), drop_m=D(20)
)
STEPS = {
    "box": D(5),
    "setup": D(30),
    "mass": D(100),
    "payload": D(100),
    "time1": D(5),
    "time2": D(10),
    "drop_4x4": D(1),
    "drop_2x2": D(1),
    "video": D(1),
}
LOWS = {
    "box": D(20),
    "setup": D(60),
    "mass": D(1200),
    "time1": D(50),
    "time2": D(90),
    "drop_4x4": D("0.3"),
    "drop_2x2": D("0.3"),
}


def advice(own=OWN, others=FIELD, limits=LIMITS):
    found = advise(FORMULA, own, others, limits, STEPS, LOWS)
    return {one.code: one for one in found}


@pytest.mark.parametrize(
    ("code", "gain"),
    [
        ("drop_2x2", "5.0"),
        ("drop_4x4", "5.0"),
        ("setup", "1.5"),
        ("exchange", "1.4"),
        ("payload", "1.0"),
        ("mass", "0.4"),
        ("video", "1.0"),
    ],
)
def test_the_gains_of_the_plan(code, gain):
    assert advice()[code].gain.quantize(D("0.1")) == D(gain)


def test_the_biggest_gain_comes_first_and_shows_its_formula():
    first = advise(FORMULA, OWN, FIELD, LIMITS, STEPS, LOWS)[:2]

    assert {one.code for one in first} == {"drop_2x2", "drop_4x4"}
    two = advice()["drop_2x2"]
    assert (two.before, two.after) == ("20 · 0.5/2 = 5.0", "20 · 0.5/1 = 10.0")


def test_a_step_stops_at_the_lowest_realistic_value():
    four = advice()["drop_4x4"]

    assert four.after == "10 (best of the field) = 10.0"
    assert advice(replace(OWN, drop_4x4=D("0.3")))["drop_4x4"].note == AT_LOW


def test_each_gain_is_the_difference_of_two_scores():
    better = replace(OWN, box=D(45))
    now = formulas.score(FORMULA, OWN, FIELD, LIMITS).points

    assert advice()["box"].gain == formulas.score(FORMULA, better, FIELD, LIMITS).points - now


def test_already_the_best_says_so():
    two = advice(replace(OWN, time1=D(55)))["time1"]

    assert not two.helps and two.note == BEST


@pytest.mark.parametrize(("payload", "offered"), [("1900", True), ("2000", False)])
def test_payload_is_never_added_over_the_limit_but_may_reach_it(payload, offered):
    found = advice(replace(OWN, mass=D(2000), payload=D(payload)))

    assert ("payload" in found) == offered
    assert "exchange" in found  # the total stays the same


def test_over_the_limit_there_is_no_advice():
    assert advice(replace(OWN, payload=D(2500))) == {}


def test_without_our_empty_mass_no_payload_is_added():
    found = advice(replace(OWN, mass=None))

    assert not {"payload", "exchange", "mass"} & set(found)


def test_a_drop_over_20_m_is_told_to_get_within_it():
    two = advice(replace(OWN, drop_2x2=D(25)))["drop_2x2"]

    assert two.label == "2×2 drop within 20 m" and two.gain == D("0.5")


def test_a_manual_landing_is_worth_more_than_anything_else():
    own = replace(OWN, autonomous1=False, autonomous2=False)

    first = advise(FORMULA, own, FIELD, LIMITS, STEPS, LOWS)[0]

    assert first.code == "autonomous" and first.gain.quantize(D("0.1")) == D("19.0")


def test_nothing_known_gives_no_advice():
    assert advise(FORMULA, formulas.Own(), FIELD, LIMITS, STEPS, LOWS) == []
