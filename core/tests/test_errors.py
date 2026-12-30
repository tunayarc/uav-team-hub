"""The error pages: the right status, plain words, and not one database query."""

from unittest.mock import patch

import pytest
from allauth.core.internal.ratelimit import respond_429
from django.core.exceptions import SuspiciousOperation
from django.test import Client

from accounts.models import Role
from core import errors

LOGIN = "/accounts/login/"


def test_an_unknown_address(member_client):
    response = member_client.get("/no-such-page/")
    assert response.status_code == 404
    assert "There is nothing at this address" in response.content.decode()


def test_a_page_for_admins_only(member_client):
    response = member_client.get("/rules/versions/999999/activate/")
    assert response.status_code == 403
    assert "Your role does not allow this" in response.content.decode()


def test_an_outdated_form(db):
    response = Client(enforce_csrf_checks=True).post(LOGIN)
    assert response.status_code == 403
    assert "This form is out of date" in response.content.decode()


@pytest.mark.parametrize(
    ("error", "status", "title"),
    [
        (RuntimeError("secret detail"), 500, errors.SERVER_ERROR.title),
        (SuspiciousOperation("secret detail"), 400, errors.BAD_REQUEST.title),
    ],
)
def test_a_failure_says_nothing_about_itself(db, error, status, title):
    with patch("allauth.account.views.LoginView.dispatch", side_effect=error):
        response = Client(raise_request_exception=False).get(LOGIN)
    html = response.content.decode()
    assert response.status_code == status and title in html
    assert "secret detail" not in html and "Traceback" not in html


def test_too_many_tries_uses_our_page(rf):
    request = rf.post(LOGIN)
    request.allauth = None
    response = respond_429(request)
    assert response.status_code == 429 and errors.TOO_MANY.title in response.content.decode()


def test_no_error_page_asks_the_database(rf, make_user, django_assert_num_queries):
    request = rf.get("/")
    request.user = make_user(Role.ADMIN)
    with django_assert_num_queries(0):
        for view in (errors.bad_request, errors.forbidden, errors.not_found, errors.form_expired):
            assert b"</html>" in view(request).content
        for view in (errors.too_many, errors.server_error):
            assert b"</html>" in view(request).content
