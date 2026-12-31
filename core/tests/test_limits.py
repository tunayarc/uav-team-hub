"""Refused before the body is read: no address, too large, too many writes in a minute."""

import logging

import pytest
from allauth.account.adapter import get_adapter
from allauth.account.models import EmailAddress
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.test import Client

from accounts.models import User
from audit.actions import Action
from audit.models import AuditEvent
from audit.services import record
from core import errors
from core.address import client_ip
from logbook.models import LogEntry

LOGIN = "/accounts/login/"
NEW = "/log/new/"
WRITES, UPLOADS = 60, 10


@pytest.fixture
def server(settings):
    settings.CLIENT_IP_HEADER = "X-Real-IP"


def _title(response) -> str:
    return response.content.decode().split("<h1>")[1].split("</h1>")[0]


# --- the address ----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("203.0.113.9", "203.0.113.9"),
        (" 2a00:0:0::1 ", "2a00::1"),
        ("", None),
        ("unknown", None),
        ("203.0.113.9, 10.0.0.1", None),  # a list: which one is true?
        ("203.0.113.9:4711", None),
    ],
)
def test_one_address_from_the_header(server, rf, value, expected):
    request = rf.get("/", REMOTE_ADDR="127.0.0.1", HTTP_X_REAL_IP=value)
    assert client_ip(request) == expected


def test_other_headers_change_nothing(server, rf):
    request = rf.get(
        "/",
        REMOTE_ADDR="127.0.0.1",
        HTTP_X_REAL_IP="203.0.113.9",
        HTTP_X_FORWARDED_FOR="1.2.3.4",
        HTTP_FORWARDED="for=1.2.3.4",
        HTTP_CF_CONNECTING_IP="1.2.3.4",
    )
    assert client_ip(request) == get_adapter().get_client_ip(request) == "203.0.113.9"


def test_the_audit_trail_and_the_limits_agree(server, rf, member):
    request = rf.post("/", REMOTE_ADDR="127.0.0.1", HTTP_X_REAL_IP="203.0.113.9")
    event = record(actor=member, action=Action.USER_SIGNUP, target=member, request=request)
    assert AuditEvent.objects.get(pk=event.pk).ip == "203.0.113.9"
    with pytest.raises(PermissionDenied):
        get_adapter().get_client_ip(rf.post("/", REMOTE_ADDR="127.0.0.1"))


@pytest.mark.parametrize("header", [{}, {"X-Real-IP": "1.2.3.4, 5.6.7.8"}])
def test_without_the_header_nothing_is_answered(server, db, caplog, header):
    with caplog.at_level(logging.ERROR, "core.limits"):
        response = Client(headers=header).get(LOGIN)
    assert response.status_code == 500 and _title(response) == errors.NOT_SET_UP.title
    assert "X-Real-IP is missing" in caplog.text and "1.2.3.4" not in caplog.text


def test_failed_sign_ins_are_counted_per_real_address(server, make_user):
    make_user(email="ayse@metu.edu.tr")
    wrong = {"password": "wrong-password-1"}

    def sign_in(n, ip, **headers):
        data = wrong | {"login": f"nobody{n}@metu.edu.tr"}
        return Client(headers={"X-Real-IP": ip, **headers}).post(LOGIN, data)

    for n in range(10):
        sign_in(n, "203.0.113.9", **{"X-Forwarded-For": f"1.2.3.{n}"})
    good = {"login": "ayse@metu.edu.tr", "password": "correct-horse-battery-9"}
    blocked = Client(headers={"X-Real-IP": "203.0.113.9"}).post(LOGIN, good)
    assert blocked.status_code != 302
    elsewhere = Client(headers={"X-Real-IP": "203.0.113.10"}).post(LOGIN, good)
    assert elsewhere.status_code == 302


# --- the size -------------------------------------------------------------------------------


class _NeverRead:
    """A body that fails the test as soon as somebody reads it."""

    def read(self, *args):
        pytest.fail("the body was read")

    readline = __iter__ = read


def _post(client, path, size, content_type="multipart/form-data; boundary=x"):
    return client.post(
        path,
        **{
            "wsgi.input": _NeverRead(),
            "CONTENT_LENGTH": str(size),
            "CONTENT_TYPE": content_type,
        },
    )


def test_a_request_too_large_is_not_read(member_client, settings, new_events):
    response = _post(member_client, NEW, settings.MAX_REQUEST_BYTES + 1)
    assert response.status_code == 413 and _title(response) == errors.TOO_LARGE.title
    assert new_events() == []


def test_a_stranger_cannot_upload(client, db):
    assert _post(client, NEW, 1024 * 1024 + 1).status_code == 413


# --- writes ---------------------------------------------------------------------------------


def _use_up(user, action, times):
    """Count `times` requests, without sending them."""
    from allauth.core import ratelimit
    from django.test import RequestFactory

    request = RequestFactory().post("/")
    request.user = user
    for _ in range(times):
        assert ratelimit.consume(request, action=action)


def _entry(n=0) -> dict:
    return {
        "date": "2026-12-01",
        "type": "decision",
        "title": f"Entry {n}",
        "text": "Text",
        **{f"{p}-{n}_FORMS": "0" for p in ("m", "i") for n in ("TOTAL", "INITIAL")},
    }


def test_the_61st_write_saves_nothing(member, make_user, client):
    client.force_login(member)
    _use_up(member, "write", WRITES - 1)
    before = LogEntry.objects.count()
    assert client.post(NEW, _entry(1)).status_code == 302  # the 60th
    count, events = LogEntry.objects.count(), AuditEvent.objects.count()
    assert count == before + 1
    response = client.post(NEW, _entry(2))
    assert response.status_code == 429 and _title(response) == errors.TOO_FAST.title
    assert (LogEntry.objects.count(), AuditEvent.objects.count()) == (count, events)
    assert client.get(NEW).status_code == 200  # reading goes on
    other = Client()
    other.force_login(make_user())
    assert other.post(NEW, _entry(3)).status_code != 429  # and so does everybody else


def test_the_11th_upload_is_not_read(member_client, member):
    _use_up(member, "upload", UPLOADS)
    assert _post(member_client, NEW, 5 * 1024 * 1024).status_code == 429
    assert member_client.post(NEW, _entry()).status_code != 429  # text still saves


def test_signing_in_does_not_need_a_free_write(client, make_user):
    user = make_user()
    assert EmailAddress.objects.filter(user=user, verified=True).exists()
    data = {"login": user.email, "password": "correct-horse-battery-9"}
    assert client.post(LOGIN, data).status_code == 302
    assert User.objects.get(pk=client.session["_auth_user_id"]) == user


def test_the_counters_have_room(db):
    assert cache._max_entries == 100_000
