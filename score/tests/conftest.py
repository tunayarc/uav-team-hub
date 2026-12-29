from pathlib import Path

import pytest
from django.conf import settings

from accounts.models import Role


@pytest.fixture
def admin(make_user):
    return make_user(Role.ADMIN)


@pytest.fixture
def model(admin):
    from arch import importer

    data, sha = importer.load(Path(settings.BASE_DIR) / "data" / "model.json")
    importer.apply(data, actor=admin, file_sha256=sha)


@pytest.fixture
def rulebook(model, admin):
    from rules import importer, services

    data, sha = importer.load(Path(settings.BASE_DIR) / "data" / "rules" / "2026-v7.json")
    draft = importer.import_rules(admin, data, file_sha256=sha).version
    services.activate_version(admin, draft.pk, "The season starts")
    return draft
