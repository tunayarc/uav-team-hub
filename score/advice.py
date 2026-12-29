"""What one step of each thing would give (docs/plans/milestone-3c.md, "Improvement advice").

Pure: each gain is the score with one step better minus the score now, both by the formula
of `score.formulas`. Each step is tried alone. Nothing here may take the loaded aircraft over
the mass limit: without our empty mass the limit cannot be checked, so no payload is added.
"""

from dataclasses import dataclass, replace
from decimal import Decimal

from . import formulas
from .formats import number, points
from .formulas import Why

ZERO = Decimal(0)
# Below this a gain reads "0.0".
NOTHING = Decimal("0.05")

BEST = "Already the best of this field: no more points."
AT_LOW = "Already at the lowest realistic value."
NOTES = {
    Why.OFF_TARGET: "Still farther than the limit: no points.",
    Why.NOT_DETECTED: "Target not detected: no points.",
    Why.RIVAL_AT_ZERO: "Another team is exactly on the centre: no points.",
}


@dataclass(frozen=True)
class Advice:
    code: str
    label: str
    quantities: tuple[str, ...]  # of ours, that the step changes
    gain: Decimal = ZERO
    before: str = ""  # the changed terms, now
    after: str = ""  # and with the step
    note: str = ""  # why there is nothing to gain

    @property
    def helps(self) -> bool:
        return self.gain >= NOTHING


def _expression(term) -> str:
    weight = number(term.weight)
    if term.why in (Why.BEST, Why.NO_FIELD):
        return f"{weight} (best of the field)"
    if not term.ratio:
        return "0"
    top, bottom = (term.own, term.best) if term.code == "payload" else (term.best, term.own)
    return f"{weight} · {number(top)}/{number(bottom)}"


def _side(total, codes) -> str:
    """The terms of the changed quantities, task by task, and what they add up to."""
    parts, value = [], ZERO
    for task in (total.task1, total.task2):
        terms = [term for term in task.terms if term.code in codes]
        if not terms:
            continue
        text = " + ".join(_expression(term) for term in terms)
        if task.factor != 1:
            text = f"{number(task.factor)} · ({text})"
        parts.append(text)
        value += task.factor * sum((term.points for term in terms), ZERO)
    return f"{' + '.join(parts)} = {points(value)}"


def _terms(total, codes):
    return [
        term for task in (total.task1, total.task2) for term in task.terms if term.code in codes
    ]


class _Steps:
    def __init__(self, formula, own, others, limits):
        self.formula, self.own, self.others, self.limits = formula, own, others, limits
        self.now = formulas.score(formula, own, others, limits)
        self.found: list[Advice] = []

    def add(self, code: str, label: str, changes: dict) -> None:
        then_own = replace(self.own, **changes)
        if formulas.over_mass_limit(then_own, self.limits) is not None:
            return
        then = formulas.score(self.formula, then_own, self.others, self.limits)
        codes = tuple(changes)
        gain = then.points - self.now.points
        note = ""
        if gain < NOTHING:
            now = _terms(self.now, codes)
            reasons = [NOTES[term.why] for term in _terms(then, codes) if term.why in NOTES]
            if reasons:
                note = reasons[0]
            elif now and all(term.why in (Why.BEST, Why.NO_FIELD) for term in now):
                note = BEST
        self.found.append(
            Advice(code, label, codes, gain, _side(self.now, codes), _side(then, codes), note)
        )

    def at_low(self, code: str, label: str, quantities) -> None:
        self.found.append(Advice(code, label, tuple(quantities), note=AT_LOW))


def _lower(value: Decimal, step: Decimal, low: Decimal | None) -> Decimal | None:
    """One step down, not below the lowest realistic value. None: no step is left. The
    formula divides by these, so without a lowest value a step never reaches 0."""
    floor = ZERO if low is None else low
    new = max(value - step, floor)
    return None if new >= value or new <= 0 else new


LOWER = [
    # quantity, label, unit
    ("box", "Box volume", "L"),
    ("mass", "Empty mass", "g"),
    ("time1", "Task 1 time", "s"),
    ("time2", "Task 2 time", "s"),
    ("drop_4x4", "4×4 drop", "m"),
    ("drop_2x2", "2×2 drop", "m"),
]


def advise(formula, own, others, limits, steps: dict, lows: dict) -> list[Advice]:
    """The most useful first. `steps` and `lows`: by quantity, from the base values.

    A value nobody has gives no advice: it is listed as missing. Over the mass limit there is
    no score to add to, so there is no advice either."""
    if formulas.over_mass_limit(own, limits) is not None:
        return []
    found = _Steps(formula, own, others, limits)
    mass, payload = own.mass, own.payload

    for quantity, name, unit in LOWER:
        value, step = getattr(own, quantity), steps.get(quantity)
        if value is None or step is None:
            continue
        label = f"{name} −{number(step)} {unit}"
        drop = quantity.startswith("drop")
        if drop and limits.drop_m is not None and value > limits.drop_m:
            found.add(
                quantity, f"{name} within {number(limits.drop_m)} m", {quantity: limits.drop_m}
            )
            continue
        new = _lower(value, step, lows.get(quantity))
        if new is None:
            found.at_low(quantity, label, [quantity])
        else:
            found.add(quantity, label, {quantity: new})

    setups = {q: getattr(own, q) for q in ("setup1", "setup2") if getattr(own, q) is not None}
    if setups and (step := steps.get("setup")) is not None:
        label = f"Setup time −{number(step)} s"
        changes = {q: _lower(value, step, lows.get("setup")) for q, value in setups.items()}
        changes = {q: new for q, new in changes.items() if new is not None}
        if changes:
            found.add("setup", label, changes)
        else:
            found.at_low("setup", label, setups)

    step = steps.get("payload")
    if payload is not None and mass is not None and step is not None:
        found.add("payload", f"Payload +{number(step)} g", {"payload": payload + step})
    step = steps.get("mass")
    if payload is not None and mass is not None and step is not None:
        new = _lower(mass, step, lows.get("mass"))
        if new is not None:
            moved = mass - new
            label = f"{number(moved)} g from the airframe to the payload"
            found.add("exchange", label, {"mass": new, "payload": payload + moved})

    result = found.found
    step = steps.get("video")
    if own.video is not None and step is not None:
        new = min(own.video + step, formula.video_max)
        label = f"Video +{number(step)} point{'' if step == 1 else 's'}"
        gain = new - own.video
        note = "" if gain >= NOTHING else "Already the full video score."
        result.append(
            Advice("video", label, ("video",), gain, points(own.video), points(new), note)
        )

    if own.autonomous1 is False or own.autonomous2 is False:
        then = formulas.score(
            formula, replace(own, autonomous1=True, autonomous2=True), others, limits
        )
        sides = []
        for total in (found.now, then):
            parts = []
            for task in (total.task1, total.task2):
                bracket = points(sum((term.points for term in task.terms), ZERO))
                factor = "" if task.factor == 1 else f"{number(task.factor)} · "
                parts.append(f"{factor}{bracket}")
            value = sum(
                (
                    t.factor * sum((x.points for x in t.terms), ZERO)
                    for t in (total.task1, total.task2)
                ),
                ZERO,
            )
            sides.append(f"{' + '.join(parts)} = {points(value)}")
        result.append(
            Advice(
                "autonomous",
                "Autonomous take-off and landing",
                ("autonomous",),
                then.points - found.now.points,
                *sides,
            )
        )

    # A stable sort: equal gains keep the order above.
    return sorted(result, key=lambda one: -one.gain)
