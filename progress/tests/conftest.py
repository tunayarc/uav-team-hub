import copy
import json
from pathlib import Path

import pytest
from django.conf import settings

MODEL_FILE = Path(settings.BASE_DIR) / "data" / "model.json"
_DATA = json.loads(MODEL_FILE.read_text(encoding="utf-8"))


@pytest.fixture
def model_data():
    """A fresh copy of data/model.json, safe to change in a test."""
    return copy.deepcopy(_DATA)


@pytest.fixture
def imported(db, model_data):
    """The real model imported; returns the file data used."""
    from arch.importer import apply

    apply(model_data, file_sha256="test")
    return model_data
