"""Where this copy of the site runs: SITE_ENV (D95).

It has no default: a server where somebody forgot it must not start with the relaxed
settings of a laptop.
"""

import ipaddress

from django.core.exceptions import ImproperlyConfigured

LOCAL = "local"
PRODUCTION = "production"

# This computer and private networks: home, campus, a phone's or the laptop's own hotspot.
PRIVATE = [
    ipaddress.ip_network(n)
    for n in (
        "127.0.0.0/8",
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "::1/128",
        "fc00::/7",
        "fe80::/10",
    )
]

MISSING = (
    "SITE_ENV is not set, so the site does not start. "
    "On your own computer, add this line to the file .env: SITE_ENV=local"
)


def _is_private(host: str) -> bool:
    if host.lower() == "localhost":
        return True
    try:
        address = ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return False  # a name, a pattern such as ".example.org", or "*"
    return any(address in network for network in PRIVATE if network.version == address.version)


def check(site_env: str, allowed_hosts: list[str]) -> str:
    """The checked SITE_ENV, or an error that says what to change."""
    if not site_env:
        raise ImproperlyConfigured(MISSING)
    if site_env == PRODUCTION:
        raise ImproperlyConfigured(
            "SITE_ENV=production does not work yet: the settings for a server come with "
            "Milestone 7b (docs/plans/milestone-7.md)."
        )
    if site_env != LOCAL:
        raise ImproperlyConfigured(f"SITE_ENV is {site_env!r}. It must be local or production.")
    for host in allowed_hosts:
        if not _is_private(host):
            raise ImproperlyConfigured(
                f"With SITE_ENV=local the site answers only to this computer and to private "
                f"network addresses. Remove {host!r} from ALLOWED_HOSTS."
            )
    return site_env
