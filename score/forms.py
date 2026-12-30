"""The estimate form of the Score page, and the form of a scenario."""

from django import forms
from django.db import transaction

from . import services
from .models import (
    FIELD_VALUES,
    NAME_LENGTH,
    NOTE_LENGTH,
    OUR_NUMBERS,
    UNITS,
    Origin,
    Quantity,
)
from .scenarios import Given, Values

YES_NO = [("", "Not set"), ("1", "Yes"), ("0", "No")]


def plain(value) -> str:
    return "" if value is None else f"{value.normalize():f}"


class EstimateForm(forms.Form):
    """A field per quantity without data. Each carries what it showed (`was_…`), so that a
    form left open never puts an old value back over somebody else's newer one."""

    def __init__(self, values: dict, data=None):
        super().__init__(data, auto_id="e-%s")
        self.values = values
        self.quantities = [q for q, one in values.items() if one.origin != "data"]
        for quantity in self.quantities:
            estimate = values[quantity].estimate
            shown = plain(estimate.value) if estimate else ""
            label = Quantity(quantity).label
            if quantity == Quantity.AUTONOMOUS:
                field = forms.ChoiceField(label=label, choices=YES_NO, required=False)
            else:
                unit = UNITS[quantity]
                field = forms.CharField(label=f"{label} ({unit})", required=False, max_length=20)
                field.widget.attrs["inputmode"] = "decimal"
                if quantity == Quantity.VIDEO:
                    field.help_text = "0 to 10. Always an estimate."
            field.initial = shown
            field.widget.attrs["autocomplete"] = "off"
            self.fields[quantity] = field
            self.fields[f"was_{quantity}"] = forms.CharField(
                required=False, initial=shown, widget=forms.HiddenInput
            )
        if Quantity.VIDEO in self.quantities:
            estimate = values[Quantity.VIDEO].estimate
            note = estimate.note if estimate else ""
            self.fields["video_note"] = forms.CharField(
                label="Where the video score comes from",
                required=False,
                max_length=NOTE_LENGTH,
                initial=note,
                help_text="For example: official result, August.",
            )
            self.fields["was_video_note"] = forms.CharField(
                required=False, initial=note, widget=forms.HiddenInput
            )

    def rows(self):
        """The visible fields, then the hidden ones are written by the template."""
        return [self[name] for name in self.fields if not name.startswith("was_")]

    def hidden_rows(self):
        return [self[name] for name in self.fields if name.startswith("was_")]

    def clean(self):
        data = super().clean()
        for quantity in self.quantities:
            if quantity not in data:
                continue
            try:
                services.clean_estimate(quantity, data[quantity])
            except services.ValidationError as error:
                self.add_error(quantity, error.messages)
                # site.js moves focus to the first marked field (D55).
                self.fields[quantity].widget.attrs |= {
                    "aria-invalid": "true",
                    "aria-describedby": f"e-{quantity}-e",
                }
        return data

    def save(self, actor, request=None) -> int:
        """Only what was changed in this form. All or nothing."""
        data, saved = self.cleaned_data, 0
        with transaction.atomic():
            for quantity in self.quantities:
                video = quantity == Quantity.VIDEO
                changed = data[quantity].strip() != data[f"was_{quantity}"]
                noted = video and data["video_note"] != data["was_video_note"]
                if not (changed or noted):
                    continue
                estimate = self.values[quantity].estimate
                note = data["video_note"] if video else (estimate.note if estimate else "")
                value = data[quantity]
                if not changed:  # only the note: keep the value as it is now
                    value = plain(estimate.value) if estimate else ""
                if services.set_estimate(actor, quantity, value, note, request=request):
                    saved += 1
        return saved


# --- a scenario ----------------------------------------------------------------------------------

YES_NO_FIELDS = {
    # quantity: (label, choices). "" is allowed where "not known" means something.
    "task1": ("Task 1", [("1", "Succeeds"), ("0", "Fails")]),
    "task2": ("Task 2", [("1", "Succeeds"), ("0", "Fails")]),
    "autonomous1": ("Task 1 take-off and landing", YES_NO[1:]),
    "autonomous2": ("Task 2 take-off and landing", YES_NO[1:]),
    "detected": ("Target detection", [("1", "Shown"), ("0", "Not shown")]),
    "pole1": ("Pole passed inside, Task 1", [("0", "No"), ("1", "Yes")]),
    "pole2": ("Pole passed inside, Task 2", [("0", "No"), ("1", "Yes")]),
}
CONTROL = [("", "Not logged"), ("1", "Autonomous"), ("0", "Manual")]
DETECTION = [("", "Not logged"), ("1", "Shown"), ("0", "Not shown")]


class ScenarioForm(forms.Form):
    """Every value of a scenario, ours and the field's. A value left as it was keeps where it
    is from; a changed one is "entered by hand"."""

    name = forms.CharField(label="Name", required=False, max_length=NAME_LENGTH)
    note = forms.CharField(label="Note", required=False, max_length=NOTE_LENGTH)

    def __init__(self, ours: Values, field: Values, conduct_max, data=None):
        super().__init__(data, auto_id="s-%s")
        self.start_ours, self.start_field, self.conduct_max = ours, field, conduct_max
        for quantity in OUR_NUMBERS:
            self._number(quantity, Quantity(quantity).label, UNITS[quantity], ours.get(quantity))
        for quantity, (label, choices) in YES_NO_FIELDS.items():
            given = ours.get(quantity)
            shown = "" if given is None else plain(given.value)
            if quantity.startswith("autonomous"):
                choices = CONTROL
            elif quantity == "detected":
                choices = DETECTION
            self.fields[quantity] = forms.ChoiceField(
                label=label, choices=choices, initial=shown, required=False
            )
        self._number("conduct", "Conduct penalty", "points", ours.get("conduct"))
        for quantity in FIELD_VALUES:
            name = f"field_{quantity}"
            self._number(name, Quantity(quantity).label, UNITS[quantity], field.get(quantity))

    def _number(self, name, label, unit, given):
        field = forms.CharField(label=f"{label} ({unit})", required=False, max_length=20)
        field.initial = "" if given is None else plain(given.value)
        field.widget.attrs |= {"inputmode": "decimal", "autocomplete": "off"}
        self.fields[name] = field

    def group(self, names):
        return [self[name] for name in names]

    def our_numbers(self):
        return self.group(OUR_NUMBERS)

    def outcomes(self):
        return self.group([*YES_NO_FIELDS, "conduct"])

    def field_numbers(self):
        return self.group([f"field_{name}" for name in FIELD_VALUES])

    @property
    def outcomes_open(self) -> bool:
        return any(name in self.errors for name in (*YES_NO_FIELDS, "conduct"))

    def _wrong(self, name, message):
        self.add_error(name, message)
        self.fields[name].widget.attrs |= {
            "aria-invalid": "true",
            "aria-describedby": f"s-{name}-e",
        }

    def clean(self):
        data = super().clean()
        ours = {}
        for quantity in (*OUR_NUMBERS, *YES_NO_FIELDS, "conduct"):
            if quantity not in data:
                continue
            try:
                number = services.clean_estimate(quantity, data[quantity])
                if quantity == "conduct" and number is not None and number > self.conduct_max:
                    most = f"{self.conduct_max.normalize():f}"
                    raise services.ValidationError(f"The conduct penalty is 0 to {most} points.")
            except services.ValidationError as error:
                self._wrong(quantity, error.messages)
                continue
            if number is not None:
                ours[quantity] = self._given(self.start_ours.get(quantity), number)
        field = {}
        for quantity in FIELD_VALUES:
            name = f"field_{quantity}"
            try:
                number = services.clean_estimate(quantity, data.get(name))
                if number is None:
                    raise services.ValidationError("Enter the best value of the others.")
                if number == 0 and quantity == Quantity.SETUP:
                    raise services.ValidationError("Enter a number above 0.")
            except services.ValidationError as error:
                self._wrong(name, error.messages)
                continue
            field[quantity] = self._given(self.start_field.get(quantity), number)
        self.ours, self.field = ours, field
        return data

    @staticmethod
    def _given(start, number):
        if start is not None and start.value == number:
            return start
        return Given(number, Origin.MANUAL)
