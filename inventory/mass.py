"""What the aircraft weighs, by its parts. The mass bar and the take-off mass check both
read it here, so they cannot disagree. Reads models only: `rules` imports this module, and
`inventory.services` imports `rules`."""

from collections import Counter
from dataclasses import dataclass, field
from decimal import Decimal

from .models import Status, Unit, revision_label


@dataclass(frozen=True)
class Unweighed:
    part_id: int
    name: str
    units: int


@dataclass(frozen=True)
class AircraftMass:
    """While a part is not weighed, the real mass is at least `total_g`."""

    total_g: Decimal
    units: int
    unweighed: list[Unweighed]
    weighed_units: list[int] = field(default_factory=list)  # heaviest first
    masses: list[Decimal] = field(default_factory=list)  # of the weighed units, same order


def aircraft_mass(*, category: str = "", without: str = "") -> AircraftMass:
    """Only units on the aircraft count (SPEC §8). Added up in Python: SQLite would add
    decimals as floating point."""
    units = Unit.objects.live().filter(
        status=Status.ON_AIRCRAFT, part_type__deleted_at__isnull=True
    )
    if category:
        units = units.filter(part_type__category=category)
    if without:
        units = units.exclude(part_type__category=without)
    rows = units.order_by("part_type__name", "part_type_id").values_list(
        "pk",
        "part_type_id",
        "part_type__name",
        "part_type__revision",
        "part_type__mass_g",
    )
    total, count, missing, weighed = Decimal(0), 0, Counter(), []
    for unit_id, part_id, name, revision, mass in rows:
        count += 1
        if mass is None:
            missing[(part_id, f"{name} {revision_label(revision)}".strip())] += 1
        else:
            total += mass
            weighed.append((-mass, unit_id))
    unweighed = [Unweighed(part_id, name, n) for (part_id, name), n in missing.items()]
    weighed.sort()
    units, masses = [pk for _, pk in weighed], [-mass for mass, _ in weighed]
    return AircraftMass(total, count, unweighed, units, masses)
