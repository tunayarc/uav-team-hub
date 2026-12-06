import pytest
from django.db import transaction
from django.urls import reverse

from audit.actions import Action
from audit.services import record


def _url(user):
    return reverse("person", args=[user.pk])


def test_viewer_sees_person_with_email_and_history(viewer_client, admin_user, member, rf):
    with transaction.atomic():
        record(
            actor=admin_user,
            action=Action.USER_APPROVE,
            target=member,
            request=rf.get("/", REMOTE_ADDR="10.9.8.7"),
        )
        record(actor=member, action=Action.USER_SIGNUP, target=admin_user)

    response = viewer_client.get(_url(member))

    html = response.content.decode()
    assert response.status_code == 200
    assert member.email in html
    assert member.credit in html
    items = [item for day in response.context["days"] for item in day.items]
    assert [i.newest.action for i in items] == ["user.signup", "user.approve"]
    assert "10.9.8.7" not in html  # IP stays admin-only
    # Days sit under the "History" section heading: one level down, not beside it.
    assert '<h2 class="sect">History' in html
    assert '<h3 class="tl-h"' in html and '<h2 class="tl-h"' not in html


def test_unknown_person_is_404(viewer_client):
    assert viewer_client.get(reverse("person", args=[999999])).status_code == 404


def test_anonymous_and_pending_are_sent_to_sign_in(client, pending, member):
    assert client.get(_url(member)).status_code == 302
    client.force_login(pending)
    assert client.get(_url(member)).status_code == 302


@pytest.mark.parametrize("is_admin", [True, False])
def test_manage_link_only_for_admins(client, admin_user, viewer, member, is_admin):
    client.force_login(admin_user if is_admin else viewer)

    html = client.get(_url(member)).content.decode()

    assert (f"{reverse('team')}#user-{member.pk}" in html) is is_admin


def test_team_and_header_link_names_to_person_pages(admin_client_app, admin_user, member):
    html = admin_client_app.get(reverse("team")).content.decode()

    assert f'href="{_url(member)}"' in html
    assert f'href="{_url(admin_user)}"' in html  # header credit


def test_progress_block_hidden_until_there_is_data(viewer_client):
    assert "steps done" not in viewer_client.get(reverse("architecture")).content.decode()
