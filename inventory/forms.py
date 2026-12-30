"""Forms of the inventory: plain forms with explicit fields."""

from django import forms

from arch.models import Node

from .models import (
    NAME_LENGTH,
    NOT_IN_USE_LENGTH,
    NOTES_LENGTH,
    REVISION_LENGTH,
    URL_LENGTH,
    Category,
    Make,
    Status,
)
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


def _text(label: str, limit: int, **options):
    widget = options.pop("widget", forms.TextInput(attrs=OFF))
    return forms.CharField(label=label, max_length=limit, widget=widget, **options)


class PartForm(forms.Form):
    """Add or edit a part type. The services check every value again and hold the rules
    that span fields; only these fields are read from the request."""

    category = forms.ChoiceField(
        label="Category",
        choices=[("", "Choose a category"), *Category.choices],
        error_messages={"required": "Choose a category."},
    )
    name = _text("Name", NAME_LENGTH, error_messages={"required": "Give a name."})
    make = forms.ChoiceField(label="Bought or own design", choices=Make.choices)
    revision = _text("Revision", REVISION_LENGTH, required=False)
    manufacturer = _text("Manufacturer", NAME_LENGTH, required=False)
    mass_g = _text(
        "Mass per unit (g)",
        20,
        required=False,
        widget=forms.TextInput(attrs={"inputmode": "decimal", **OFF}),
        help_text="What one unit weighed on a scale. Leave it empty until then.",
    )
    pa_node = forms.ChoiceField(label="Element of the physical layer", required=False)
    datasheet_url = _text(
        "Datasheet link",
        URL_LENGTH,
        required=False,
        widget=forms.URLInput(attrs=OFF),
    )
    specs = forms.CharField(
        label="Specs",
        required=False,
        max_length=10_000,
        widget=forms.Textarea(attrs={"rows": 6, **OFF}),
        help_text="One per line, as “Key: value”.",
    )
    notes = _text(
        "Notes",
        NOTES_LENGTH,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, **OFF}),
    )
    in_use = forms.BooleanField(label="In use", required=False, initial=True)
    not_in_use_note = _text("Why is it not in use?", NOT_IN_USE_LENGTH, required=False)

    def __init__(self, *args, keep_node=None, adding=True, **kwargs):
        super().__init__(*args, **kwargs)
        if not adding:
            del self.fields["mass_g"]  # it has its own section on the part page
        nodes = Node.objects.live().filter(layer__key="pa").order_by("order")
        choices = [(str(n.pk), n.label) for n in nodes if not n.is_container or n == keep_node]
        if keep_node and keep_node.retired_at:
            choices.append((str(keep_node.pk), f"{keep_node.label} (retired)"))
        self.keep_node = keep_node
        self.fields["pa_node"].choices = [("", "Not linked yet"), *choices]

    def clean_pa_node(self):
        pk = self.cleaned_data.get("pa_node")
        if not pk:
            return None
        if self.keep_node and str(self.keep_node.pk) == pk:
            return self.keep_node
        return Node.objects.live().select_related("layer").filter(pk=pk).first()

    def clean(self):
        data = super().clean()
        if data.get("make") != Make.CUSTOM:
            data["revision"] = ""  # the field is hidden for a bought part
        return data

    def part_data(self) -> dict:
        return {k: v for k, v in self.cleaned_data.items() if k != "specs"}
