"""SITE_ENV: the site starts only where somebody said it may (D95)."""

import os
import subprocess
import sys

import pytest
from django.conf import settings
from django.core.exceptions import ImproperlyConfigured

from config.site_env import check


@pytest.mark.parametrize(
    "host",
    ["localhost", "127.0.0.1", "[::1]", "192.168.137.1", "10.1.2.3", "172.20.10.2", "fe80::1"],
)
def test_local_accepts_this_computer_and_private_networks(host):
    assert check("local", [host]) == "local"


@pytest.mark.parametrize(
    "host",
    ["*", "0.0.0.0", "8.8.8.8", "172.32.0.1", "hub.example.org", ".example.org", "[2a00::1]", ""],
)
def test_local_refuses_any_other_host(host):
    with pytest.raises(ImproperlyConfigured, match="ALLOWED_HOSTS"):
        check("local", ["localhost", host])


@pytest.mark.parametrize(
    ("value", "message"),
    [("", "SITE_ENV=local"), ("production", "Milestone 7b"), ("Local", "must be local")],
)
def test_other_values_stop_the_site(value, message):
    with pytest.raises(ImproperlyConfigured, match=message):
        check(value, ["localhost"])


def test_every_command_stops_without_it():
    env = os.environ | {"SITE_ENV": "", "DJANGO_SETTINGS_MODULE": "config.settings"}
    done = subprocess.run(
        [sys.executable, "manage.py", "check"],
        cwd=settings.BASE_DIR,
        env=env,
        capture_output=True,
        encoding="utf-8",
    )
    assert done.returncode != 0
    assert "add this line to the file .env: SITE_ENV=local" in done.stderr
