"""Sign-up and sign-in through allauth, end to end with the test client."""

import re

import pytest
from allauth.account.models import EmailAddress
from django.core import mail
from django.test import override_settings
from django.urls import reverse

from accounts.models import Role, User
from conftest import PASSWORD

SIGNUP = reverse("account_signup")
LOGIN = reverse("account_login")

pytestmark = pytest.mark.django_db


def _signup(client, **overrides):
    data = {
        "first_name": " Tunay ",
        "last_name": "Arıcı",
        "department": "EEE",
        "email": "Tunay.Arici@metu.edu.tr",
        "password1": PASSWORD,
        "password2": PASSWORD,
    }
    data.update(overrides)
    return client.post(SIGNUP, data)


def _login(client, email, password=PASSWORD):
    return client.post(LOGIN, {"login": email, "password": password})


def _signed_in(client):
    return "_auth_user_id" in client.session


def _confirmation_link():
    body = mail.outbox[-1].body
    return re.search(r"https?://[^/\s]+(/accounts/confirm-email/\S+)", body).group(1)


def test_signup_form_asks_names_and_department(client):
    html = client.get(SIGNUP).content.decode()

    for field in ("first_name", "last_name", "department", "email", "password1"):
        assert f'name="{field}"' in html
    assert "Electrical and Electronics Engineering" in html


def test_signup_creates_pending_viewer_and_sends_verification(client, new_events):
    response = _signup(client)

    assert response.status_code == 302
    assert response["Location"] == reverse("account_email_verification_sent")
    user = User.objects.get()
    assert user.email == "tunay.arici@metu.edu.tr"
    assert (user.first_name, user.last_name, user.department) == ("Tunay", "Arıcı", "EEE")
    assert user.role == Role.VIEWER
    assert user.is_pending
    assert not _signed_in(client)
    assert len(mail.outbox) == 1
    [event] = new_events()
    assert (event.action, event.actor) == ("user.signup", user)
    assert event.before is None


@pytest.mark.parametrize("email", ["someone@gmail.com", "someone@ee.metu.edu.tr"])
def test_signup_with_other_domains_is_refused(client, email):
    response = _signup(client, email=email)

    assert response.status_code == 200
    assert "ending in @metu.edu.tr" in response.content.decode()
    assert not User.objects.exists()


def test_signup_cannot_set_role_or_staff(client):
    _signup(client, role="admin", is_staff="on", is_superuser="on", approved_at="2026-01-01")

    user = User.objects.get()
    assert (user.role, user.is_staff, user.is_superuser, user.approved_at) == (
        Role.VIEWER,
        False,
        False,
        None,
    )


def test_signup_requires_department(client):
    response = _signup(client, department="")

    assert response.status_code == 200
    assert not User.objects.exists()


def test_short_password_is_refused(client):
    response = _signup(client, password1="short-pw1", password2="short-pw1")

    assert "at least 10 characters" in response.content.decode()
    assert not User.objects.exists()


def test_second_signup_with_same_address_creates_nothing(client, make_user):
    make_user(email="taken@metu.edu.tr")

    response = _signup(client, email="TAKEN@metu.edu.tr")

    # Same reply as a fresh sign-up, so the page does not reveal who has an account.
    assert response["Location"] == reverse("account_email_verification_sent")
    assert User.objects.count() == 1


def test_full_path_verify_wait_for_approval_then_sign_in(client, admin_user):
    _signup(client)
    user = User.objects.get(email="tunay.arici@metu.edu.tr")

    # 1. Before verifying the email: no session, verification email again.
    response = _login(client, user.email)
    assert response["Location"] == reverse("account_email_verification_sent")
    assert not _signed_in(client)

    # 2. Verify via the emailed link: still not signed in.
    client.post(_confirmation_link())
    assert EmailAddress.objects.get(user=user).verified
    assert not _signed_in(client)

    # 3. Correct password, not yet approved: "awaiting approval", no session.
    response = _login(client, user.email)
    assert response["Location"] == reverse("awaiting-approval")
    assert not _signed_in(client)
    assert "has not approved it yet" in client.get(response["Location"]).content.decode()

    # 4. After approval: signed in.
    from accounts.services import approve_user

    approve_user(admin_user, user.pk, Role.MEMBER)
    response = _login(client, user.email)
    assert response["Location"] == reverse("architecture")
    assert _signed_in(client)


def test_wrong_password_of_pending_user_reveals_nothing(client, pending):
    response = _login(client, pending.email, "wrong-password-123")

    assert response.status_code == 200
    assert "awaiting" not in response.content.decode().lower()
    assert not _signed_in(client)


def test_deactivated_user_is_shown_inactive_page(client, make_user):
    user = make_user(active=False)

    response = _login(client, user.email)

    assert response["Location"] == reverse("account_inactive")
    assert not _signed_in(client)


def test_deactivation_ends_existing_sessions(member_client, member):
    assert member_client.get(reverse("log")).status_code == 200

    User.objects.filter(pk=member.pk).update(is_active=False)

    response = member_client.get(reverse("log"))
    assert response.status_code == 302
    assert response["Location"].startswith(LOGIN)


def test_email_page_is_disabled(member_client):
    assert member_client.get("/accounts/email/").status_code == 404


def test_logout_needs_post(member_client):
    member_client.get(reverse("account_logout"))
    assert _signed_in(member_client)

    member_client.post(reverse("account_logout"))
    assert not _signed_in(member_client)


def test_unsafe_next_is_ignored(client, member):
    response = client.post(
        LOGIN, {"login": member.email, "password": PASSWORD, "next": "https://evil.example/"}
    )

    assert response["Location"] == reverse("architecture")


# --- Google ---

GOOGLE_ON = {
    "google": {
        "APPS": [{"client_id": "test-id", "secret": "test-secret", "key": ""}],
        "SCOPE": ["profile", "email"],
    }
}


def test_google_button_hidden_without_credentials(client):
    assert "/accounts/google/login/" not in client.get(LOGIN).content.decode()


@override_settings(SOCIALACCOUNT_PROVIDERS=GOOGLE_ON)
def test_google_button_shown_with_credentials(client):
    assert "/accounts/google/login/" in client.get(LOGIN).content.decode()


def _google_signup_form(email="someone@gmail.com", data=None):
    from allauth.socialaccount.models import SocialAccount, SocialLogin

    from accounts.forms import SocialSignupForm

    sociallogin = SocialLogin(
        user=User(email=email, first_name="Ayşe", last_name="Yılmaz"),
        account=SocialAccount(provider="google", uid="123"),
        email_addresses=[EmailAddress(email=email, verified=True, primary=True)],
    )
    return SocialSignupForm(data=data, sociallogin=sociallogin)


def test_google_signup_prefills_names_and_locks_email():
    form = _google_signup_form()

    assert form.initial["first_name"] == "Ayşe"
    assert form.fields["email"].disabled
    assert list(form.fields)[:3] == ["first_name", "last_name", "department"]


def test_google_signup_accepts_any_domain_but_needs_department():
    without = _google_signup_form(data={"first_name": "Ayşe", "last_name": "Yılmaz"})
    with_department = _google_signup_form(
        data={"first_name": "Ayşe", "last_name": "Yılmaz", "department": "CNG"}
    )

    assert "department" in without.errors
    assert with_department.is_valid(), with_department.errors
    assert with_department.cleaned_data["email"] == "someone@gmail.com"


def test_google_signup_ignores_a_typed_email():
    form = _google_signup_form(
        data={
            "first_name": "Ayşe",
            "last_name": "Yılmaz",
            "department": "CNG",
            "email": "someone.else@metu.edu.tr",
        }
    )

    assert form.is_valid(), form.errors
    assert form.cleaned_data["email"] == "someone@gmail.com"


def test_sign_in_page_uses_plain_labels_and_sentence_case(client):
    html = client.get(LOGIN).content.decode()

    assert "<h1>Sign in</h1>" in html
    assert "Keep me signed in" in html
    assert "Email:" not in html
    assert 'class="lf"' in html


def test_signup_errors_appear_under_their_field(client):
    html = _signup(client, email="someone@gmail.com").content.decode()

    email_input = html.index('name="email"')
    error = html.index("ending in @metu.edu.tr")
    assert error > email_input


def test_password_placeholders_are_sentence_case(member_client):
    html = member_client.get(reverse("account_change_password")).content.decode()

    assert 'placeholder="Current password"' in html
    assert 'placeholder="New password (again)"' in html
    assert "Current Password" not in html


def test_a_team_can_sign_up_in_one_room_with_a_few_typing_errors(client):
    """Everybody in a room has the same internet address, and a form with a mistake counts."""

    def attempt(address: str) -> int:
        form = {"email": "not an address"}
        return client.post(SIGNUP, form, REMOTE_ADDR=address).status_code

    assert {attempt("192.0.2.1") for _ in range(30)} == {200}
    assert attempt("192.0.2.1") == 429
    assert attempt("192.0.2.2") == 200
