"""The formulas of V7, p. 62, against the example worked by hand in docs/plans/milestone-3c.md."""

import json
import random
from dataclasses import fields, replace
from decimal import Decimal as D

import pytest
from django.conf import settings

from rules.models import SCORE_NUMBERS, SCORE_TOTALS, ScoreFormula, ScoreStructure
from score import formulas
from score.formulas import Field, Limits, Outcome, Own, Why, over_mass_limit, score

FILE = json.loads((settings.BASE_DIR / "data/rules/2026-v7.json").read_text(encoding="utf-8"))
NUMBERS = {name: D(FILE["score"][name]) for name in SCORE_NUMBERS}
V7 = ScoreFormula(structure=FILE["score"]["structure"], page=62, **NUMBERS)
LIMITS = Limits(mass_g=D(4000), setup_s=D(480), time1_s=D(300), time2_s=D(600), drop_m=D(20))
BEST = Field(
    box=D(40),
    setup=D(120),
    mass=D(1500),
    payload=D(2000),
    time1=D(60),
    time2=D(150),
    drop_4x4=D("0.5"),
    drop_2x2=D("0.5"),
)
OURS = Own(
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


def total(others=BEST, limits=LIMITS, **changes):
    return score(V7, replace(OURS, **changes), others, limits)


def points(task) -> dict:
    return {term.code: term.points for term in task.terms}


def term(task, code):
    return next(one for one in task.terms if one.code == code)


# --- the worked example --------------------------------------------------------------------


def test_the_worked_example():
    result = total()
    assert points(result.task1) == {
        "box": D("4.8"),
        "setup1": D("4.5"),
        "mass": D("4.5"),
        "time1": D("9.0"),
    }
    assert result.task1.points == D("22.8")
    assert points(result.task2) == {
        "box": D("3.2"),
        "setup2": D("2.4"),
        "mass": D("3.0"),
        "payload": D(16),
        "drop_4x4": D(5),
        "drop_2x2": D(5),
        "time2": D(6),
    }
    assert result.task2.points == D("40.6")
    assert (result.points, result.at_least, result.missing) == (D("71.4"), D("71.4"), ())


def test_the_penalty_stands_outside_the_bracket():
    """The 2025 rulebook had it inside: that would give 21.42."""
    result = total(autonomous2=False, pole2=True)
    assert result.task2.points == D("18.42")
    assert result.points == D("49.22")


def test_the_maximums_are_10_30_and_70():
    best = {f.name: getattr(BEST, f.name) for f in fields(Field) if f.name != "setup"}
    result = total(**best, setup1=D(120), setup2=D(120), video=D(10))
    assert (result.video, result.task1.points, result.task2.points) == (10, 30, 70)
    assert result.points == result.maximum == 110
    assert (result.task1.maximum, result.task2.maximum) == (30, 70)


# --- the best of the field includes us ---------------------------------------------------------


def test_being_better_than_the_field_gives_the_whole_term_and_no_more():
    result = total(drop_2x2=D("0.25"))
    one = term(result.task2, "drop_2x2")
    assert (one.points, one.best, one.why) == (20, D("0.25"), Why.BEST)
    assert result.task2.points == D("55.6")
    assert term(total(payload=D(2100)).task2, "payload").points == 20


def test_no_ratio_is_ever_more_than_one():
    draw = random.Random(62)

    def value(low, high):
        return D(draw.randint(low, high)) / 10

    for _ in range(500):
        own = Own(
            box=value(100, 1200),
            setup1=value(300, 4800),
            setup2=value(300, 4800),
            mass=value(8000, 30000),
            payload=value(0, 26000),
            time1=value(300, 3000),
            time2=value(600, 6000),
            drop_4x4=value(0, 300),
            drop_2x2=value(0, 300),
            video=value(0, 100),
        )
        others = Field(
            box=value(100, 1200),
            setup=value(300, 4800),
            mass=value(8000, 30000),
            payload=value(0, 26000),
            time1=value(300, 3000),
            time2=value(600, 6000),
            drop_4x4=value(0, 300),
            drop_2x2=value(0, 300),
        )
        result = score(V7, own, others, LIMITS)
        assert all(
            0 <= one.ratio <= 1 for task in (result.task1, result.task2) for one in task.terms
        )
        assert 0 <= result.points <= 110


def test_a_term_nobody_else_has_a_value_for_is_ours():
    result = score(V7, OURS, Field(), LIMITS)
    assert (result.task1.points, result.task2.points) == (30, 70)
    assert {one.why for one in result.task2.terms} == {Why.NO_FIELD}


# --- drops -------------------------------------------------------------------------------------


def test_a_drop_at_20_m_counts_and_one_beyond_it_does_not():
    assert term(total(drop_4x4=D(20)).task2, "drop_4x4").points == D("0.25")
    far = total(drop_4x4=D("20.01"))
    assert (term(far.task2, "drop_4x4").points, term(far.task2, "drop_4x4").why) == (
        0,
        Why.OFF_TARGET,
    )
    assert far.task2.points == D("35.6")  # only that target is lost
    assert far.task2.outcome == Outcome.SUCCESS


def test_a_rival_beyond_20_m_is_nobody_s_best():
    one = term(total(others=replace(BEST, drop_4x4=D(25)), drop_4x4=D(3)).task2, "drop_4x4")
    assert (one.points, one.why) == (10, Why.NO_FIELD)


def test_a_drop_exactly_on_the_centre():
    """V7 says nothing about it: our reading S3."""
    ours = term(total(drop_2x2=D(0)).task2, "drop_2x2")
    assert (ours.points, ours.why) == (20, Why.BEST)
    at_zero = replace(BEST, drop_2x2=D(0))
    rival = term(total(others=at_zero).task2, "drop_2x2")
    assert (rival.points, rival.why) == (0, Why.RIVAL_AT_ZERO)
    both = term(total(others=at_zero, drop_2x2=D(0)).task2, "drop_2x2")
    assert both.points == 20


def test_without_the_detection_the_drops_give_nothing():
    result = total(detected=False)
    assert points(result.task2)["drop_4x4"] == points(result.task2)["drop_2x2"] == 0
    assert result.task2.points == D("30.6")


# --- failed, and not logged ----------------------------------------------------------------------


def test_without_task_1_task_2_gives_nothing():
    result = total(task1=Outcome.FAILED)
    assert (result.task1.points, result.task2.points, result.points) == (0, 0, 8)
    assert (result.task1.why, result.task2.why) == (Why.FAILED, Why.NO_TASK_1)
    assert total(task2=Outcome.FAILED).points == D("30.8")


@pytest.mark.parametrize(
    ("change", "task", "why"),
    [
        ({"setup1": D(481)}, "task1", Why.SETUP_TOO_LONG),
        ({"time1": D(301)}, "task1", Why.TIME_TOO_LONG),
        ({"setup2": D(481)}, "task2", Why.SETUP_TOO_LONG),
        ({"time2": D(601)}, "task2", Why.TIME_TOO_LONG),
    ],
)
def test_a_logged_value_over_its_limit_fails_the_task(change, task, why):
    found = getattr(total(**change), task)
    assert (found.points, found.outcome, found.why) == (0, Outcome.FAILED, why)
    exactly = {name: value - 1 for name, value in change.items()}
    assert getattr(total(**exactly), task).points > 0


def test_a_result_that_was_not_logged_is_not_a_failure():
    """The score if it succeeded, never 0 (D81)."""
    result = total(task1=Outcome.NOT_LOGGED)
    assert result.task1.points == D("22.8")
    assert (result.task1.outcome, result.task1.why) == (Outcome.NOT_LOGGED, None)
    assert result.task1.unlogged == ("task",)
    assert result.task1.at_least == 0
    assert (result.task2.points, result.task2.at_least) == (D("40.6"), 0)
    assert (result.points, result.at_least) == (D("71.4"), 8)  # the video is sure


def test_autonomy_and_detection_that_were_not_logged():
    task = total(autonomous1=None).task1
    assert (task.points, task.at_least) == (D("22.8"), D("15.96"))
    assert task.unlogged == ("autonomous",)
    task = total(autonomous2=None, detected=None).task2
    assert (task.points, task.at_least) == (D("40.6"), D("0.7") * D("30.6"))
    assert task.unlogged == ("autonomous", "detected")


@pytest.mark.parametrize("name", ["box", "setup1", "mass", "time1", "payload", "drop_2x2", "video"])
def test_a_missing_value_gives_nothing_and_is_named(name):
    result = total(**{name: None})
    assert result.missing == (name,)
    assert result.points < D("71.4")
    assert (
        result.points
        == total().points
        - {
            "box": D(8),
            "setup1": D("4.5"),
            "mass": D("7.5"),
            "time1": D(9),
            "payload": D(16),
            "drop_2x2": D(5),
            "video": D(8),
        }[name]
    )


@pytest.mark.parametrize("name", ["box", "setup1", "setup2", "mass", "time1", "time2"])
def test_zero_is_refused_where_the_formula_divides(name):
    with pytest.raises(ValueError, match="more than 0"):
        total(**{name: D(0)})


# --- penalties and the limit --------------------------------------------------------------------


def test_the_conduct_penalty_is_taken_once_from_the_total():
    assert total(conduct=D(5)).points == D("66.4")
    for wrong in ({"conduct": D(6)}, {"conduct": D(-1)}, {"video": D(11)}):
        with pytest.raises(ValueError):
            total(**wrong)


def test_a_score_can_go_below_zero():
    """V7 has no lower bound: the page shows what the formula gives (S7)."""
    poor = {name: None for name in ("box", "setup1", "mass")}
    assert total(**poor, time1=D(300), pole1=True).task1.points == D("2.4") - 10


def test_the_mass_limit():
    assert over_mass_limit(OURS, LIMITS) is None
    assert over_mass_limit(replace(OURS, payload=D(2000)), LIMITS) is None  # exactly 4000 g
    assert over_mass_limit(replace(OURS, payload=D(2120)), LIMITS) == 120
    assert over_mass_limit(replace(OURS, mass=None), LIMITS) is None
    assert over_mass_limit(replace(OURS, payload=None, mass=D(4001)), LIMITS) == 1


def test_every_structure_has_its_formula_and_its_totals():
    assert set(formulas.FORMULAS) == set(ScoreStructure.values) == set(SCORE_TOTALS)
