"""Log lines without personal data, for production (docs/plans/milestone-7.md).

An error's own text can hold what somebody typed or a whole database row, and its traceback
the text again. So a traceback here has the places in the code and the kind of each error,
and only those details that are known to be harmless.
"""

import logging
import re
import traceback

EMAIL = re.compile(r"[^\s@<>\"'(),;:]+@[^\s@<>\"'(),;:]+")
# allauth puts the key of a reset or confirmation link into the path.
LINK_KEY = re.compile(r"(/accounts/(?:password/reset/key|confirm-email)/)[^/\s]+")


def clean(text: str) -> str:
    return EMAIL.sub("[e-mail]", LINK_KEY.sub(r"\1[key]", text))


def describe(error: BaseException) -> str:
    """The kind of the error, and what the system or the database says without quoting data."""
    kind = type(error)
    name = f"{kind.__module__}.{kind.__qualname__}".removeprefix("builtins.")
    details = []
    if isinstance(error, OSError) and error.strerror:
        details.append(error.strerror)  # "No space left on device"
    if state := getattr(error, "sqlstate", None):
        details.append(f"SQLSTATE {state}")
        if constraint := getattr(getattr(error, "diag", None), "constraint_name", None):
            details.append(constraint)
    return f"{name} ({', '.join(details)})" if details else f"{name} (text left out)"


def _chain(error: BaseException | None):
    """The error and the ones it came from, the first one first."""
    found = []
    while error is not None and error not in found:
        found.append(error)
        error = error.__cause__ or (None if error.__suppress_context__ else error.__context__)
    return reversed(found)


class PrivateFormatter(logging.Formatter):
    def formatException(self, exc_info):  # noqa: N802 (the name logging gives it)
        lines = []
        for error in _chain(exc_info[1]):
            lines += traceback.format_tb(error.__traceback__)
            lines.append(f"{describe(error)}\n")
        return "".join(lines).rstrip()

    def format(self, record):
        record.exc_text = None  # never another formatter's text, which has it all
        try:
            return clean(super().format(record))
        finally:
            record.exc_text = None
