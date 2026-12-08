"""Forms of the project log: plain forms and formsets with explicit fields. The server sets
`author`, `seed_key`, `search_text` and the detected language; nothing else is taken from
the request, and the rows come in as plain forms, so there is no id to forge (D58)."""

import re
from decimal import Decimal, InvalidOperation

from django import forms
from django.conf import settings
from django.contrib.auth import get_user_model

from accounts.forms import reason_field
from arch.models import Capability, Node

from .models import (
    CONFIG_MAX,
    INFO_KEY_MAX,
    INFO_UNIT_MAX,
    INFO_VALUE_MAX,
    MAX_ROWS,
    TEXT_MAX,
    TITLE_MAX,
    EntryType,
    Lang,
    MeasurementType,
    Result,
)
from .services import SEARCH_LENGTH


def short_label(label: str) -> str:
    """A capability's name for a small chip: "Autonomous take-off" -> "Take-off",
    "Failsafe (≤ 5 s)" -> "Failsafe", "Drop on 4×4 target" -> "Drop 4×4"."""
    text = re.sub(r"\s*\(.*?\)", "", label)
    text = re.sub(r"\s*≤.*$", "", text)
    text = re.sub(r"^Drop on (.+) target$", r"Drop \1", text)
    text = re.sub(r"^(Autonomous|Zero-intervention) ", "", text)
    text = re.sub(r" on GCS$", "", text).strip() or label
    return text[:1].upper() + text[1:]


OFF = {"autocomplete": "off"}  # not a sign-in field: keep password managers out
MEASUREMENT_ROWS = 3  # empty rows shown on a new entry
INFO_ROWS = 2


def node_choices():
    """Live, non-container elements grouped by layer (the prototype's list)."""
    groups: dict[str, list] = {}
    for node in Node.objects.live().select_related("layer").order_by("layer__order", "order"):
        if not node.is_container:
            groups.setdefault(node.layer.name, []).append((node.pk, node.label))
    return [("", "Not linked to an element")] + [(name, rows) for name, rows in groups.items()]


class EntryForm(forms.Form):
    type = forms.ChoiceField(
        label="What kind of entry", choices=EntryType.choices, widget=forms.RadioSelect
    )
    title = forms.CharField(
        label="Title",
        max_length=TITLE_MAX,
        strip=True,
        error_messages={"required": "Give the entry a title."},
        widget=forms.TextInput(attrs=OFF),
    )
    text = forms.CharField(
        label="What happened, why, next step",
        required=False,
        max_length=TEXT_MAX,
        widget=forms.Textarea(attrs={"rows": 6, **OFF}),
    )
    date = forms.DateField(label="Date", widget=forms.DateInput(attrs={"type": "date"}))
    is_flight = forms.BooleanField(label="Flown with the aircraft", required=False)
    configuration = forms.CharField(
        label="Configuration",
        required=False,
        max_length=CONFIG_MAX,
        help_text="For example “airframe Rev B, parameter set 3”.",
        widget=forms.TextInput(attrs=OFF),
    )
    node = forms.ChoiceField(label="Element of the model", required=False)
    subteam = forms.ChoiceField(
        label="Subteam", required=False, choices=lambda: [("", "None"), *settings.TEAM_SUBTEAMS]
    )
    lang = forms.ChoiceField(
        label="Language",
        required=False,
        choices=[("", "Detect it"), *Lang.choices],
    )
    reason = reason_field()

    def __init__(self, *args, needs_reason=False, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["node"].choices = node_choices()
        self.capabilities = list(Capability.objects.live())
        for capability in self.capabilities:
            self.fields[f"result_{capability.key}"] = forms.ChoiceField(
                label=short_label(capability.label),
                required=False,
                choices=[("", "Not tested"), *Result.choices],
                widget=forms.Select(attrs={"data-full": capability.label}),
            )
        self.needs_reason = needs_reason
        if needs_reason:
            self.fields["reason"].help_text = "You are editing someone else's entry; say why."
        else:
            del self.fields["reason"]

    def result_fields(self):
        """[(capability, bound field)] for the template."""
        return [(c, self[f"result_{c.key}"]) for c in self.capabilities]

    def clean_title(self):
        title = self.cleaned_data["title"].strip()
        if not title:
            raise forms.ValidationError("Give the entry a title.")
        return title

    def clean_node(self):
        pk = self.cleaned_data.get("node")
        return Node.objects.live().filter(pk=pk).first() if pk else None

    def clean(self):
        data = super().clean()
        if data.get("type") == EntryType.TEST and not any(
            data.get(f"result_{c.key}") for c in self.capabilities
        ):
            self.add_error(
                None,
                "A test entry needs at least one result. Tap a capability to set Success, "
                "Partial or Failed.",
            )
        return data

    def results(self) -> list:
        """[(Capability, result)] for the capabilities given a result."""
        out = []
        for capability in self.capabilities:
            value = self.cleaned_data.get(f"result_{capability.key}")
            if value:
                out.append((capability, value))
        return out

    def entry_data(self) -> dict:
        data = {
            k: self.cleaned_data[k]
            for k in (
                "type",
                "title",
                "text",
                "date",
                "is_flight",
                "configuration",
                "node",
                "subteam",
                "lang",
            )
        }
        data["text"] = data["text"] or ""
        return data


class MeasurementRowForm(forms.Form):
    type = forms.ModelChoiceField(
        label="Measurement", queryset=MeasurementType.objects.none(), required=False
    )
    value = forms.CharField(
        label="Value",
        required=False,
        max_length=20,
        widget=forms.TextInput(attrs={"inputmode": "decimal", **OFF}),
    )

    def __init__(self, *args, kinds=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["type"].queryset = (
            kinds if kinds is not None else MeasurementType.objects.none()
        )
        self.fields["type"].label_from_instance = lambda k: f"{k.label} ({k.unit})"

    def clean(self):
        data = super().clean()
        kind, raw = data.get("type"), (data.get("value") or "").strip()
        if not kind and not raw:
            return data
        if not kind:
            self.add_error("type", "Choose what was measured.")
        elif not raw:
            self.add_error("value", "Enter the value.")
        else:
            try:
                number = Decimal(raw.replace(",", "."))
            except InvalidOperation:
                self.add_error("value", "Enter a number, for example 3.2.")
            else:
                if not number.is_finite() or number < 0:
                    self.add_error("value", "Enter a number of zero or more.")
                elif number != number.quantize(Decimal("0.001")) or number >= 10**9:
                    self.add_error("value", "Use at most 3 decimals and 9 digits.")
                else:
                    data["number"] = number
        return data


class InfoRowForm(forms.Form):
    key = forms.CharField(
        label="Name", required=False, max_length=INFO_KEY_MAX, widget=forms.TextInput(attrs=OFF)
    )
    value = forms.CharField(
        label="Value", required=False, max_length=INFO_VALUE_MAX, widget=forms.TextInput(attrs=OFF)
    )
    unit = forms.CharField(
        label="Unit", required=False, max_length=INFO_UNIT_MAX, widget=forms.TextInput(attrs=OFF)
    )

    def clean(self):
        data = super().clean()
        if (data.get("value") or data.get("unit")) and not (data.get("key") or "").strip():
            self.add_error("key", "Give it a name.")
        return data


def row_formset(form, *, extra, prefix, data=None, initial=None, **kwargs):
    """A formset of at most MAX_ROWS rows (more is an error, not a crash)."""
    factory = forms.formset_factory(
        form, extra=extra, max_num=MAX_ROWS, absolute_max=MAX_ROWS, validate_max=True
    )
    return factory(data, initial=initial, prefix=prefix, **kwargs)


class DeleteEntryForm(forms.Form):
    reason = reason_field()


class LogFilterForm(forms.Form):
    """The log's filters, read from the query string. Every value is checked here."""

    q = forms.CharField(
        label="Search",
        required=False,
        max_length=SEARCH_LENGTH,
        widget=forms.SearchInput(attrs={"placeholder": "Search the log…", **OFF}),
    )
    type = forms.ChoiceField(
        label="Type", required=False, choices=[("", "All types"), *EntryType.choices]
    )
    author = forms.ChoiceField(label="Author", required=False)
    lang = forms.ChoiceField(
        label="Language",
        required=False,
        choices=[("", "Any language"), ("en", "English"), ("tr", "Needs translation")],
    )
    capability = forms.ChoiceField(label="Capability", required=False)
    node = forms.CharField(required=False, max_length=40, widget=forms.HiddenInput)
    date_from = forms.DateField(
        label="From", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )
    date_to = forms.DateField(
        label="To", required=False, widget=forms.DateInput(attrs={"type": "date"})
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from .models import LogEntry

        author_ids = (
            LogEntry.objects.live().exclude(author=None).values_list("author", flat=True).distinct()
        )
        people = get_user_model().objects.filter(pk__in=list(author_ids))
        people = sorted(people, key=lambda u: u.full_name)
        has_imported = LogEntry.objects.live().filter(author__isnull=True).exists()
        self.fields["author"].choices = [
            ("", "Everyone"),
            *[(str(u.pk), u.full_name) for u in people],
            *([("imported", "Imported")] if has_imported else []),
        ]
        self.fields["capability"].choices = [
            ("", "Any capability"),
            *[(c.key, c.label) for c in Capability.objects.live()],
        ]

    def clean_q(self):
        return (self.cleaned_data.get("q") or "").strip()

    def clean_node(self):
        key = (self.cleaned_data.get("node") or "").strip()
        return key if Node.objects.live().filter(key=key).exists() else ""

    def clean(self):
        data = super().clean()
        start, end = data.get("date_from"), data.get("date_to")
        if start and end and start > end:
            raise forms.ValidationError("“From” must not be after “To”.")
        return data


class RuleForm(forms.Form):
    streak = forms.IntegerField(label="Successes in a row", min_value=1, max_value=20)
    reason = reason_field()


class TypeForm(forms.Form):
    """Add or edit a measurement type; the code is only asked for when adding."""

    code = forms.CharField(
        label="Code", max_length=40, help_text="Lowercase letters, digits and _. Never changes."
    )
    label = forms.CharField(label="Name", max_length=60)
    unit = forms.CharField(label="Unit", max_length=20)
    order = forms.IntegerField(label="Order", min_value=0, max_value=1000, initial=0)

    def __init__(self, *args, adding=True, **kwargs):
        super().__init__(*args, **kwargs)
        if not adding:
            del self.fields["code"]
