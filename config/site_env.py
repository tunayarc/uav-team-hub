"""Where this copy of the site runs, SITE_ENV (D95), and what each place must have set.

Everything here is checked while the settings load, so before every command. A message
names the setting and what to do; it never shows a secret value.
"""

import ipaddress
import re
from pathlib import Path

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
FROM_FILE = (
    "SITE_ENV=production does not count in the file .env, which a server never reads. Set it, "
    "and every other setting, in the environment of the process (.env.example lists them)."
)
# Django's own measure for a secret key (security.W009).
SECRET_KEY_LENGTH = 50
SECRET_KEY_LETTERS = 5
HEADER_NAME = re.compile(r"[A-Za-z][A-Za-z0-9-]*")
NO_REAL_MAIL = ("console", "dummy", "filebased", "locmem")


def _address(host: str):
    try:
        return ipaddress.ip_address(host.strip("[]"))
    except ValueError:
        return None  # a name, a pattern such as ".example.org", or "*"


def _is_private(host: str) -> bool:
    if host.lower() == "localhost":
        return True
    address = _address(host)
    return address is not None and any(
        address in network for network in PRIVATE if network.version == address.version
    )


def check(site_env: str, allowed_hosts: list[str], *, from_process: bool = True) -> str:
    """The checked SITE_ENV, or an error that says what to change."""
    if not site_env:
        raise ImproperlyConfigured(MISSING)
    if site_env == PRODUCTION:
        if not from_process:
            raise ImproperlyConfigured(FROM_FILE)
        return site_env  # check_production looks at the rest, once the settings are read
    if site_env != LOCAL:
        raise ImproperlyConfigured(f"SITE_ENV is {site_env!r}. It must be local or production.")
    for host in allowed_hosts:
        if not _is_private(host):
            raise ImproperlyConfigured(
                f"With SITE_ENV=local the site answers only to this computer and to private "
                f"network addresses. Remove {host!r} from ALLOWED_HOSTS."
            )
    return site_env


# --- production ------------------------------------------------------------------------------


def _inside(path, folder) -> bool:
    path, folder = Path(path).resolve(), Path(folder).resolve()
    return path == folder or folder in path.parents


def _hosts(hosts: list[str]) -> str | None:
    if not hosts:
        return "ALLOWED_HOSTS is empty. Set it to the site's name, e.g. uav.example.org"
    for host in hosts:
        if "*" in host or host.startswith(".") or "." not in host or _address(host):
            return (
                f"ALLOWED_HOSTS has {host!r}. Give the site's full name, e.g. uav.example.org: "
                "no pattern, no IP address, no localhost."
            )
    return None


def _secret_key(key: str) -> str | None:
    if (
        len(key) < SECRET_KEY_LENGTH
        or len(set(key)) < SECRET_KEY_LETTERS
        or key.startswith(("change-me", "django-insecure-"))
    ):
        return (
            f"SECRET_KEY is an example or too short. Create one on the server, at least "
            f"{SECRET_KEY_LENGTH} characters long (.env.example has the command)."
        )
    return None


def _folders(values: dict, given: set[str]) -> str | None:
    for name in ("VAR_DIR", "BACKUP_DIR"):
        if name not in given:
            return f"{name} is not set. In production it has no default (.env.example)."
    for name in ("VAR_DIR", "MEDIA_ROOT", "STATIC_ROOT", "BACKUP_DIR"):
        if not Path(values[name]).is_absolute():
            return f"{name} must be a full path."
        if _inside(values[name], values["BASE_DIR"]):
            return f"{name} is inside the code folder. Choose a folder outside it."
    for name in ("VAR_DIR", "MEDIA_ROOT", "STATIC_ROOT"):
        if _inside(values["BACKUP_DIR"], values[name]):
            return (
                f"BACKUP_DIR is inside {name}, which the site can write to. Choose a folder "
                "that belongs to the backup's own user."
            )
    return None


def _mail(values: dict) -> str | None:
    backend = values["EMAIL_BACKEND"]
    if any(f".{name}." in backend for name in NO_REAL_MAIL):
        return (
            "EMAIL_BACKEND does not send mail. Without mail nobody can confirm an address or "
            "reset a password. Leave it out and set EMAIL_HOST."
        )
    if not backend.endswith(".smtp.EmailBackend"):
        return None  # another way to send: its own settings, its own checks
    host = values["EMAIL_HOST"]
    if not host:
        return "EMAIL_HOST is not set: the server that sends the site's mail."
    if values["EMAIL_USE_TLS"] and values["EMAIL_USE_SSL"]:
        return "Set EMAIL_USE_TLS (port 587) or EMAIL_USE_SSL (port 465), not both."
    address = _address(host)
    this_machine = host == "localhost" or (address is not None and address.is_loopback)
    if not (values["EMAIL_USE_TLS"] or values["EMAIL_USE_SSL"] or this_machine):
        return "Mail would leave this machine unencrypted. Set EMAIL_USE_TLS=True."
    return None


def production_problem(values: dict, given: set[str]) -> str | None:
    """The first unsafe setting, as a sentence. `given`: the names somebody really set."""
    if values["DEBUG"]:
        return "DEBUG is on. It shows code and data to every visitor. Set DEBUG=False."
    if values["DATABASES"]["default"]["ENGINE"] != "django.db.backends.postgresql":
        return (
            "DATABASE_URL must name a PostgreSQL database, e.g. "
            "postgres://uavhub:password@localhost:5432/uavhub"
        )
    if problem := _folders(values, given):
        return problem
    if values["COMMANDS_ONLY"]:
        return None  # the rest is about answering people, which the web process alone does
    if problem := (
        _secret_key(values["SECRET_KEY"]) or _hosts(values["ALLOWED_HOSTS"]) or _mail(values)
    ):
        return problem
    if not HEADER_NAME.fullmatch(values["CLIENT_IP_HEADER"]):
        return (
            "CLIENT_IP_HEADER is not set: the name of the header in which the web server passes "
            "on the visitor's address, e.g. X-Real-IP."
        )
    sender = values["DEFAULT_FROM_EMAIL"]
    if "@" not in sender or "@localhost" in sender:
        return "DEFAULT_FROM_EMAIL is not set: the sender of the site's mail, on your domain."
    return None


def check_production(values: dict, given: set[str]) -> None:
    if problem := production_problem(values, given):
        raise ImproperlyConfigured(f"The site does not start. {problem}")
