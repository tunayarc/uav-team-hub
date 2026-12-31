"""The Content-Security-Policy: on every answer, and no page needs more than it allows."""

import re
from unittest.mock import patch

import pytest
from django.conf import settings
from django.test import Client

from accounts.models import Role
from core.csp import EARLY_SCRIPT, HEADER, POLICY, source_hash

INLINE = re.compile(r"<script(?![^>]*\bsrc=)[^>]*>(.*?)</script>", re.S)
HANDLER = re.compile(r"""<[^>]+\son[a-z]+=["']""", re.I)


def _templates():
    folders = [settings.BASE_DIR / "templates", *settings.BASE_DIR.glob("*/templates")]
    return [p for folder in folders for p in folder.rglob("*.html")]


def test_the_page_has_exactly_the_allowed_script(client, db):
    html = client.get("/accounts/login/").content.decode()
    assert INLINE.findall(html) == [EARLY_SCRIPT]
    assert source_hash(EARLY_SCRIPT) in POLICY


def test_no_template_holds_another_script_or_style():
    assert len(_templates()) > 50
    for path in _templates():
        html = path.read_text("utf-8")
        scripts = [s for s in INLINE.findall(html) if s != EARLY_SCRIPT]
        data = re.findall(r'type="application/json"', html)
        assert len(scripts) <= len(data), path
        assert "<style" not in html and not HANDLER.search(html), path


@pytest.mark.parametrize(
    "path", ["/accounts/login/", "/", "/no-such-page/", "/robots.txt", "/activity/"]
)
def test_every_answer_has_it(client, db, path):
    assert client.get(path).headers[HEADER] == POLICY


def test_a_failure_has_it_too(db):
    with patch("allauth.account.views.LoginView.dispatch", side_effect=RuntimeError):
        response = Client(raise_request_exception=False).get("/accounts/login/")
    assert response.status_code == 500 and response.headers[HEADER] == POLICY


def test_the_django_admin_has_no_inline_script(client, make_user):
    user = make_user(Role.ADMIN, is_staff=True, is_superuser=True)
    client.force_login(user)
    for path in ("", "accounts/user/", f"accounts/user/{user.pk}/change/", "audit/auditevent/"):
        response = client.get(f"/{settings.ADMIN_URL}{path}")
        html = response.content.decode()
        assert response.status_code == 200 and response.headers[HEADER] == POLICY
        assert [s for s in INLINE.findall(html) if s.strip()] == [], path
        assert "<style" not in html and not HANDLER.search(html), path


def test_a_developers_error_page_can_be_read(client, db, settings):
    settings.DEBUG = True
    assert HEADER not in client.get("/no-such-page/").headers
