"""How an export reads on the Activity page (ExportConfig.ready)."""

from audit import targets

TARGET = ("export", "mirror")  # what the audit trail names: the mirror has no row

LABELS = {
    "entries": "Log entries",
    "left_out": "Entries left out",
    "added": "Files added",
    "changed": "Files changed",
    "removed": "Files removed",
    "commit": "Commit",
    "pushed": "Pushed",
}


def _value(value) -> str:
    if isinstance(value, bool):
        return "Yes" if value else "No"
    return str(value) or "–"


def describe(ids, viewer):
    return {target_id: targets.Target("the export") for target_id in ids}


def describe_changes(events):
    return {
        e.pk: [(label, "–", _value(e.after[k])) for k, label in LABELS.items() if k in e.after]
        for e in events
    }


def describe_phrases(events):
    return {e.pk: targets.Phrase("ran", tag="Files", short="ran the export") for e in events}


def register() -> None:
    targets.register(TARGET[0], describe)
    targets.register_changes(TARGET[0], describe_changes)
    targets.register_phrases(TARGET[0], describe_phrases)
