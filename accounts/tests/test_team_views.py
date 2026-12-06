"""The Team page: who can reach it, and that each action works and is audited."""

import pytest
from django.contrib.messages import get_messages
from django.test import Client
from django.urls import reverse

from accounts.models import Role

ACTION_URLS = ["team-approve", "team-role", "team-subteam", "team-deactivate", "team-reactivate"]
EVERY_TEAM_URL = [("team", False), *[(name, True) for name in ACTION_URLS]]


def _url(name, takes_id, user_id):
    return reverse(name, args=[user_id]) if takes_id else reverse(name)


@pytest.mark.parametrize("name", ACTION_URLS)
@pytest.mark.parametrize("role", [Role.VIEWER, Role.MEMBER])
@pytest.mark.parametrize("method", ["get", "post"])
def test_non_admins_get_403_on_every_team_action(
    client, make_user, pending, name, role, method, new_events
):
    client.force_login(make_user(role))

    for user_id in (pending.pk, 999999):  # existing or not: same answer
        response = getattr(client, method)(reverse(name, args=[user_id]), {"reason": "x"})
        assert response.status_code == 403

    pending.refresh_from_db()
    assert pending.is_pending
    assert new_events() == []


@pytest.mark.parametrize("role", [Role.VIEWER, Role.MEMBER])
def test_non_admins_see_the_roster_read_only(client, make_user, pending, role):
    me = make_user(role, subteam="avionics")
    client.force_login(me)
    gone = make_user(active=False)

    response = client.get(reverse("team"))

    assert response.status_code == 200
    html = response.content.decode()
    assert me.full_name in html
    assert reverse("person", args=[me.pk]) in html
    assert pending.full_name not in html  # pending and deactivated: admins only
    assert gone.full_name not in html
    assert "<form" not in html.split('id="content"')[1].split("</main>")[0]


def test_admins_see_pending_and_manage_controls(admin_client_app, pending):
    html = admin_client_app.get(reverse("team")).content.decode()

    assert pending.full_name in html
    assert reverse("team-approve", args=[pending.pk]) in html


@pytest.mark.parametrize("name, takes_id", EVERY_TEAM_URL)
def test_anonymous_is_sent_to_sign_in(client, pending, name, takes_id):
    response = client.post(_url(name, takes_id, pending.pk))

    assert response.status_code == 302
    assert response["Location"].startswith(reverse("account_login"))


@pytest.mark.parametrize("name", ACTION_URLS)
def test_actions_refuse_get(admin_client_app, pending, name):
    response = admin_client_app.get(reverse(name, args=[pending.pk]))

    assert response.status_code == 405


def test_actions_need_csrf_token(admin_user, pending):
    client = Client(enforce_csrf_checks=True)
    client.force_login(admin_user)

    response = client.post(reverse("team-approve", args=[pending.pk]), {"role": "member"})

    assert response.status_code == 403
    pending.refresh_from_db()
    assert pending.is_pending


def test_team_page_lists_people_by_state(admin_client_app, pending, member, make_user):
    gone = make_user(active=False)

    response = admin_client_app.get(reverse("team"))

    groups = {key: members for key, _, members in response.context["groups"]}

    assert pending in groups["pending"]
    assert member in groups["active"]
    assert gone in groups["deactivated"]


def _messages(response):
    return [str(m) for m in get_messages(response.wsgi_request)]


def test_approve_from_team_page(admin_client_app, pending, new_events):
    response = admin_client_app.post(reverse("team-approve", args=[pending.pk]), {"role": "member"})

    assert response["Location"] == f"{reverse('team')}#user-{pending.pk}"  # lands on the card
    pending.refresh_from_db()
    assert pending.role == Role.MEMBER and pending.is_approved
    assert [e.action for e in new_events()] == ["user.approve"]


def test_approve_with_subteam_from_team_page(admin_client_app, pending, new_events):
    admin_client_app.post(
        reverse("team-approve", args=[pending.pk]), {"role": "member", "subteam": "software"}
    )

    pending.refresh_from_db()
    assert pending.is_approved and pending.subteam == "software"
    assert [e.action for e in new_events()] == ["user.approve", "user.subteam_change"]


def test_approve_without_the_subteam_field_keeps_the_subteam(
    admin_client_app, make_user, new_events
):
    waiting = make_user(approved=False, subteam="structures")

    admin_client_app.post(reverse("team-approve", args=[waiting.pk]), {"role": "viewer"})

    waiting.refresh_from_db()
    assert waiting.is_approved and waiting.subteam == "structures"
    assert [e.action for e in new_events()] == ["user.approve"]


def test_pending_card_approves_in_one_form_and_keeps_deactivate_apart(admin_client_app, pending):
    html = admin_client_app.get(reverse("team")).content.decode()
    card = html[html.index(f'id="user-{pending.pk}"') :]
    card = card[: card.index("</article>")]
    approve = card[card.index(reverse("team-approve", args=[pending.pk])) :]
    approve = approve[: approve.index("</form>")]
    assert 'name="role"' in approve and 'name="subteam"' in approve
    assert "Deactivate" not in approve
    assert "<summary>Deactivate instead</summary>" in card
    assert reverse("team-subteam", args=[pending.pk]) not in card  # the approval sets it


def test_role_change_without_reason_changes_nothing(admin_client_app, member, new_events):
    response = admin_client_app.post(
        reverse("team-role", args=[member.pk]), {"role": "admin", "reason": ""}
    )

    member.refresh_from_db()
    assert member.role == Role.MEMBER
    assert new_events() == []
    assert _messages(response) == ["This field is required."]


def test_role_change_with_reason(admin_client_app, member, new_events):
    admin_client_app.post(
        reverse("team-role", args=[member.pk]), {"role": "admin", "reason": "New team lead"}
    )

    member.refresh_from_db()
    assert member.role == Role.ADMIN
    assert [e.reason for e in new_events()] == ["New team lead"]


def test_subteam_from_team_page(admin_client_app, member, new_events):
    admin_client_app.post(reverse("team-subteam", args=[member.pk]), {"subteam": "aerodynamics"})

    member.refresh_from_db()
    assert member.subteam == "aerodynamics"
    assert [e.action for e in new_events()] == ["user.subteam_change"]


def test_deactivate_and_reactivate_from_team_page(admin_client_app, member):
    admin_client_app.post(reverse("team-deactivate", args=[member.pk]), {"reason": "Left"})
    member.refresh_from_db()
    assert not member.is_active

    admin_client_app.post(reverse("team-reactivate", args=[member.pk]), {"reason": "Back"})
    member.refresh_from_db()
    assert member.is_active


def test_refused_action_shows_error_message(admin_client_app, admin_user):
    response = admin_client_app.post(
        reverse("team-deactivate", args=[admin_user.pk]), {"reason": "test"}
    )

    assert "You cannot deactivate your own account. Ask another admin." in _messages(response)
    admin_user.refresh_from_db()
    assert admin_user.is_active
