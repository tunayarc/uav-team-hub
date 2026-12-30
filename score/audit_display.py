"""How changes of the score's values read on the Activity page (ScoreConfig.ready)."""

from django.urls import reverse

from audit.actions import Action
from audit.targets import Phrase, Target

from .models import UNITS, BaseValue, Basis, Estimate, Quantity, Scenario, Slot


def _label(quantity: str) -> str:
    return Quantity(quantity).label if quantity in Quantity.values else quantity


def _name(quantity: str) -> str:
    """Inside a sentence: "empty mass", but "Task 1 time"."""
    label = _label(quantity)
    return label if label.startswith("Task") else label[:1].lower() + label[1:]


def _value(quantity: str, value) -> str:
    if value is None:
        return "–"
    if quantity == Quantity.AUTONOMOUS:
        return "Yes" if value == "1" else "No"
    return f"{value} {UNITS.get(quantity, '')}".rstrip()


def describe_base_values(ids, viewer):
    """The id is the quantity: its numbers belong together."""
    page = reverse("score-field")
    return {one: Target(_label(one), f"{page}?open={one}#q-{one}") for one in ids}


def describe_base_changes(events):
    def text(quantity, row) -> str:
        if row is None:
            return "–"
        status = Basis(row["status"]).label if row["status"] in Basis.values else row["status"]
        return f"{_value(quantity, row['value'])} ({status.lower()}: {row['source']})"

    result = {}
    for event in events:
        before, after = event.before or {}, event.after or {}
        result[event.pk] = [
            (slot.label, *(text(event.target_id, one.get(slot.value)) for one in (before, after)))
            for slot in Slot
            if slot.value in after
        ]
    return result


def describe_estimates(ids, viewer):
    rows = Estimate.objects.filter(pk__in=[int(one) for one in ids if one.isdigit()])
    page = f"{reverse('score')}?values=1#values"
    return {str(row.pk): Target(f"our {_name(row.quantity)}", page) for row in rows}


def describe_estimate_changes(events):
    ids = {int(event.target_id) for event in events if event.target_id.isdigit()}
    names = dict(Estimate.objects.filter(pk__in=ids).values_list("pk", "quantity"))
    return {
        event.pk: [
            (
                "Estimate",
                *(
                    _value(names.get(int(event.target_id), ""), (data or {}).get("value"))
                    for data in (event.before, event.after)
                ),
            )
        ]
        for event in events
    }


def describe_phrases(events):
    result = {}
    for event in events:
        if event.action == Action.SCORE_ESTIMATE:
            gone = (event.after or {}).get("value") is None
            verb = "took back the estimate of" if gone else "estimated"
        else:
            verb = "changed the" if event.before else "set the starting"
            verb += " base values of"
        result[event.pk] = Phrase(verb, tag="Score")
    return result


def describe_scenarios(ids, viewer):
    rows = Scenario.objects.filter(pk__in=[int(one) for one in ids if one.isdigit()])
    return {
        str(row.pk): Target(
            f"scenario {row.name}",
            None if row.deleted_at else reverse("score-scenario", args=[row.pk]),
        )
        for row in rows
    }


def describe_scenario_changes(events):
    return {
        event.pk: [("Rulebook", "–", event.after["rulebook"])]
        for event in events
        if event.after and "rulebook" in event.after
    }


def describe_scenario_phrases(events):
    return {
        event.pk: Phrase(
            "saved the" if event.action == Action.SCENARIO_CREATE else "deleted the", tag="Score"
        )
        for event in events
    }


def register() -> None:
    from audit import targets

    for model, target, changes in (
        (BaseValue, describe_base_values, describe_base_changes),
        (Estimate, describe_estimates, describe_estimate_changes),
    ):
        label = model._meta.label_lower
        targets.register(label, target)
        targets.register_changes(label, changes)
        targets.register_phrases(label, describe_phrases)
    label = Scenario._meta.label_lower
    targets.register(label, describe_scenarios)
    targets.register_changes(label, describe_scenario_changes)
    targets.register_phrases(label, describe_scenario_phrases)
