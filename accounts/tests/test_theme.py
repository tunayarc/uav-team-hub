"""The light/dark choice: saved on the account, not audited (D31)."""

import pytest
from django.urls import reverse

from accounts.services import set_theme
from audit.models import AuditEvent

URL = reverse("set-theme")


@pytest.mark.parametrize("theme", ["light", "dark", "system"])
def test_saving_a_theme_returns_to_the_page(viewer_client, viewer, theme):
    response = viewer_client.post(URL, {"theme": theme, "next": "/team/"})

    assert response["Location"] == "/team/"
    viewer.refresh_from_db()
    assert viewer.theme == theme
    assert not AuditEvent.objects.exists()  # a display preference, not a team change


def test_unknown_theme_changes_nothing(viewer_client, viewer):
    viewer_client.post(URL, {"theme": "neon", "next": "/team/"})

    viewer.refresh_from_db()
    assert viewer.theme == "system"


def test_unsafe_next_goes_home(viewer_client):
    response = viewer_client.post(URL, {"theme": "dark", "next": "https://evil.example/"})

    assert response["Location"] == reverse("architecture")


def test_theme_needs_post(viewer_client):
    assert viewer_client.get(URL).status_code == 405


def test_anonymous_is_sent_to_sign_in(client, db):
    response = client.post(URL, {"theme": "dark"})

    assert response.status_code == 302
    assert response["Location"].startswith(reverse("account_login"))


def test_pending_user_cannot_save_a_theme(client, pending):
    client.force_login(pending)  # the approval check ends the session at once

    client.post(URL, {"theme": "dark"})

    pending.refresh_from_db()
    assert pending.theme == "system"


def test_service_refuses_unknown_value(viewer):
    from django.core.exceptions import ValidationError

    with pytest.raises(ValidationError):
        set_theme(viewer, "sepia")
