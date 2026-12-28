"""The Activity timeline (DESIGN.md, "Timeline"): events grouped by local day,
related events merged into one sentence.

Merging: consecutive events (newest first) by the same person on the same target,
each within MERGE_WINDOW of the next, become one item: "Tunay approved Can Yıldız
as Member · Software" for an approval followed by a subteam change. The item
keeps every record, so nothing in the audit trail is hidden. A fixed number of
queries per page, whatever the number of events.
"""

from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from django.utils import timezone

from core.dates import day_label

from . import targets

MERGE_WINDOW = timedelta(minutes=2)


@dataclass
class Record:
    event: object
    changes: list
    phrase: targets.Phrase

    @property
    def created(self) -> bool:
        """A creation: show the values it was created with, not "– → value"."""
        return self.event.before is None


@dataclass
class Item:
    records: list[Record]  # oldest first
    target: targets.Target
    open: bool = False

    @property
    def newest(self):
        return self.records[-1].event

    @property
    def pk(self) -> int:
        return self.newest.pk

    @property
    def at(self) -> datetime:
        return self.newest.at

    @property
    def actor(self):
        return self.newest.actor

    @property
    def merged(self) -> bool:
        return len(self.records) > 1

    @property
    def lead(self) -> targets.Phrase:
        return self.records[0].phrase

    @property
    def actor_is_target(self) -> bool:
        event = self.newest
        return (
            event.actor_id is not None
            and event.target_type == event.actor._meta.label_lower
            and event.target_id == str(event.actor_id)
        )

    @property
    def verb(self) -> str:
        if self.actor_is_target and self.lead.self_verb:
            return self.lead.self_verb
        return self.lead.verb

    @property
    def after(self) -> str:
        if self.actor_is_target and self.lead.self_verb and self.lead.self_after is not None:
            return self.lead.self_after
        return self.lead.after

    @property
    def show_target(self) -> bool:
        return not (self.actor_is_target and self.lead.self_verb)

    @property
    def qualifiers(self) -> list[str]:
        if not self.lead.takes_qualifiers:
            return []
        return [r.phrase.qualifier for r in self.records[1:] if r.phrase.qualifier]

    @property
    def extras(self) -> list[str]:
        """What else was done, in order; the same thing twice is said once, with "×2"."""
        takes = self.lead.takes_qualifiers
        said = Counter(
            r.phrase.short or r.phrase.verb
            for r in self.records[1:]
            if not (takes and r.phrase.qualifier)
        )
        return [f"{text} ×{n}" if n > 1 else text for text, n in said.items()]

    @property
    def changes(self) -> list:
        return [change for record in self.records for change in record.changes]

    @property
    def reasons(self) -> list[str]:
        return [r.event.reason for r in self.records if r.event.reason]

    @property
    def ips(self) -> list[str]:
        return list(dict.fromkeys(r.event.ip for r in self.records if r.event.ip))


@dataclass
class Day:
    date: date
    label: str
    sub: str
    items: list[Item] = field(default_factory=list)
    noun: tuple[str, str] = ("event", "events")  # the Project log will say "entry", "entries"

    @property
    def count(self) -> int:
        """Records on this day: a merged item counts each of its events."""
        return sum(len(item.records) for item in self.items)

    @property
    def count_text(self) -> str:
        """'1 event', '13 events': the label on the day's dimension line."""
        return f"{self.count} {self.noun[0] if self.count == 1 else self.noun[1]}"


def _related(item: Item, event) -> bool:
    oldest = item.records[0].event
    return (
        event.actor_id is not None
        and event.actor_id == oldest.actor_id
        and event.target_type == oldest.target_type
        and event.target_id == oldest.target_id
        and timedelta(0) <= oldest.at - event.at <= MERGE_WINDOW
    )


def build_items(events, viewer) -> list[Item]:
    """Timeline items for `events` (newest first), merged where related."""
    events = list(events)
    described = targets.describe(events, viewer)
    changes = targets.describe_changes(events)
    phrases = targets.describe_phrases(events)
    items: list[Item] = []
    for event in events:
        record = Record(event, changes.get(event.pk, []), phrases[event.pk])
        if items and _related(items[-1], event):
            items[-1].records.insert(0, record)
        else:
            items.append(Item([record], described[(event.target_type, event.target_id)]))
    return items


def group_by_day(items: list[Item], today: date | None = None) -> list[Day]:
    today = today or timezone.localdate()
    days: list[Day] = []
    for item in items:
        day = timezone.localtime(item.at).date()
        if not days or days[-1].date != day:
            label, sub = day_label(day, today)
            days.append(Day(day, label, sub))
        days[-1].items.append(item)
    return days


def timeline(events, viewer, *, open_pk: int | None = None) -> list[Day]:
    items = build_items(events, viewer)
    for item in items:
        item.open = open_pk is not None and any(r.event.pk == open_pk for r in item.records)
    return group_by_day(items)
