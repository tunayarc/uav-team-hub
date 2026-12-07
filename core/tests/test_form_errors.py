"""A form that fails shows its error inside that form, on the page where the redirect
lands, and the field is marked for screen readers (D55, WCAG 3.3.1)."""

import json
import re
from pathlib import Path

import pytest
from django.conf import settings
from django.contrib import messages
from django.test import RequestFactory
from django.urls import reverse

from accounts.models import Role
from arch.models import Edge, Node
from core.formerrors import flash_form_error
from deadlines.models import Deadline
from progress.models import Item

MODEL_FILE = Path(settings.BASE_DIR) / "data" / "model.json"


@pytest.fixture
def imported(db):
    from arch.importer import apply

    apply(json.loads(MODEL_FILE.read_text(encoding="utf-8")), file_sha256="test")


@pytest.fixture
def ticked(imported, member):
    """A step ticked by the member, so there is something to untick."""
    from progress import services

    item = Item.objects.live().filter(checked_at__isnull=True).first()
    services.tick(member, item.pk)
    return item


def follow(client, response):
    assert response.status_code == 302
    return client.get(response["Location"])


def banner(html: str) -> str:
    match = re.search(r'<ul class="msgs".*?</ul>', html, re.S)
    return match.group(0) if match else ""


def assert_error_in_form(html, key, text):
    """The error is in its own paragraph, the banner is empty, the field is marked."""
    assert f'<p class="ferr" id="err-{key}" role="alert">{text}' in html
    assert text not in banner(html)
    assert f'aria-describedby="err-{key}"' in html
    assert 'aria-invalid="true"' in html


# --- the rail ---------------------------------------------------------------


def test_untick_without_a_reason_shows_inside_the_untick_form(member_client, ticked):
    item = ticked

    response = member_client.post(reverse("progress-untick", args=[item.pk]), {"reason": " "})

    assert response["Location"].endswith(f"#item-{item.pk}")
    html = follow(member_client, response).content.decode()
    assert_error_in_form(html, f"untick-{item.pk}", "Say why this step is not done after all.")
    assert re.search(r'<details class="manage" open>\s*<summary>Untick', html)


def test_delete_without_a_reason_shows_inside_the_delete_form(
    member_client, member, imported, new_events
):
    phase = Item.objects.live().first().phase
    member_client.post(reverse("progress-add"), {"phase": phase.pk, "text": "Bench test"})
    item = Item.objects.get(text="Bench test")

    response = member_client.post(reverse("progress-delete", args=[item.pk]), {"reason": ""})

    html = follow(member_client, response).content.decode()
    assert_error_in_form(html, f"delete-{item.pk}", "Say why this step is being deleted.")


def test_add_step_error_shows_inside_the_add_form(member_client, imported):
    response = member_client.post(reverse("progress-add"), {"phase": "", "text": ""})

    assert response["Location"].endswith("#add-step")
    html = follow(member_client, response).content.decode()
    assert_error_in_form(html, "add-step", "Choose a phase and write the step")
    assert re.search(r'id="add-step" open', html)


def test_the_error_is_shown_once(member_client, ticked):
    item = ticked
    response = member_client.post(reverse("progress-untick", args=[item.pk]), {"reason": ""})
    follow(member_client, response)

    again = member_client.get(reverse("architecture")).content.decode()

    assert "Say why this step is not done" not in again


# --- the owner forms --------------------------------------------------------


def test_owner_error_shows_inside_the_owner_form(member_client, imported):
    node = Node.objects.live().filter(layer__key="la").first()

    response = member_client.post(
        reverse("architecture-node-owner", args=[node.key]), {"subteam": "bogus", "person": ""}
    )

    html = follow(member_client, response).content.decode()
    assert '<p class="ferr" id="err-owner-node" role="alert">' in html
    assert "Choose a subteam" not in banner(html)


def test_interface_owner_error_shows_inside_that_interface_row(member_client, imported):
    edge = Edge.objects.live().filter(layer__key="pa").first()

    response = member_client.post(
        reverse("architecture-edge-owner", args=[edge.pk]), {"subteam": "bogus", "person": ""}
    )

    html = follow(member_client, response).content.decode()
    assert f'id="err-owner-edge-{edge.pk}"' in html


# --- Team -------------------------------------------------------------------


def test_team_role_change_without_a_reason_shows_inside_that_person(admin_client_app, make_user):
    person = make_user(Role.MEMBER)

    response = admin_client_app.post(
        reverse("team-role", args=[person.pk]), {"role": Role.ADMIN, "reason": ""}
    )

    assert response["Location"].endswith(f"#user-{person.pk}")
    html = follow(admin_client_app, response).content.decode()
    assert f'id="err-user-{person.pk}.role"' in html
    assert re.search(r'<ul class="msgs"', html) is None or "required" not in banner(html)


def test_team_deactivate_error_is_inside_the_form(admin_client_app, make_user):
    person = make_user(Role.MEMBER)

    response = admin_client_app.post(reverse("team-deactivate", args=[person.pk]), {"reason": ""})

    html = follow(admin_client_app, response).content.decode()
    assert f'id="err-user-{person.pk}.deactivate"' in html
    assert re.search(r'<details class="manage" open>\s*<summary>Manage', html)


# --- Calendar ---------------------------------------------------------------


def test_calendar_delete_without_a_reason_shows_inside_the_delete_form(admin_client_app, db):
    date = Deadline.objects.live().first()

    response = admin_client_app.post(reverse("calendar-delete", args=[date.pk]), {"reason": ""})

    assert response["Location"].endswith(f"#date-{date.pk}")
    html = follow(admin_client_app, response).content.decode()
    assert f'id="err-date-{date.pk}.delete"' in html


def test_calendar_edit_with_a_bad_range_reopens_that_row_with_the_field_marked(
    admin_client_app, db
):
    date = Deadline.objects.live().first()

    response = admin_client_app.post(
        reverse("calendar-edit", args=[date.pk]),
        {
            "name": date.name,
            "start_date": "2027-05-10",
            "end_date": "2027-05-01",
            "kind": date.kind,
            "status": date.status,
            "order": date.order,
        },
    )

    assert response.status_code == 400
    html = response.content.decode()
    assert 'aria-invalid="true"' in html


# --- the mechanism ----------------------------------------------------------


@pytest.mark.parametrize("key", ["", "A b", "x" * 41, "a/b", "a#b", "UP"])
def test_a_forged_key_is_refused(key):
    request = RequestFactory().get("/")
    request.session = {}
    request._messages = messages.storage.default_storage(request)

    with pytest.raises(ValueError):
        flash_form_error(request, key, "text")


def test_error_text_is_escaped(member_client, ticked, monkeypatch):
    from django.core.exceptions import ValidationError

    from progress import services

    def refuse(*args, **kwargs):
        raise ValidationError("<img src=x onerror=alert(1)>")

    monkeypatch.setattr(services, "untick", refuse)
    item = ticked

    response = member_client.post(reverse("progress-untick", args=[item.pk]), {"reason": "because"})

    html = follow(member_client, response).content.decode()
    assert "<img src=x onerror" not in html
    assert "&lt;img src=x onerror=alert(1)&gt;" in html
