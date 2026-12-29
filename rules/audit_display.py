"""How rulebook changes read on the Activity page (RulesConfig.ready)."""

from django.contrib.auth import get_user_model
from django.urls import reverse

from audit.actions import Action
from audit.targets import Phrase, Target

from .checks import Reason
from .models import (
    CHECK_FIELDS,
    SCORE_FIELDS,
    Alert,
    ClearReason,
    Outcome,
    Rule,
    RulebookVersion,
    RuleCheck,
    ScoreStructure,
    Section,
    VersionStatus,
)
from .status import title_of

VERSION_LABELS = {
    "copied_from": "Copied from",
    "year": "Year",
    "revision": "Revision",
    "source_name": "Rulebook file",
    "source_sha256": "SHA-256 of the file",
    "published_on": "Published on",
    "rules": "Rules",
    "order": "Order of the rules",
    "score": "Score formula",
    "status": "Status",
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
ALERT_LABELS = {
    "check": "Check",
    "value": "Value",
    "limit": "Limit",
    "inspection": "Inspection date",
    "inspection_time": "Inspection passed at",
    "open_because": "It was open because",
    "clear_reason": "Cleared because",
    "version": "Rulebook",
}
CHOICES = {
    "section": Section,
    "outcome": Outcome,
    "status": VersionStatus,
    "clear_reason": ClearReason,
    "open_because": Reason,
}
VERBS = {
    Action.RULEBOOK_CREATE: "imported the rulebook",
    Action.RULEBOOK_UPDATE: "edited the rulebook",
    Action.RULEBOOK_ACTIVATE: "activated the rulebook",
    Action.RULEBOOK_ARCHIVE: "archived the rulebook",
    Action.RULEBOOK_DELETE: "discarded the rulebook draft",
    Action.RULE_CREATE: "added the rule",
    Action.RULE_UPDATE: "edited the rule",
    Action.RULE_DELETE: "removed the rule",
    Action.RULE_CONFIRM: "confirmed the rule",
    Action.RULE_WITHDRAW: "withdrew the confirmation of the rule",
}


def _ids(ids):
    return [int(one) for one in ids if one.isdigit()]


def _hidden(version, viewer) -> bool:
    """Whether the version's pages answer "not found" to this person: no link then."""
    draft = version.status == VersionStatus.DRAFT
    return version.deleted_at is not None or (draft and not viewer.is_app_admin)


def _rule_target(rule, viewer) -> Target:
    gone = rule.deleted_at is not None or _hidden(rule.version, viewer)
    url = None if gone else reverse("rules-rule", args=[rule.version_id, rule.code])
    title = title_of(rule.code)
    return Target(f"{title} ({rule.version})", url, title)


def describe_versions(ids, viewer):
    found = RulebookVersion.objects.in_bulk(_ids(ids))
    return {
        str(pk): Target(
            str(version),
            None if _hidden(version, viewer) else reverse("rules-version", args=[pk]),
        )
        for pk, version in found.items()
    }


def describe_rules(ids, viewer):
    found = Rule.objects.select_related("version").in_bulk(_ids(ids))
    return {str(pk): _rule_target(rule, viewer) for pk, rule in found.items()}


def _check(row: dict) -> str:
    # In our own order: PostgreSQL does not keep the order of a JSON object's keys.
    values = [row.get(key) for key in ("type", *CHECK_FIELDS.get(row.get("type"), ()))]
    return " ".join(str(value) for value in values if value not in (None, ""))


def _formula(row: dict) -> str:
    """ "Fixed wing 2026; Page 62; Video, maximum 10; ..." in the order of the table."""
    row = {**row, "structure": ScoreStructure(row["structure"]).label}
    return "; ".join(
        row[name] if name == "structure" else f"{label} {row[name]}"
        for name, label in SCORE_FIELDS.items()
        if name in row
    )


def _value(field, value) -> str:
    if value in (None, "", []):
        return "–"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if field == "rules":
        return f"{len(value)} rules"
    if field == "score":
        return _formula(value)
    if field == "checks":
        return "; ".join(_check(row) for row in value)
    if field in CHOICES and value in CHOICES[field].values:
        return CHOICES[field](value).label
    if field == "inspection_time":
        return str(value)[:5]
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
    result = {}
    for event in events:
        source = (event.after or {}).get("copied_from")
        if event.action == Action.RULEBOOK_CREATE and source:
            result[event.pk] = Phrase("made the rulebook draft", f"from {source}", tag="Rules")
        elif event.action == Action.RULE_UPDATE and event.reason:
            # Only a correction of the active version has a reason (D77).
            result[event.pk] = Phrase("corrected the rule", tag="Rules")
        elif event.action in VERBS:
            result[event.pk] = Phrase(VERBS[event.action], tag="Rules")
    return result


def describe_checks(ids, viewer):
    found = RuleCheck.objects.select_related("rule__version").in_bulk(_ids(ids))
    return {str(pk): _rule_target(check.rule, viewer) for pk, check in found.items()}


def describe_alerts(ids, viewer):
    found = Alert.objects.select_related("check_row__rule__version").in_bulk(_ids(ids))
    return {str(pk): _rule_target(alert.check_row.rule, viewer) for pk, alert in found.items()}


def finding(after: dict) -> str:
    """ "Take-off mass 4120 g, limit 4000 g"; without numbers only what was checked."""
    text, unit = after.get("check") or "", after.get("unit") or ""
    if after.get("value") is None:
        return text
    text = f"{text} {after['value']} {unit}".rstrip()
    limit = after.get("limit")
    return text if limit is None else f"{text}, limit {limit} {unit}".rstrip()


ALERT_VERBS = {
    Action.ALERT_RAISE: "raised an alert for",
    Action.ALERT_CLEAR: "cleared the alert for",
    Action.CHECK_ERROR: "could not check",
}


def describe_alert_phrases(events):
    """The system raises an alert; the sentence says whose change it followed."""
    ids = {(event.after or {}).get("cause_actor") for event in events} - {None}
    names = {user.pk: user.full_name for user in get_user_model().objects.filter(pk__in=ids)}
    result = {}
    for event in events:
        after = event.after or {}
        if after.get("clear_reason") == ClearReason.CORRECTED:  # by an admin, not the system
            result[event.pk] = Phrase(
                "closed the alert for", f'as "Record corrected": {finding(after)}', tag="Rules"
            )
            continue
        if after.get("cause") is None:
            how = "in a routine check"
        else:
            how = f"after a change by {names.get(after.get('cause_actor'), 'the system')}"
        result[event.pk] = Phrase(
            ALERT_VERBS[event.action], f"{how}: {finding(after)}", tag="Rules"
        )
    return result


def describe_alert_changes(events):
    result = {}
    for event in events:
        after = event.after or {}
        unit = after.get("unit") or ""
        rows = []
        for key, label in ALERT_LABELS.items():
            if after.get(key) is not None:
                text = _value(key, after[key])
                rows.append(
                    (label, "–", f"{text} {unit}".rstrip() if key in ("value", "limit") else text)
                )
        result[event.pk] = rows
    return result


def register() -> None:
    from audit import targets

    for model, describer in ((RulebookVersion, describe_versions), (Rule, describe_rules)):
        label = model._meta.label_lower
        targets.register(label, describer)
        targets.register_changes(label, describe_changes)
        targets.register_phrases(label, describe_phrases)
    for model, describer in ((Alert, describe_alerts), (RuleCheck, describe_checks)):
        label = model._meta.label_lower
        targets.register(label, describer)
        targets.register_changes(label, describe_alert_changes)
        targets.register_phrases(label, describe_alert_phrases)
