"""The visitor's address: one function for the audit trail and for the sign-in limits.

Behind a web server every connection comes from that web server. It writes the visitor's
address into the header CLIENT_IP_HEADER, over whatever the visitor sent. Without that
setting (on a laptop) no header is trusted (D9).
"""

import ipaddress

from django.conf import settings


def client_ip(request) -> str | None:
    """The address, or None when it is missing or not exactly one."""
    if request is None:
        return None
    if name := settings.CLIENT_IP_HEADER:
        value = request.headers.get(name, "")
    else:
        value = request.META.get("REMOTE_ADDR", "")
    try:
        return str(ipaddress.ip_address(value.strip()))
    except ValueError:
        return None
