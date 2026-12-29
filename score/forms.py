"""One form for every value of ours that the log and the inventory do not give."""

from django import forms
from django.db import transaction

from . import services
from .models import NOTE_LENGTH, UNITS, Quantity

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
