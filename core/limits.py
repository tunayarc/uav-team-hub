"""What is refused before its body is read: a request without the visitor's address, one that
is too large, and too many writes by one person (docs/plans/milestone-7.md).

The numbers are in the settings: MAX_REQUEST_BYTES, and "write" and "upload" in
ACCOUNT_RATE_LIMITS, counted by the limiter allauth brings.
"""

import logging

from allauth.core import ratelimit
from django.conf import settings

from . import errors
from .address import client_ip

logger = logging.getLogger(__name__)

READING = ("GET", "HEAD", "OPTIONS", "TRACE")
# A log entry's form is always sent as one that may hold files. Only a body larger than any
# text counts as an upload.
UPLOAD_BYTES = 100 * 1024
# Nobody uploads before signing in, so a stranger cannot fill the disk with half-read files.
ANONYMOUS_BYTES = 1024 * 1024


def _size(request) -> int:
    try:
        return int(request.META.get("CONTENT_LENGTH") or 0)
    except ValueError:
        return 0  # Django reads no body then either


class RequestGuard:
    """First in line: the web server is set up right, and the request is not too large."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if settings.CLIENT_IP_HEADER and client_ip(request) is None:
            logger.error(
                "The header %s is missing or does not hold exactly one address. The web server "
                "must set it to the visitor's address, over any value the visitor sent.",
                settings.CLIENT_IP_HEADER,
            )
            return errors.not_set_up(request)
        if _size(request) > settings.MAX_REQUEST_BYTES:
            return errors.too_large(request)
        return self.get_response(request)


class WriteLimits:
    """After the sign-in, before the form is read (Django's CSRF check reads it)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method in READING:
            return self.get_response(request)
        size = _size(request)
        if not request.user.is_authenticated:
            if size > ANONYMOUS_BYTES:
                return errors.too_large(request)
            return self.get_response(request)  # sign-in and sign-up have limits of their own
        if size > UPLOAD_BYTES and not ratelimit.consume(request, action="upload"):
            return errors.too_fast(request)
        if not ratelimit.consume(request, action="write"):
            return errors.too_fast(request)
        return self.get_response(request)
