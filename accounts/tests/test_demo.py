"""The demo copy: no real account can sign in, and the real data is out of reach."""

import io

import pytest
from django.contrib.sessions.models import Session
from django.core.management import CommandError, call_command
from django.db import connection

from accounts.demo import ACCOUNTS, MARKER
from accounts.models import Role, User
from conftest import PASSWORD

pytestmark = pytest.mark.skipif(connection.vendor != "sqlite", reason="the demo is SQLite")
LOGIN = "/accounts/login/"


@pytest.fixture
def folder(tmp_path, settings, monkeypatch):
    (tmp_path / MARKER).touch()
    settings.MEDIA_ROOT = tmp_path / "site" / "media"
    monkeypatch.setitem(connection.settings_dict, "NAME", str(tmp_path / "site" / "db.sqlite3"))
    return tmp_path


def prepare(folder) -> dict[str, str]:
    out = io.StringIO()
    call_command("prepare_demo", str(folder), stdout=out)
    return dict(line.split() for line in out.getvalue().splitlines())


def signs_in(client, email, password) -> bool:
    client.post(LOGIN, {"login": email, "password": password})
    return "_auth_user_id" in client.session


def test_only_the_demo_accounts_can_sign_in(folder, admin_user, member, member_client, client):
    assert signs_in(client, member.email, PASSWORD)
    client.logout()

    logins = prepare(folder)

    assert not Session.objects.exists()
    assert member_client.get("/log/").status_code == 302  # its session is gone
    for user in (admin_user, member):
        assert not signs_in(client, user.email, PASSWORD)
        user.refresh_from_db()
        assert not user.has_usable_password() and user.is_active  # still shown on the pages
    assert list(logins) == [row[0] for row in ACCOUNTS]
    for email, password in logins.items():
        assert signs_in(client, email, password)
        client.logout()


def test_the_accounts_are_audited_and_differ_each_time(folder, new_events):
    logins = prepare(folder)
    events = [e for e in new_events() if e.action == "user.signup"]
    assert len(events) == len(set(logins.values())) == 4
    assert not any(password in str(e.after) for e in events for password in logins.values())
    assert User.objects.get(email="admin@demo.test").role == Role.ADMIN
    assert not User.objects.filter(email__endswith="demo.test", is_superuser=True).exists()


@pytest.mark.parametrize("wrong", ["marker", "database", "media"])
def test_anything_but_a_demo_copy_is_refused(
    folder, wrong, member, settings, monkeypatch, tmp_path_factory
):
    elsewhere = tmp_path_factory.mktemp("real")
    if wrong == "marker":
        (folder / MARKER).unlink()
    elif wrong == "database":
        monkeypatch.setitem(connection.settings_dict, "NAME", str(elsewhere / "db.sqlite3"))
    else:
        settings.MEDIA_ROOT = elsewhere
    before = User.objects.get(pk=member.pk).password
    with pytest.raises(CommandError):
        prepare(folder)
    assert User.objects.get(pk=member.pk).password == before
    assert not User.objects.filter(email__endswith="demo.test").exists()


def test_the_code_folder_is_refused_even_when_marked(folder, settings, member):
    settings.BASE_DIR = folder / "site"
    with pytest.raises(CommandError, match="code folder"):
        prepare(folder)
    assert User.objects.get(pk=member.pk).has_usable_password()
