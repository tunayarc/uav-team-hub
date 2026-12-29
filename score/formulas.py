"""The score formulas of the rulebook as pure functions (SPEC §10c; V7, pp. 61-63).

Nothing here reads the database. The numbers come from the version's `ScoreFormula`, the
limits from its rule checks, our values and the field's from the caller. What V7 leaves open
is read as S1 to S11 of docs/plans/milestone-3c.md say (D80).

A value nobody has is `None`, never 0: its term gives no points and is named as missing, so
the total is "at least". A result nobody logged is not a failure (D81): `points` assumes that
it succeeded, `at_least` does not.
"""

from collections.abc import Callable
from dataclasses import dataclass, replace
from decimal import Decimal
from enum import StrEnum

ZERO, ONE = Decimal(0), Decimal(1)


class Outcome(StrEnum):
    """What the log says about a task."""

    SUCCESS = "success"
    NOT_LOGGED = "not_logged"
    FAILED = "failed"


class Why(StrEnum):
    """Why a term or a task gives no points, or why a term gives all of them."""

    MISSING = "missing"  # we have no value
    NO_FIELD = "no_field"  # nobody else has one: ours is the best
    BEST = "best"  # ours is the best of the field, or as good
    OFF_TARGET = "off_target"  # the drop is farther away than the limit
    NOT_DETECTED = "not_detected"  # no accuracy points without the detection (p. 39)
    RIVAL_AT_ZERO = "rival_at_zero"  # somebody else dropped exactly on the centre (S3)
    FAILED = "failed"
    SETUP_TOO_LONG = "setup_too_long"
    TIME_TOO_LONG = "time_too_long"
    NO_TASK_1 = "no_task_1"


@dataclass(frozen=True)
class Limits:
    """From the version's rule checks. None: that version has no such limit."""

    mass_g: Decimal | None = None
    setup_s: Decimal | None = None
    time1_s: Decimal | None = None
    time2_s: Decimal | None = None
    drop_m: Decimal | None = None


@dataclass(frozen=True)
class Field:
    """The best values of the other teams. Ours are added by the formula."""

    box: Decimal | None = None
    setup: Decimal | None = None
    mass: Decimal | None = None
    payload: Decimal | None = None
    time1: Decimal | None = None
    time2: Decimal | None = None
    drop_4x4: Decimal | None = None
    drop_2x2: Decimal | None = None


@dataclass(frozen=True)
class Own:
    """One aircraft in one competition: box in litres, times in s, masses in g, drops in m."""

    box: Decimal | None = None
    setup1: Decimal | None = None  # with the added touches (p. 30)
    setup2: Decimal | None = None
    mass: Decimal | None = None  # without payloads
    payload: Decimal | None = None  # both together (S1)
    time1: Decimal | None = None
    time2: Decimal | None = None
    drop_4x4: Decimal | None = None
    drop_2x2: Decimal | None = None
    video: Decimal | None = None
    task1: Outcome = Outcome.SUCCESS
    task2: Outcome = Outcome.SUCCESS
    # Take-off and landing without a pilot, in the flight of each task. None: not logged.
    autonomous1: bool | None = True
    autonomous2: bool | None = True
    detected: bool | None = True
    pole1: bool = False  # passed a pole on the inside
    pole2: bool = False
    conduct: Decimal = ZERO


@dataclass(frozen=True)
class Term:
    code: str
    weight: Decimal
    own: Decimal | None
    best: Decimal | None  # of the whole field, ours included
    ratio: Decimal
    why: Why | None = None

    @property
    def points(self) -> Decimal:
        """Before the factor for a manual take-off or landing."""
        return self.weight * self.ratio


@dataclass(frozen=True)
class Task:
    terms: tuple[Term, ...]
    factor: Decimal
    penalty: Decimal
    maximum: Decimal
    points: Decimal
    at_least: Decimal
    outcome: Outcome
    why: Why | None = None  # why it gives 0
    unlogged: tuple[str, ...] = ()  # results that `points` takes as a success

    @property
    def missing(self) -> tuple[str, ...]:
        return tuple(term.code for term in self.terms if term.why == Why.MISSING)


@dataclass(frozen=True)
class Total:
    video: Decimal | None
    task1: Task
    task2: Task
    conduct: Decimal
    maximum: Decimal
    missing: tuple[str, ...]

    @property
    def points(self) -> Decimal:
        return (self.video or ZERO) + self.task1.points + self.task2.points - self.conduct

    @property
    def at_least(self) -> Decimal:
        return (self.video or ZERO) + self.task1.at_least + self.task2.at_least - self.conduct


# --- one term --------------------------------------------------------------------------------


def _lowest(code: str, weight, own, others) -> Term:
    """The lowest value of all teams divided by ours. All teams includes us, so it is
    never more than 1."""
    if own is None:
        return Term(code, weight, None, others, ZERO, Why.MISSING)
    if own <= 0:
        raise ValueError(f"{code} must be more than 0.")
    if others is None:
        return Term(code, weight, own, own, ONE, Why.NO_FIELD)
    if own <= others:
        return Term(code, weight, own, own, ONE, Why.BEST)
    return Term(code, weight, own, others, others / own)


def _payload(weight, own, others) -> Term:
    """Ours divided by the heaviest of all teams."""
    code = "payload"
    if own is None:
        return Term(code, weight, None, others, ZERO, Why.MISSING)
    if own <= 0:
        return Term(code, weight, own, others, ZERO)
    if others is None:
        return Term(code, weight, own, own, ONE, Why.NO_FIELD)
    if own >= others:
        return Term(code, weight, own, own, ONE, Why.BEST)
    return Term(code, weight, own, others, own / others)


def _drop(code: str, weight, own, others, limit, detected) -> Term:
    """The smallest distance of all teams divided by ours. A drop farther away than the
    limit gives nothing (exactly on it still counts) and is nobody's best."""
    if others is not None and limit is not None and others > limit:
        others = None
    if detected is False:
        return Term(code, weight, own, others, ZERO, Why.NOT_DETECTED)
    if own is None:
        return Term(code, weight, None, others, ZERO, Why.MISSING)
    if limit is not None and own > limit:
        return Term(code, weight, own, others, ZERO, Why.OFF_TARGET)
    if others is None:
        return Term(code, weight, own, own, ONE, Why.NO_FIELD)
    if own <= others:  # 0 too: nothing is closer (S3)
        return Term(code, weight, own, own, ONE, Why.BEST)
    if others == 0:
        return Term(code, weight, own, others, ZERO, Why.RIVAL_AT_ZERO)
    return Term(code, weight, own, others, others / own)


# --- fixed wing, 2026 (p. 62) ------------------------------------------------------------------


def _task(formula, terms, *, autonomous, pole, outcome, why, unlogged=(), sure=None) -> Task:
    """c · [terms] − penalty: the penalty stands outside the bracket, so the factor does not
    make it smaller. `sure`: the terms if what was not logged did not succeed."""
    maximum = sum((term.weight for term in terms), ZERO)
    penalty = formula.pole_penalty if pole else ZERO
    factor = formula.manual_factor if autonomous is False else ONE
    if why is not None:
        return Task(terms, factor, ZERO, maximum, ZERO, ZERO, Outcome.FAILED, why)
    bracket = sum((term.points for term in terms), ZERO)
    points = factor * bracket - penalty
    low = ONE if autonomous else formula.manual_factor
    at_least = low * sum((term.points for term in sure or terms), ZERO) - penalty
    if outcome == Outcome.NOT_LOGGED:
        at_least = min(at_least, ZERO)
    return Task(terms, factor, penalty, maximum, points, at_least, outcome, None, unlogged)


def _why_zero(outcome, setup, time, limits: Limits, time_limit) -> Why | None:
    """What was logged as a failure. A value nobody logged is none."""
    if outcome == Outcome.FAILED:
        return Why.FAILED
    if setup is not None and limits.setup_s is not None and setup > limits.setup_s:
        return Why.SETUP_TOO_LONG
    if time is not None and time_limit is not None and time > time_limit:
        return Why.TIME_TOO_LONG
    return None


def _unlogged(outcome, **results) -> tuple[str, ...]:
    names = ["task"] if outcome == Outcome.NOT_LOGGED else []
    return (*names, *(name for name, value in results.items() if value is None))


def fixed_wing_2026_task1(formula, own: Own, others: Field, limits: Limits) -> Task:
    terms = (
        _lowest("box", formula.task1_box, own.box, others.box),
        _lowest("setup1", formula.task1_setup, own.setup1, others.setup),
        _lowest("mass", formula.task1_mass, own.mass, others.mass),
        _lowest("time1", formula.task1_time, own.time1, others.time1),
    )
    return _task(
        formula,
        terms,
        autonomous=own.autonomous1,
        pole=own.pole1,
        outcome=own.task1,
        why=_why_zero(own.task1, own.setup1, own.time1, limits, limits.time1_s),
        unlogged=_unlogged(own.task1, autonomous=own.autonomous1),
    )


def fixed_wing_2026_task2(formula, own: Own, others: Field, limits: Limits) -> Task:
    """One flight of Task 2. Whether Task 1 succeeded before it is the total's business."""

    def terms(detected):
        drop = limits.drop_m
        return (
            _lowest("box", formula.task2_box, own.box, others.box),
            _lowest("setup2", formula.task2_setup, own.setup2, others.setup),
            _lowest("mass", formula.task2_mass, own.mass, others.mass),
            _payload(formula.task2_payload, own.payload, others.payload),
            _drop(
                "drop_4x4", formula.task2_drop_4x4, own.drop_4x4, others.drop_4x4, drop, detected
            ),
            _drop(
                "drop_2x2", formula.task2_drop_2x2, own.drop_2x2, others.drop_2x2, drop, detected
            ),
            _lowest("time2", formula.task2_time, own.time2, others.time2),
        )

    return _task(
        formula,
        terms(own.detected),
        autonomous=own.autonomous2,
        pole=own.pole2,
        outcome=own.task2,
        why=_why_zero(own.task2, own.setup2, own.time2, limits, limits.time2_s),
        unlogged=_unlogged(own.task2, autonomous=own.autonomous2, detected=own.detected),
        sure=terms(False) if own.detected is None else None,
    )


def fixed_wing_2026(formula, own: Own, others: Field, limits: Limits) -> Total:
    """Video + Task 1 + Task 2 − conduct (p. 61). Without a successful Task 1, Task 2 may not
    even be tried (pp. 30, 36). The conduct penalty is taken once, from the total (S5)."""
    if own.video is not None and not 0 <= own.video <= formula.video_max:
        raise ValueError(f"The video gives 0 to {formula.video_max} points.")
    if not 0 <= own.conduct <= formula.conduct_penalty_max:
        raise ValueError(f"The conduct penalty is 0 to {formula.conduct_penalty_max} points.")
    task1 = fixed_wing_2026_task1(formula, own, others, limits)
    task2 = fixed_wing_2026_task2(formula, own, others, limits)
    if task1.outcome == Outcome.FAILED:
        task2 = _failed(task2, Why.NO_TASK_1)
    elif task1.outcome == Outcome.NOT_LOGGED:
        task2 = replace(task2, at_least=min(task2.at_least, ZERO))
    video = ("video",) if own.video is None else ()
    missing = tuple(dict.fromkeys((*video, *task1.missing, *task2.missing)))
    maximum = formula.video_max + task1.maximum + task2.maximum
    return Total(own.video, task1, task2, own.conduct, maximum, missing)


def _failed(task: Task, why: Why) -> Task:
    if task.outcome == Outcome.FAILED:
        return task  # it says why itself
    return replace(
        task, penalty=ZERO, points=ZERO, at_least=ZERO, outcome=Outcome.FAILED, why=why, unlogged=()
    )


FORMULAS: dict[str, Callable[..., Total]] = {"fixed_wing_2026": fixed_wing_2026}


def score(formula, own: Own, others: Field, limits: Limits) -> Total:
    """By the version's own formula."""
    return FORMULAS[formula.structure](formula, own, others, limits)


def over_mass_limit(own: Own, limits: Limits) -> Decimal | None:
    """By how many grams the loaded aircraft is over the limit: then it does not fly at all
    (pp. 34, 61). None: within the limit, exactly on it, or not known."""
    if own.mass is None or limits.mass_g is None:
        return None
    over = own.mass + (own.payload or ZERO) - limits.mass_g
    return over if over > 0 else None
