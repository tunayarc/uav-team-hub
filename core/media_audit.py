"""How a media sweep reads on the Activity page (CoreConfig.ready)."""

from audit import targets

from .media import SWEEP_TARGET


def describe(ids, viewer):
    return {target_id: targets.Target("stored files") for target_id in ids}


def describe_changes(events):
    return {e.pk: [("Files removed", "–", str((e.after or {}).get("count", 0)))] for e in events}


def describe_phrases(events):
    phrase = targets.Phrase("removed orphan", tag="Files", short="removed orphan files")
    return {e.pk: phrase for e in events}


def register() -> None:
    label = SWEEP_TARGET[0]
    targets.register(label, describe)
    targets.register_changes(label, describe_changes)
    targets.register_phrases(label, describe_phrases)
