from allauth.account.forms import SignupForm
from allauth.socialaccount.forms import SignupForm as SocialSignupFormBase
from django import forms

from .models import Role, subteam_choices
from .validation import normalize_email_address, validate_team_email

# --- Sign-up (allauth) ---


class TeamSignupForm(SignupForm):
    """Email + password sign-up: only @metu.edu.tr addresses (D2)."""

    field_order = ["first_name", "last_name", "department", "email", "password1", "password2"]

    def clean_email(self):
        # The domain check comes first, so the reply never reveals whether an
        # address is already registered.
        email = validate_team_email(normalize_email_address(self.cleaned_data.get("email")))
        self.cleaned_data["email"] = email
        return super().clean_email()


class SocialSignupForm(SocialSignupFormBase):
    """Google sign-up: confirm the names; the email comes from Google and is fixed."""

    field_order = ["first_name", "last_name", "department", "email"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.initial.get("email") and "email" in self.fields:
            self.fields["email"].disabled = True


# --- Team page (admin actions) ---


def reason_field():
    return forms.CharField(label="Reason", max_length=500)


class ApproveForm(forms.Form):
    role = forms.ChoiceField(label="Role", choices=Role.choices, initial=Role.MEMBER)
    subteam = forms.ChoiceField(
        label="Subteam", choices=lambda: [("", "None"), *subteam_choices()], required=False
    )


class RoleChangeForm(forms.Form):
    role = forms.ChoiceField(label="New role", choices=Role.choices)
    reason = reason_field()


class SubteamForm(forms.Form):
    subteam = forms.ChoiceField(
        label="Subteam", choices=lambda: [("", "None"), *subteam_choices()], required=False
    )


class ReasonForm(forms.Form):
    reason = reason_field()
