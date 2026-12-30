"""What the Score page shows (docs/plans/milestone-3c.md, "The pages"). Reads only."""

from dataclasses import dataclass
from decimal import Decimal

from rules.models import CheckType, RuleCheck, ScoreFormula

from . import formulas
from .advice import Advice, advise
from .formats import number, points
from .models import FIELDS, UNITS, BaseValue, Basis, Quantity, Slot
from .values import OwnValue, as_own

# Term code -> what it is called inside a task.
TERM_NAMES = {
    "box": "Box volume",
    "setup1": "Setup time",
    "setup2": "Setup time",
    "mass": "Empty mass",
    "time1": "Flight time",
    "time2": "Flight time",
    "payload": "Payload",
    "drop_4x4": "4×4 drop",
    "drop_2x2": "2×2 drop",
}
# The reading V7 leaves open behind a term (docs/plans/milestone-3c.md, "What V7 leaves open").
OPEN = {
    "payload": "S1",
    "mass": "S2",
    "drop_4x4": "S3",
    "drop_2x2": "S3",
    "setup1": "S10",
    "setup2": "S10",
    "video": "S9",
}
OPEN_QUESTIONS = [
    ("S1", "Payload: one payload or both?", "Both together."),
    ("S2", "“Highest mass reached” (p. 41): the empty mass?", "Yes, the highest unloaded mass."),
    ("S3", "A payload resting exactly on the centre?", "Full points; if a rival's, we get 0."),
    ("S4", "“All teams”: only fixed wing?", "Fixed wing only."),
    ("S5", "Conduct penalty: from the total or each task?", "Once, from the total."),
    ("S9", "How do the video's 100 marks become 10 points?", "Divided by 10."),
    ("S10", "Is the best setup time taken per task?", "One value for both."),
]
WHY = {
    formulas.Why.MISSING: "No value of ours: no points yet.",
    formulas.Why.BEST: "Ours is the best of the field.",
    formulas.Why.NO_FIELD: "Nobody else has a value: ours is the best.",
    formulas.Why.OFF_TARGET: "Farther than the limit: no points.",
    formulas.Why.NOT_DETECTED: "Target not detected: no points.",
    formulas.Why.RIVAL_AT_ZERO: "Another team is exactly on the centre: no points.",
}


def amount(quantity: str, value: Decimal | None) -> str:
    """'1600 g', '36 L', 'Yes'; "" for none."""
    if value is None:
        return ""
    if quantity == Quantity.AUTONOMOUS:
        return "Yes" if value == 1 else "No"
    unit = "point" if quantity == Quantity.VIDEO and value == 1 else UNITS[quantity]
    return f"{number(value, 1 if quantity == Quantity.BOX else 3)} {unit}".strip()


def limits_of(version) -> formulas.Limits:
    """The formula's limits, from the version's rule checks. The strictest, if there are two."""
    checks = RuleCheck.objects.filter(
        rule__version=version,
        rule__deleted_at__isnull=True,
        deleted_at__isnull=True,
        type__in=[CheckType.MASS_MAX, CheckType.MEASUREMENT_MAX],
    ).select_related("measurement_type")
    wanted = {
        "setup_time": ("setup_s", "s"),
        "task1_time": ("time1_s", "s"),
        "task2_time": ("time2_s", "s"),
        "drop_error_4x4": ("drop_m", "m"),
        "drop_error_2x2": ("drop_m", "m"),
    }
    found: dict[str, Decimal] = {}
    for check in checks:
        if check.type == CheckType.MASS_MAX:
            name, unit = "mass_g", "g"
        elif check.measurement_type.code in wanted:
            name, unit = wanted[check.measurement_type.code]
        else:
            continue
        if check.unit == unit and check.limit is not None:
            found[name] = min(check.limit, found.get(name, check.limit))
    return formulas.Limits(**found)


def base_values() -> dict[tuple[str, str], BaseValue]:
    return {(row.quantity, row.slot): row for row in BaseValue.objects.all()}


def field_of(base: dict, preset: str) -> formulas.Field:
    names = formulas.Field.__dataclass_fields__
    return formulas.Field(
        **{name: base[name, preset].value for name in names if (name, preset) in base}
    )


@dataclass(frozen=True)
class Row:
    """One term of the breakdown."""

    name: str
    ours: str
    origin: str  # "data", "estimate" or ""
    others: str
    basis: str  # "assumption", "calibrated" or ""
    points: str
    weight: str
    why: str
    open: str  # "S1": V7 leaves this open


def rows(task, ours: dict, others: dict) -> list[Row]:
    """`ours`: by term code, anything with `value` and `origin`. `others`: by quantity of the
    field, (value, where from)."""
    found = []
    for term in task.terms:
        own = ours.get(term.code)
        field = "setup" if term.code.startswith("setup") else term.code
        value, basis = others.get(field, (None, ""))
        found.append(
            Row(
                name=TERM_NAMES[term.code],
                ours=amount(term.code, own.value) if own else "",
                origin=own.origin if own else "",
                others=amount(field, value),
                basis=basis,
                points=points(term.points),
                weight=number(term.weight),
                why=WHY.get(term.why, ""),
                open=OPEN.get(term.code, ""),
            )
        )
    return found


# What a step changes -> the quantity of the others it is compared with.
COMPARED = {"setup1": "setup", "setup2": "setup"}
TOP = 3


def _words(values) -> str:
    return " and ".join(dict.fromkeys(value for value in values if value))


def _advice_row(one: Advice, values, base, preset) -> dict:
    ours = _words(values[q].origin for q in one.quantities)
    fields = (COMPARED.get(q, q) for q in one.quantities)
    others = _words(base[f, preset].status for f in fields if (f, preset) in base)
    return {
        "label": one.label,
        "gain": points(one.gain) if one.helps else "",
        "before": one.before,
        "after": one.after,
        "note": one.note,
        "ours": ours,
        "others": others,
    }


def _advice(formula, own, limits, values, base, preset) -> dict:
    steps = {q: row.value for (q, slot), row in base.items() if slot == Slot.STEP}
    lows = {q: row.value for (q, slot), row in base.items() if slot == Slot.LOW}
    found = advise(formula, own, field_of(base, preset), limits, steps, lows)
    rows = [_advice_row(one, values, base, preset) for one in found]
    top = [row for row in rows if row["gain"]][:TOP]
    return {"top": top, "rest": [row for row in rows if row not in top]}


@dataclass(frozen=True)
class Page:
    total: formulas.Total
    headline: str
    maximum: str
    at_least: bool
    missing: list[str]
    over: str  # "" or the sentence that the aircraft is over the mass limit
    excess: str  # "" or how many grams must come off
    advice: dict
    counts: str
    tasks: list[dict]
    video: dict


def _origin_counts(values, base, preset) -> str:
    used = [one.origin for one in values.values() if one.value is not None]
    others = [
        row.status
        for (quantity, slot), row in base.items()
        if slot == preset and quantity != Quantity.VIDEO
    ]
    estimates = used.count("estimate")
    parts = [
        f"{used.count('data')} from data",
        f"{estimates} estimate{'' if estimates == 1 else 's'}",
    ]
    assumptions = others.count(Basis.ASSUMPTION)
    parts.append(f"{assumptions} assumption{'' if assumptions == 1 else 's'}")
    if calibrated := others.count(Basis.CALIBRATED):
        parts.append(f"{calibrated} calibrated")
    return ", ".join(parts)


def build(formula: ScoreFormula, version, values: dict[str, OwnValue], preset: str) -> Page:
    base, limits = base_values(), limits_of(version)
    own = as_own(values)
    total = formulas.score(formula, own, field_of(base, preset), limits)

    missing = [*total.missing]
    if values["autonomous"].value is None:
        missing.append("autonomous")
    over = formulas.over_mass_limit(own, limits)
    sentence = ""
    if over is not None:
        loaded = own.mass + (own.payload or 0)
        sentence = (
            f"{number(loaded)} g is over the {number(limits.mass_g)} g limit: "
            "eliminated (pp. 34, 61)."
        )
    others = {
        quantity: (row.value, row.status)
        for (quantity, slot), row in base.items()
        if slot == preset
    }
    tasks = []
    for name, task in (("Task 1", total.task1), ("Task 2", total.task2)):
        tasks.append(
            {
                "name": name,
                "points": points(task.points),
                "maximum": number(task.maximum),
                "factor": number(task.factor) if task.factor != 1 else "",
                "rows": rows(task, values, others),
            }
        )
    video = values["video"]
    return Page(
        total=total,
        headline=points(total.at_least if missing else total.points),
        maximum=number(total.maximum),
        at_least=bool(missing),
        missing=[Quantity(code).label for code in missing],
        over=sentence,
        excess="" if over is None else number(over),
        advice=_advice(formula, own, limits, values, base, preset),
        counts=_origin_counts(values, base, preset),
        tasks=tasks,
        video={
            "value": "" if video.value is None else points(video.value),
            "origin": video.origin,
            "maximum": number(formula.video_max),
            "note": video.estimate.note if video.estimate else "",
        },
    )


def preset_of(value: str | None) -> str:
    return value if value in FIELDS else "typical"
