"""The log as the timeline component (DESIGN.md §5, "Timeline"): entries grouped by the day
they happened (entry date, not typing time), newest first."""

from dataclasses import dataclass

from django.utils import timezone

from audit.timeline import Day
from core.dates import day_label


@dataclass
class EntryDay(Day):
    """A day of entries: the count is of entries, and the line says "entry"/"entries"."""

    noun: tuple = ("entry", "entries")

    @property
    def count(self) -> int:
        return len(self.items)


def entry_days(entries, today=None) -> list[EntryDay]:
    today = today or timezone.localdate()
    days: list[EntryDay] = []
    for entry in entries:
        if not days or days[-1].date != entry.date:
            label, sub = day_label(entry.date, today)
            days.append(EntryDay(entry.date, label, sub))
        days[-1].items.append(entry)
    return days
