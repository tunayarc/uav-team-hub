import itertools

import pytest
from django.utils import timezone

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
