"""The Rules page's filters. The forms that write (confirm, withdraw, record corrected) take
one text field each; the services check it."""

from django import forms

from .models import Outcome, Section
from .status import STATUS_CHOICES

SEARCH_LENGTH = 100


class RuleFilterForm(forms.Form):
    """Read from the query string. A value that is not one of the choices is left out, so a
    hand-typed address never breaks the page."""

    q = forms.CharField(
        label="Search",
        required=False,
        widget=forms.SearchInput(
            attrs={
                "placeholder": "Search rules…",
                "maxlength": SEARCH_LENGTH,
                "autocomplete": "off",
            }
        ),
    )
    status = forms.ChoiceField(
        label="Status", required=False, choices=[("", "Any status"), *STATUS_CHOICES]
    )
    outcome = forms.ChoiceField(
        label="Outcome", required=False, choices=[("", "Any outcome"), *Outcome.choices]
    )
    section = forms.ChoiceField(
        label="Section", required=False, choices=[("", "All sections"), *Section.choices]
    )

    def filters(self) -> dict:
        self.is_valid()
        data = {k: v.strip()[:SEARCH_LENGTH] for k, v in self.cleaned_data.items()}
        return {k: v for k, v in data.items() if v}
