"""How rulebook changes read on the Activity page (RulesConfig.ready)."""

from audit.actions import Action
from audit.targets import Phrase, Target

from .models import CHECK_FIELDS, Outcome, Rule, RulebookVersion, Section

VERSION_LABELS = {
    "source_name": "Rulebook file",
    "published_on": "Published on",
    "rules": "Rules",
    "order": "Order of the rules",
}
RULE_LABELS = {
    "section": "Section",
    "page": "Page",
    "other_pages": "Other pages",
    "quote_tr": "Quote",
    "summary_en": "Summary",
    "outcome": "Outcome",
    "outcome_inferred": "Outcome inferred from another page",
    "discretionary": "The officials decide",
    "open_question": "Open question",
    "requirements": "Requirements",
    "capabilities": "Capabilities",
    "checks": "Automatic checks",
}
CHOICES = {"section": Section, "outcome": Outcome}
VERBS = {
    Action.RULEBOOK_CREATE: "imported the rulebook",
    Action.RULEBOOK_UPDATE: "edited the rulebook",
    Action.RULE_CREATE: "added the rule",
    Action.RULE_UPDATE: "edited the rule",
    Action.RULE_DELETE: "removed the rule",
}


def _ids(ids):
    return [int(one) for one in ids if one.isdigit()]


def describe_versions(ids, viewer):
    found = RulebookVersion.objects.in_bulk(_ids(ids))
    return {str(pk): Target(str(version)) for pk, version in found.items()}


def describe_rules(ids, viewer):
    found = Rule.objects.select_related("version").in_bulk(_ids(ids))
    return {
        str(pk): Target(f"{rule.code} ({rule.version})", short=rule.code)
        for pk, rule in found.items()
    }


def _check(row: dict) -> str:
    # In our own order: PostgreSQL does not keep the order of a JSON object's keys.
    values = [row.get(key) for key in ("type", *CHECK_FIELDS.get(row.get("type"), ()))]
    return " ".join(str(value) for value in values if value not in (None, ""))


def _value(field, value) -> str:
    if value in (None, "", []):
        return "–"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if field == "rules":
        return f"{len(value)} rules"
    if field == "checks":
        return "; ".join(_check(row) for row in value)
    if field in CHOICES and value in CHOICES[field].values:
        return CHOICES[field](value).label
    return ", ".join(value) if isinstance(value, list) else str(value)


def describe_changes(events):
    result = {}
    for event in events:
        before, after = event.before or {}, event.after or {}
        labels = VERSION_LABELS if event.action.startswith("rulebook.") else RULE_LABELS
        result[event.pk] = [
            (label, _value(key, before.get(key)), _value(key, after.get(key)))
            for key, label in labels.items()
            if key in before or key in after
        ]
    return result


def describe_phrases(events):
    return {
        event.pk: Phrase(VERBS[event.action], tag="Rules")
        for event in events
        if event.action in VERBS
    }


def register() -> None:
    from audit import targets

    for model, describer in ((RulebookVersion, describe_versions), (Rule, describe_rules)):
        label = model._meta.label_lower
        targets.register(label, describer)
        targets.register_changes(label, describe_changes)
        targets.register_phrases(label, describe_phrases)
