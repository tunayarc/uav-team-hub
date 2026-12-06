from django import forms

from accounts.forms import reason_field

from .models import ITEM_TEXT_MAX, Phase


class ReasonForm(forms.Form):
    reason = reason_field()


class AddItemForm(forms.Form):
    phase = forms.ModelChoiceField(label="Phase", queryset=Phase.objects.none(), empty_label=None)
    text = forms.CharField(label="Step", max_length=ITEM_TEXT_MAX)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["phase"].queryset = Phase.objects.live()
