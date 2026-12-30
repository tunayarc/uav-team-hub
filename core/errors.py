"""The error pages (DESIGN.md §6). They read nothing from the database, so they also work
when the database is what failed: no request reaches the template, hence no navigation."""

from dataclasses import dataclass

from django.shortcuts import render


@dataclass(frozen=True)
class ErrorPage:
    status: int
    title: str
    text: str  # what happened, and what to do now


BAD_REQUEST = ErrorPage(
    400,
    "The site could not read that request",
    "Go back, reload the page and try again.",
)
FORBIDDEN = ErrorPage(
    403,
    "Your role does not allow this",
    "If you need it for your work, ask a team admin.",
)
FORM_EXPIRED = ErrorPage(
    403,
    "This form is out of date",
    "Nothing was saved. This happens when you signed in or out in another tab. Go back, copy "
    "what you typed, reload the page and send it again.",
)
NOT_FOUND = ErrorPage(
    404,
    "There is nothing at this address",
    "The link may be wrong, or what it showed was deleted.",
)
TOO_MANY = ErrorPage(
    429,
    "Too many tries",
    "Wait five minutes, then try again.",
)
SERVER_ERROR = ErrorPage(
    500,
    "The site made a mistake",
    "Your last change may not be saved: check it before you enter it again. If this keeps "
    "happening, tell a team admin what you did and at what time.",
)


def _page(page: ErrorPage):
    # None instead of the request: context processors would ask the database.
    return render(None, "error.html", {"error": page}, status=page.status)


def bad_request(request, exception=None):
    return _page(BAD_REQUEST)


def forbidden(request, exception=None):
    return _page(FORBIDDEN)


def form_expired(request, reason=""):
    return _page(FORM_EXPIRED)


def not_found(request, exception=None):
    return _page(NOT_FOUND)


def too_many(request):
    return _page(TOO_MANY)


def server_error(request):
    return _page(SERVER_ERROR)
