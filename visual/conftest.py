"""Visual snapshot tests: every page at 390 and 1440 px, light and dark (Playwright).

They run in their own pytest session (`pytest visual`), not in the plain
`pytest` run: the clock is frozen for the whole session, before the test
database is created, so even the events the calendar seed migration writes
have a fixed time and every screenshot is the same on any day.

Pages are rendered by Django's test client inside the test transaction and
handed to Chromium through request interception, so no server or second
database is needed.
"""

import os
from datetime import UTC, datetime

import pytest

# Playwright's sync API runs an event loop in this thread; the ORM calls made
# from its request handler are still plain synchronous calls.
os.environ.setdefault("DJANGO_ALLOW_ASYNC_UNSAFE", "true")

SEEDED_AT = datetime(2026, 11, 20, 7, 0, tzinfo=UTC)  # the seed migration "runs" here
NOW = datetime(2026, 12, 5, 18, 33, tzinfo=UTC)  # Saturday, 20:33 in Cyprus


class Clock:
    def __init__(self, at: datetime) -> None:
        self.at = at

    def now(self) -> datetime:
        return self.at


@pytest.fixture(scope="session")
def clock():
    """django.utils.timezone.now, frozen; tests move it with `clock.at = ...`."""
    from django.utils import timezone

    frozen = Clock(SEEDED_AT)
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(timezone, "now", frozen.now)
        yield frozen


@pytest.fixture(scope="session")
def django_db_setup(clock, django_db_setup):
    """The test database, created (and seeded) with the clock already frozen."""
    yield
