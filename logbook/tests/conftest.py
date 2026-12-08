import json
from datetime import date
from pathlib import Path

import pytest
from django.conf import settings

MODEL_FILE = Path(settings.BASE_DIR) / "data" / "model.json"


@pytest.fixture
def imported(db):
    """The real model (with its ten capabilities) imported."""
    from arch.importer import apply

    apply(json.loads(MODEL_FILE.read_text(encoding="utf-8")), file_sha256="test")


@pytest.fixture
def cap(imported):
    from arch.models import Capability

    return lambda key: Capability.objects.get(key=key)


@pytest.fixture
def mtype(db):
    from logbook.models import MeasurementType

    return lambda code: MeasurementType.objects.get(code=code)


@pytest.fixture
def entry_data():
    """The fields of a valid test entry; change what the test is about."""

    def make(**changes):
        data = {
            "date": date(2026, 12, 5),
            "type": "decision",  # a test entry needs a result: tests that want one say so
            "title": "Failsafe bench test",
            "text": "Cut the RC link and timed the reaction.",
            "configuration": "airframe Rev B",
            "node": None,
            "subteam": "avionics",
            "lang": "",
            "is_flight": False,
        }
        data.update(changes)
        return data

    return make
