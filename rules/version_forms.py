"""The forms of a rulebook version and of a rule. They only shape the input and say what is
missing next to its field; the services check it again.

`rule_row()` turns a rule's forms into a row of the import file, so a rule typed here is
held to the same rules as one that is imported.
"""

import re

from django import forms

from arch.models import Capability, Requirement
from core.text import clean_line
from inventory.models import Category
from logbook.models import MeasurementType

from .models import (
    CHECK_FIELDS,
    CODE,
    CODE_LENGTH,
    PAGES,
    QUESTION_LENGTH,
    QUOTE_LENGTH,
    SUMMARY_LENGTH,
    CheckType,
    Outcome,
    Section,
)
from .services import MAX_REASON

MAX_CHECKS = 10


class LineField(forms.CharField):
    """One line of plain text: a quote pasted from the PDF loses its line breaks."""

    def to_python(self, value):
        return clean_line(super().to_python(value))


def _area(rows, **attrs):
    return forms.Textarea(attrs={"rows": rows, **attrs})


class VersionForm(forms.Form):
    year = forms.IntegerField(min_value=2020, max_value=2100)
    revision = LineField(max_length=20, help_text="As published, such as V1.")
    source_name = LineField(label="PDF name", max_length=200)
    source_sha256 = LineField(
        label="SHA-256 of the PDF",
        max_length=64,
        help_text="It says which file these rules were read from. In PowerShell: "
        "Get-FileHash rulebook.pdf",
        widget=forms.TextInput(attrs={"spellcheck": "false", "autocomplete": "off"}),
    )
    published_on = forms.DateField(
        label="Published on (optional)",
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
    )
    seen = forms.CharField(required=False, widget=forms.HiddenInput)


class RuleForm(forms.Form):
    code = LineField(
        max_length=CODE_LENGTH,
        help_text="Names the rule in every version, such as mass-limit. Small letters, "
        "digits and hyphens. It never changes.",
        widget=forms.TextInput(attrs={"autocomplete": "off", "spellcheck": "false"}),
    )
    section = forms.ChoiceField(choices=[("", "Choose a section"), *Section.choices])
    quote_tr = LineField(
        label="Rulebook text, in Turkish",
        max_length=QUOTE_LENGTH,
        help_text="Word for word from the PDF.",
        widget=_area(4, lang="tr"),
    )
    page = forms.IntegerField(
        min_value=0, max_value=999, help_text="The number printed at the foot of the page."
    )
    other_pages = LineField(
        label="Other pages (optional)", required=False, max_length=60, help_text="Such as 26, 61."
    )
    summary_en = LineField(label="Summary in English", max_length=SUMMARY_LENGTH, widget=_area(2))
    outcome = forms.ChoiceField(
        label="If broken", choices=[("", "Choose an outcome"), *Outcome.choices]
    )
    outcome_inferred = forms.BooleanField(
        label="Another page states this outcome, not the rule's own", required=False
    )
    discretionary = forms.BooleanField(label="The officials decide", required=False)
    open_question = LineField(
        label="Open question (optional)",
        required=False,
        max_length=QUESTION_LENGTH,
        widget=_area(4),
    )
    requirements = forms.MultipleChoiceField(
        required=False, widget=forms.CheckboxSelectMultiple, choices=()
    )
    capabilities = forms.MultipleChoiceField(
        required=False, widget=forms.CheckboxSelectMultiple, choices=()
    )
    reason = LineField(
        label="What was wrong?",
        max_length=MAX_REASON,
        help_text="Everyone on the team can read this. Do not write private details.",
        widget=forms.TextInput(attrs={"autocomplete": "off"}),
    )
    seen = forms.CharField(required=False, widget=forms.HiddenInput)

    def __init__(self, *args, adding: bool, correcting: bool, **kwargs):
        super().__init__(*args, **kwargs)
        if not adding:
            del self.fields["code"]
        if not correcting:
            del self.fields["reason"]
        self.fields["requirements"].choices = [
            (one.key, f"{one.key} {one.text}") for one in Requirement.objects.live()
        ]
        self.fields["capabilities"].choices = [
            (one.key, one.label) for one in Capability.objects.live()
        ]

    def clean_code(self):
        code = self.cleaned_data["code"]
        if not re.match(CODE, code):
            raise forms.ValidationError("Use small letters, digits and hyphens only.")
        return code

    def clean_other_pages(self):
        pages = ", ".join(re.split(r"[,\s]+", self.cleaned_data["other_pages"].strip(", ")))
        if pages and not re.match(PAGES, pages):
            raise forms.ValidationError("Write the page numbers with commas, such as 26, 61.")
        return pages

    def clean(self):
        data = super().clean()
        if data.get("discretionary") and data.get("outcome") not in ("", None, "eliminated"):
            self.add_error("discretionary", "Only an elimination can be the officials' choice.")
        return data


class CheckForm(forms.Form):
    """One automatic check. Which fields count depends on the type (CHECK_FIELDS); the
    others are hidden by CSS and ignored here."""

    type = forms.ChoiceField(label="Kind of check", required=False)
    limit = forms.DecimalField(
        label="Limit",
        required=False,
        max_digits=12,
        decimal_places=3,
        help_text="In the unit of the measurement.",
    )
    category = forms.ChoiceField(
        label="Part category", required=False, choices=[("", "Choose"), *Category.choices]
    )
    units = forms.IntegerField(
        label="Units",
        required=False,
        min_value=1,
        max_value=1000,
        help_text="How many the rule asks for. For the mass: the payloads that must be on.",
    )
    measurement_type = forms.ChoiceField(label="Measurement", required=False)
    capability = forms.ChoiceField(label="Capability", required=False)

    def __init__(self, *args, options: "Options", locked: bool, **kwargs):
        super().__init__(*args, **kwargs)
        self.options = options
        there = bool(self.initial.get("type"))
        first = ("", "No check") if not there or not locked else None
        self.fields["type"].choices = [*([first] if first else []), *CheckType.choices]
        self.fields["measurement_type"].choices = [("", "Choose"), *options.types]
        self.fields["capability"].choices = [("", "Choose"), *options.capabilities]
        if there and locked:  # a correction cannot remove a check or what it reads (D72)
            for name in ("type", "category", "measurement_type", "capability"):
                self.fields[name].disabled = True

    @property
    def is_new(self) -> bool:
        return not self.initial.get("type")

    def clean(self):
        data = super().clean()
        for name in CHECK_FIELDS.get(data.get("type"), ()):
            if name == "unit" or name in self.errors:
                continue
            if data.get(name) in (None, ""):
                self.add_error(name, "This check needs it.")
            elif name == "limit" and data[name] <= 0:
                self.add_error(name, "Enter a limit above 0.")
        return data

    def row(self) -> dict | None:
        data = self.cleaned_data
        kind = data.get("type")
        if not kind:
            return None
        needed = CHECK_FIELDS[kind]
        row = {name: data[name] for name in needed if name != "unit"}
        if "limit" in row:
            row["limit"] = f"{row['limit']:f}"
            row["unit"] = self.options.units.get(row["measurement_type"], "")
        return {"type": kind, **row}


class Options:
    """The measurement types and capabilities a check can read, looked up once."""

    def __init__(self):
        types = list(MeasurementType.objects.filter(retired_at__isnull=True))
        self.types = [(one.code, f"{one.label} ({one.unit})") for one in types]
        self.units = {one.code: one.unit for one in types}
        self.capabilities = [(one.key, one.label) for one in Capability.objects.live()]


CheckFormSet = forms.formset_factory(
    CheckForm, extra=1, max_num=MAX_CHECKS, absolute_max=MAX_CHECKS, validate_max=True
)


def check_forms(data, checks: list[dict], *, locked: bool):
    """The rule's checks as they are now, and one empty form to add one."""
    return CheckFormSet(
        data,
        prefix="checks",
        initial=[{k: v for k, v in one.items() if k != "unit"} for one in checks],
        form_kwargs={"options": Options(), "locked": locked},
    )


def rule_row(form: RuleForm, checks) -> dict:
    data = form.cleaned_data
    names = ("section", "page", "other_pages", "quote_tr", "summary_en", "outcome")
    names += ("outcome_inferred", "discretionary", "open_question")
    row = {name: data[name] for name in names}
    if "code" in data:
        row["code"] = data["code"]
    row["requirements"], row["capabilities"] = data["requirements"], data["capabilities"]
    row["checks"] = [found for one in checks.forms if (found := one.row())]
    return row
