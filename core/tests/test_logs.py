"""The production log: where it failed and what kind of error, never what somebody typed."""

import io
import logging

import pytest
from django.db import IntegrityError

from core.logs import PrivateFormatter, clean

SECRET = "Ayşe typed this"


@pytest.fixture
def log():
    stream = io.StringIO()
    handler = logging.StreamHandler(stream)
    handler.setFormatter(PrivateFormatter("{levelname} {name}: {message}", style="{"))
    logger = logging.getLogger("test.private")
    logger.propagate = False
    logger.addHandler(handler)
    yield logger, stream.getvalue
    logger.removeHandler(handler)


def _database_error():
    class Diag:
        constraint_name = "accounts_user_email_key"

    class UniqueViolation(Exception):
        sqlstate = "23505"
        diag = Diag()

    raise UniqueViolation(f"DETAIL: Key (email)=(ayse@metu.edu.tr) already exists. {SECRET}")


def test_an_error_keeps_its_place_and_loses_its_text(log):
    logger, text = log
    try:
        try:
            _database_error()
        except Exception as error:
            raise IntegrityError(str(error)) from error
    except IntegrityError:
        logger.exception("Internal Server Error: %s", "/log/new/")
    out = text()
    assert "ERROR test.private: Internal Server Error: /log/new/" in out
    assert "_database_error" in out and "test_logs.py" in out
    assert "UniqueViolation (SQLSTATE 23505, accounts_user_email_key)" in out
    assert "django.db.utils.IntegrityError (text left out)" in out
    assert SECRET not in out and "metu.edu.tr" not in out


def test_an_error_during_another_error_is_shown_once_each(log):
    logger, text = log
    try:
        try:
            raise ValueError(SECRET)
        except ValueError:
            raise OSError(28, "No space left on device", f"/media/{SECRET}")  # noqa: B904
    except OSError:
        logger.exception("failed")
    out = text()
    assert out.index("ValueError (text left out)") < out.index("OSError (No space left on device)")
    assert SECRET not in out


def test_another_handlers_text_is_not_reused(log):
    logger, text = log
    try:
        raise ValueError(SECRET)
    except ValueError as error:
        record = logger.makeRecord(
            "x", logging.ERROR, __file__, 1, "failed", (), (type(error), error, error.__traceback__)
        )
    logging.Formatter().format(record)  # writes the full text into the record
    assert SECRET in record.exc_text
    logger.handle(record)
    assert SECRET not in text()


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("Refused: Ayşe <ayse.y@metu.edu.tr>, x", "Refused: Ayşe <[e-mail]>, x"),
        (
            "Not Found: /accounts/password/reset/key/3-c9x1-0a2b/",
            "Not Found: /accounts/password/reset/key/[key]/",
        ),
        ("/accounts/confirm-email/MQ:1tX:abc_-/", "/accounts/confirm-email/[key]/"),
        ("Not Found: /inventory/12/", "Not Found: /inventory/12/"),
    ],
)
def test_addresses_and_link_keys_are_masked(line, expected):
    assert clean(line) == expected
