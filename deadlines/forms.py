from django import forms

from .models import Deadline


class DeadlineForm(forms.ModelForm):
    class Meta:
        model = Deadline
        fields = [
            "name",
            "kind",
            "start_date",
            "end_date",
            "time",
            "status",
            "note",
            "order",
            "is_inspection",
        ]
        labels = {
            "start_date": "Date (or first day)",
            "end_date": "Last day",
            "kind": "Kind",
            "status": "Date is",
            "order": "Order on the same day",
            "time": "Time (for the technical inspection: when it was passed)",
            "is_inspection": "Technical inspection of the aircraft",
        }
        help_texts = {
            "end_date": "Only for a range, such as a submission week.",
            "time": "Optional. Competition stages: Turkish time. Team milestones and the technical "
            "inspection: local time.",
            "order": "",
            "start_date": "",
            "is_inspection": "One team milestone, on a single day. The rules compare the motor, "
            "propeller and ESC with those of this day. Record every part change first, then enter "
            "the time it was really passed: a change recorded after that time counts as made "
            "after the inspection.",
        }
        widgets = {
            "start_date": forms.DateInput(attrs={"type": "date"}),
            "end_date": forms.DateInput(attrs={"type": "date"}),
            "time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
            "note": forms.Textarea(attrs={"rows": 2}),
            "name": forms.TextInput(attrs={"placeholder": "e.g. Internal design review"}),
        }

    def clean(self):
        data = super().clean()
        start, end = data.get("start_date"), data.get("end_date")
        if start and end and end < start:
            self.add_error("end_date", "The last day cannot be before the first day.")
        return data


class DeleteForm(forms.Form):
    reason = forms.CharField(max_length=500, strip=True)
