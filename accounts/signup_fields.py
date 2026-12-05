"""Fields every sign-up form has (ACCOUNT_SIGNUP_FORM_CLASS).

Kept apart from accounts.forms: allauth imports this class while building its
own forms, so this module must not import allauth's forms.
"""

from django import forms

from .models import department_choices
from .validation import clean_person_name


class NamesSignupForm(forms.Form):
    """Name and department, added to both sign-up forms (ACCOUNT_SIGNUP_FORM_CLASS).

    The adapter copies them onto the user before it is first saved.
    """

    first_name = forms.CharField(label="First name", max_length=150)
    last_name = forms.CharField(label="Last name", max_length=150)
    department = forms.ChoiceField(
        label="Department", choices=lambda: [("", "Choose…"), *department_choices()]
    )

    field_order = ["first_name", "last_name", "department"]

    def clean_first_name(self):
        return clean_person_name(self.cleaned_data.get("first_name"))

    def clean_last_name(self):
        return clean_person_name(self.cleaned_data.get("last_name"))

    def signup(self, request, user):
        """Required by allauth; the names are already saved."""
