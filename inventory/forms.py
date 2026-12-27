"""Forms of the inventory: plain forms with explicit fields."""

from django import forms

from .models import Category, Status
from .services import SEARCH_LENGTH

OFF = {"autocomplete": "off"}  # not a sign-in field: keep password managers out


class PartFilterForm(forms.Form):
    """The list's filters, read from the query string. A value that is not one of the choices
    is left out of `cleaned_data`, so a hand-typed address never breaks the page."""

    q = forms.CharField(
        label="Search",
        required=False,
        widget=forms.SearchInput(
            attrs={"placeholder": "Search parts…", "maxlength": SEARCH_LENGTH, **OFF}
        ),
    )
    category = forms.ChoiceField(
        label="Category", required=False, choices=[("", "All categories"), *Category.choices]
    )
    status = forms.ChoiceField(
        label="Unit status", required=False, choices=[("", "Any unit status"), *Status.choices]
    )
    in_use = forms.ChoiceField(
        label="In use",
        required=False,
        choices=[("", "In use or not"), ("yes", "In use"), ("no", "Not in use")],
    )
    to_verify = forms.ChoiceField(
        label="To verify",
        required=False,
        choices=[("", "Verified or not"), ("yes", "To verify only")],
    )

    def filters(self) -> dict:
        """The filters that are set, as `services.filter_parts` reads them."""
        self.is_valid()
        data = {k: v.strip() for k, v in self.cleaned_data.items() if v.strip()}
        if "in_use" in data:
            data["in_use"] = data["in_use"] == "yes"
        if "to_verify" in data:
            data["to_verify"] = True
        return data
