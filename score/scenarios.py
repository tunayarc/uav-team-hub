"""All the values of one scenario or flight, and what the formula makes of them (SPEC §10c).
Reads only.

`Values` is what a `ScenarioValue` row holds, by quantity: a number (yes and no are 1 and 0),
where it is from, and a note on the source. A quantity that is not in it is missing.
"""

from dataclasses import dataclass, fields
from decimal import Decimal

from . import formulas
from .formats import number, points
from .models import FIELD_VALUES, OUR_NUMBERS, Origin, Quantity, Side
from .page import limits_of
from .values import OwnValue

ONE, ZERO = Decimal(1), Decimal(0)


@dataclass(frozen=True)
class Given:
    value: Decimal
    origin: str
    source: str = ""


Values = dict[str, Given]

# What a scenario assumes until somebody says otherwise: both tasks succeed, no penalties.
ASSUMED = {
    "task1": ONE,
    "task2": ONE,
    "detected": ONE,
    "pole1": ZERO,
    "pole2": ZERO,
    "conduct": ZERO,
}


def assumed() -> Values:
    return {name: Given(value, Origin.ASSUMPTION) for name, value in ASSUMED.items()}


def own_of(ours: Values) -> formulas.Own:
    def number_of(name):
        return ours[name].value if name in ours else None

    def yes(name):
        return None if name not in ours else ours[name].value == 1

    def outcome(name):
        return formulas.Outcome.FAILED if yes(name) is False else formulas.Outcome.SUCCESS

    return formulas.Own(
        **{name: number_of(name) for name in OUR_NUMBERS},
        task1=outcome("task1"),
        task2=outcome("task2"),
        autonomous1=yes("autonomous1"),
        autonomous2=yes("autonomous2"),
        detected=yes("detected"),
        pole1=yes("pole1") is True,
        pole2=yes("pole2") is True,
        conduct=number_of("conduct") or ZERO,
    )


def field_of(field: Values) -> formulas.Field:
    return formulas.Field(**{name: given.value for name, given in field.items()})


def limits_for(version) -> Values:
    """The version's limits, as a scenario keeps them."""
    limits = limits_of(version)
    source = str(version)
    return {
        one.name: Given(getattr(limits, one.name), Origin.RULEBOOK, source)
        for one in fields(limits)
        if getattr(limits, one.name) is not None
    }


def limits_from(values: Values) -> formulas.Limits:
    return formulas.Limits(**{name: given.value for name, given in values.items()})


def stored(scenario) -> tuple[Values, Values, Values]:
    """(ours, field, limits) of a saved scenario; `scenario.values` is prefetched."""
    sides = {side: {} for side in Side.values}
    for row in scenario.values.all():
        sides[row.side][row.quantity] = Given(row.value, row.origin, row.source)
    return sides[Side.OURS], sides[Side.FIELD], sides[Side.LIMIT]


def from_current(values: dict[str, OwnValue]) -> Values:
    """Our values as they are now, on the assumption that both tasks succeed."""
    ours = assumed()
    for quantity, one in values.items():
        if one.value is None:
            continue
        source = ", ".join(source.text for source in one.sources)
        given = Given(one.value, one.origin, source)
        if quantity == Quantity.AUTONOMOUS:
            ours["autonomous1"] = ours["autonomous2"] = given
        else:
            ours[quantity] = given
    return ours


def from_preset(base: dict, preset: str) -> Values:
    """The field of the base values. `base`: `page.base_values()`."""
    return {
        name: Given(row.value, row.status, row.source)
        for name in FIELD_VALUES
        if (row := base.get((name, preset)))
    }


@dataclass(frozen=True)
class Judged:
    total: formulas.Total
    headline: str
    maximum: str
    at_least: bool
    missing: list[str]
    over: str  # "" or why the aircraft would be eliminated


def over_sentence(own: formulas.Own, limits: formulas.Limits) -> str:
    if formulas.over_mass_limit(own, limits) is None:
        return ""
    loaded = own.mass + (own.payload or 0)
    return (
        f"{number(loaded)} g is over the {number(limits.mass_g)} g limit: eliminated (pp. 34, 61)."
    )


def judge(formula, ours: Values, field: Values, limits: Values) -> Judged:
    own, bounds = own_of(ours), limits_from(limits)
    total = formulas.score(formula, own, field_of(field), bounds)
    missing = [*total.missing]
    if own.autonomous1 is None or own.autonomous2 is None:
        missing.append("autonomous")
    return Judged(
        total=total,
        headline=points(total.at_least if missing else total.points),
        maximum=number(total.maximum),
        at_least=bool(missing),
        missing=[Quantity(code).label for code in missing],
        over=over_sentence(own, bounds),
    )
