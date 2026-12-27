import json

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from audit.actions import Action
from progress.models import Item, Origin
from progress.seed import SeedFileError, apply


def test_seed_ticks_the_thirteen_items_once(imported, new_events):
    call_command("import_seed", "data/seed_state.json")
    events = [e for e in new_events() if e.action == Action.PROGRESS_TICK]

    ticked = Item.objects.filter(checked_at__isnull=False)
    assert ticked.count() == 13
    assert all(i.checked_by is None for i in ticked)
    p0b = Item.objects.get(key="p0b")
    assert timezone.localtime(p0b.checked_at).strftime("%Y-%m-%d %H:%M") == "2026-12-05 12:00"
    assert len(events) == 13
    assert events[0].after["source"] == "seed"

    call_command("import_seed", "data/seed_state.json")
    assert len(new_events()) == 13 + 7 + 8 + 10  # ticks, log entries, parts and units: once


def test_seed_never_unticks_or_overwrites(imported, member):
    when = timezone.now()
    Item.objects.filter(key="p0c").update(checked_at=when, checked_by=member)

    apply({"checks": {"p0c": "2026-11-30"}})

    item = Item.objects.get(key="p0c")
    assert (item.checked_at, item.checked_by) == (when, member)


def test_unknown_keys_are_skipped(imported):
    result = apply({"checks": {"nope": "2026-11-30", "p0c": "2026-11-30"}})
    assert (result.unknown, result.ticked) == (["nope"], ["p0c"])


def test_bad_date_writes_nothing(imported):
    with pytest.raises(SeedFileError):
        apply({"checks": {"p0c": "2026-11-30", "p0d": "yesterday"}})
    assert not Item.objects.filter(checked_at__isnull=False).exists()


def test_extra_items_need_an_actor_and_are_added_once(imported, admin_user, new_events):
    data = {"extra": [{"id": "x1", "p": "p1", "t": "Bench-test the ESC"}]}
    with pytest.raises(SeedFileError, match="--actor"):
        apply(data)

    apply(data, actor=admin_user)
    apply(data, actor=admin_user)

    [item] = Item.objects.filter(origin=Origin.TEAM)
    assert (item.text, item.created_by, item.key) == ("Bench-test the ESC", admin_user, None)
    assert [e.action for e in new_events()] == [Action.PROGRESS_ITEM_ADD]


def test_command_refuses_a_broken_file(imported, tmp_path):
    path = tmp_path / "seed.json"
    path.write_text(json.dumps([1, 2]), encoding="utf-8")
    with pytest.raises(CommandError, match="Nothing was imported"):
        call_command("import_seed", str(path))
