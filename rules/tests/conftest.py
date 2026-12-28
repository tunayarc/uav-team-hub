import itertools
from datetime import UTC, datetime, timedelta

import pytest
from django.conf import settings
from django.utils import timezone

from arch.models import Capability
from deadlines import services as calendar
from inventory import services as inventory
from logbook import services as log
from logbook.models import MeasurementType
from rules.models import Alert, CheckState, Confirmation, Rule, RulebookVersion, RuleCheck

SHA = "ab" * 32


class Rows:
    """Valid rows, made without the services; change what the test is about."""

    def __init__(self, user):
        self.user = user
        self.numbers = itertools.count(1)

    def version(self, **fields):
        base = {
            "year": 2026,
            "revision": f"T{next(self.numbers)}",
            "source_name": "rulebook.pdf",
            "source_sha256": SHA,
        }
        return RulebookVersion.objects.create(**{**base, **fields})

    def active(self, **fields):
        return self.version(
            **{
                "status": "active",
                "activated_at": timezone.now(),
                "activated_by": self.user,
                **fields,
            }
        )

    def rule(self, version=None, **fields):
        base = {
            "version": version or self.version(),
            "code": f"rule-{next(self.numbers)}",
            "section": "aircraft",
            "page": 34,
            "quote_tr": "İHA’nın toplam kalkış ağırlığı 4 kg’ı geçemez",
            "summary_en": "At most 4 kg.",
            "outcome": "eliminated",
        }
        return Rule.objects.create(**{**base, **fields})

    def check(self, rule=None, **fields):
        base = {"rule": rule or self.rule(), "type": "unit_count"}
        if fields.get("type", "unit_count") == "unit_count":
            base |= {"category": "camera", "units": 1}
        return RuleCheck.objects.create(**{**base, **fields})

    def confirmation(self, rule=None, **fields):
        base = {
            "rule": rule or self.rule(),
            "note": "Checked on the bench",
            "confirmed_by": self.user,
            "confirmed_at": timezone.now(),
        }
        return Confirmation.objects.create(**{**base, **fields})

    def state(self, check=None, **fields):
        base = {"check_row": check or self.check(), "checked_at": timezone.now()}
        return CheckState.objects.create(**{**base, **fields})

    def alert(self, check=None, **fields):
        base = {"check_row": check or self.check(), "raised_at": timezone.now()}
        return Alert.objects.create(**{**base, **fields})

    def deleted(self, **changes):
        return {
            "deleted_at": timezone.now(),
            "deleted_by": self.user,
            "delete_reason": "Not needed",
            **changes,
        }


@pytest.fixture
def rows(member):
    return Rows(member)


@pytest.fixture
def mtype(db):
    return lambda code: MeasurementType.objects.get(code=code)


@pytest.fixture
def imported(db):
    """The real model, with its capabilities."""
    from arch.importer import apply, load

    data, sha = load(settings.BASE_DIR / "data/model.json")
    apply(data, file_sha256=sha)


class Site:
    """The team's data, written through the real services by a member (and an admin)."""

    def __init__(self, member, admin):
        self.member, self.admin = member, admin
        self.names = itertools.count(1)

    def part(self, category, mass="100", **fields):
        base = {
            "category": category,
            "name": f"Part {next(self.names)}",
            "make": "cots",
            "mass_g": mass,
        }
        return inventory.create_part_type(self.member, {**base, **fields})

    def unit(self, part, status="on_aircraft"):
        return inventory.add_unit(self.member, part.pk, status=status)

    def on(self, category, mass="100", units=1, **fields):
        """A new part with units on the aircraft; returns the first unit."""
        part = self.part(category, mass, **fields)
        return [self.unit(part) for _ in range(units)][0]

    def move(self, unit, status):
        return inventory.move_unit(self.member, unit.part_type_id, unit.pk, status)

    def edit(self, part, **changes):
        names = ("category", "name", "manufacturer", "make", "revision", "mass_g", "in_use")
        data = {name: getattr(part, name) for name in names}
        return inventory.update_part_type(self.member, part.pk, {**data, **changes})

    def test(self, day=0, measured=(), results=(), text="A run"):
        """A test entry `day` days before today. `measured`: [(type code, value)]."""
        data = {
            "date": timezone.localdate() - timedelta(days=day),
            "type": "test",
            "title": text,
        }
        rows = [(MeasurementType.objects.get(code=code), value) for code, value in measured]
        found = [(Capability.objects.get(key=key), result) for key, result in results]
        if not found:
            found = [(Capability.objects.get(key="zero"), "success")]
        return log.create_entry(self.member, data, found, rows)

    def inspection(self, day, at=None):
        return calendar.create_deadline(
            self.admin,
            {
                "name": "Technical inspection",
                "kind": "team",
                "start_date": day,
                "time": at,
                "is_inspection": True,
            },
        )

    def move_inspection(self, mark, day):
        return calendar.update_deadline(self.admin, mark.pk, {"start_date": day})


@pytest.fixture
def site(member, admin_user, imported):
    return Site(member, admin_user)


@pytest.fixture
def clock(monkeypatch):
    """The time, for tests that need events on different days: `clock.at = ...`."""

    class Clock:
        at = datetime(2027, 9, 5, 9, 0, tzinfo=UTC)

        def day(self, day, hour=9):
            self.at = datetime(2027, 9, day, hour, 0, tzinfo=UTC)

    clock = Clock()
    monkeypatch.setattr(timezone, "now", lambda: clock.at)
    return clock


@pytest.fixture
def active_check(rows, mtype, imported):
    """A check of one type in the active version, with the 2026 parameters."""
    versions = []

    def make(kind, outcome="eliminated", **changes):
        fields = {
            "mass_max": {
                "limit": 4000,
                "unit": "g",
                "category": "payload",
                "units": 2,
                "measurement_type": mtype("takeoff_mass"),
            },
            "unit_count": {"category": "camera", "units": 1},
            "measurement_max": {
                "limit": 5,
                "unit": "s",
                "measurement_type": mtype("failsafe_reaction"),
            },
            "capability": {"capability": Capability.objects.get(key="fs")},
            "unchanged_since_inspection": {"category": "motor"},
        }[kind]
        if not versions:
            versions.append(rows.active(revision="V7"))
        rule = rows.rule(versions[0], outcome=outcome)
        check = rows.check(rule, type=kind, **{**fields, **changes})
        return RuleCheck.objects.select_related("measurement_type", "capability").get(pk=check.pk)

    return make
