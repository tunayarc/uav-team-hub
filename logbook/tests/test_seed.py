"""import_seed brings in the prototype's seven log entries once, and leaves edits alone."""

import copy
import io
import json
from pathlib import Path

import pytest
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.utils import timezone

from logbook import services
from logbook.models import CapabilityResult, LogEntry
from logbook.seed import LogSeedError, apply, parse

SEED_FILE = Path(settings.BASE_DIR) / "data" / "seed_state.json"


@pytest.fixture
def seed_log():
    return json.loads(SEED_FILE.read_text(encoding="utf-8"))["log"]


def run():
    out = io.StringIO()
    call_command("import_seed", str(SEED_FILE), stdout=out)
    return out.getvalue()


def test_the_seven_entries_arrive_with_their_authors_as_text(imported, new_events):
    out = run()

    entries = LogEntry.objects.live()
    assert entries.count() == 7 and "Log: added 7 entries" in out
    assert all(e.author is None for e in entries)
    assert set(entries.values_list("author_label", flat=True)) == {
        "Claude (from chat)",
        "Tunay (via Claude)",
    }
    first = LogEntry.objects.get(seed_key="l1")
    assert (first.title, first.type, first.lang) == ("Capella projesi başlatıldı", "change", "tr")
    assert timezone.localtime(first.created_at).strftime("%Y-%m-%d %H:%M") == "2026-11-29 12:00"
    events = [e for e in new_events() if e.action == "log.create"]
    assert len(events) == 7
    assert events[0].actor_id is None and events[0].after["source"] == "seed"


def test_links_to_the_model_are_resolved(imported):
    run()

    links = dict(LogEntry.objects.filter(node__isnull=False).values_list("seed_key", "node__key"))
    assert links == {"l4": "mis", "l5": "oa10", "l7": "F1"}


def test_the_languages_come_from_the_file_and_stay(imported):
    run()

    l7 = LogEntry.objects.get(seed_key="l7")
    assert l7.lang == "en" and l7.lang_manual  # it contains "İHA" but the file says en
    assert LogEntry.objects.filter(lang="tr").count() == 5


def test_a_second_run_changes_nothing(imported, new_events):
    run()
    count = len(new_events())

    out = run()

    assert "Log: added 0 entries; already there 7" in out
    assert len(new_events()) == count and LogEntry.objects.count() == 7


def test_an_entry_edited_in_the_app_is_not_overwritten(imported, admin_user):
    run()
    entry = LogEntry.objects.get(seed_key="l3")
    services.update_entry(
        admin_user,
        entry.pk,
        {
            "date": entry.date,
            "type": entry.type,
            "title": "Edited by the team",
            "text": entry.text,
            "configuration": "",
            "node": None,
            "subteam": "",
            "lang": "",
            "is_flight": False,
        },
        reason="Correcting the title",
    )

    run()

    assert LogEntry.objects.get(seed_key="l3").title == "Edited by the team"


def test_without_the_model_the_seed_says_to_import_it_and_writes_nothing(db):
    with pytest.raises(CommandError, match="import_model"):
        call_command("import_seed", str(SEED_FILE))

    assert LogEntry.objects.count() == 0


def test_an_unknown_element_aborts_before_anything_is_written(imported, seed_log):
    bad = copy.deepcopy(seed_log)
    bad[6]["ref"] = "no_such_node"

    with pytest.raises(LogSeedError, match="no_such_node"):
        apply(bad)

    assert LogEntry.objects.count() == 0


@pytest.mark.parametrize(
    "change",
    [
        {"id": "x1"},
        {"id": "l1; drop"},
        {"d": "yesterday"},
        {"type": "chat"},
        {"title": "  "},
        {"title": "x" * 201},
        {"text": "x" * 20_001},
        {"by": ""},
        {"by": "x" * 201},
        {"lang": "de"},
        {"res": {"nope": 3}},
        {"res": {"to": 7}},
        {"res": {"to": True}},
        {"res": []},
    ],
)
def test_each_bad_value_is_refused(imported, seed_log, change):
    entries = copy.deepcopy(seed_log)
    entries[0].update(change)

    with pytest.raises(LogSeedError):
        parse(entries)


def test_a_duplicate_id_is_refused(imported, seed_log):
    with pytest.raises(LogSeedError, match="twice"):
        parse([seed_log[0], seed_log[0]])


def test_results_use_the_prototypes_codes_on_a_test_entry(imported, seed_log):
    entries = copy.deepcopy(seed_log)
    entries[0].update(type="test", res={"to": 3, "fs": 2, "land": 1})

    apply(entries)

    got = dict(
        CapabilityResult.objects.filter(entry__seed_key="l1").values_list(
            "capability__key", "result"
        )
    )
    assert got == {"to": "success", "fs": "partial", "land": "failed"}


def test_results_on_another_type_are_refused(imported, seed_log):
    entries = copy.deepcopy(seed_log)
    entries[0]["res"] = {"to": 3}

    with pytest.raises(LogSeedError, match="test entry"):
        parse(entries)


def test_the_real_file_also_ticks_the_rail(imported):
    from progress.models import Item

    run()

    assert Item.objects.filter(checked_at__isnull=False).count() == 13


def test_a_historic_test_entry_without_results_is_imported_with_a_warning(imported, caplog):
    from logbook import seed

    entry = {
        "id": "l90",
        "d": "2026-12-01",
        "type": "test",
        "title": "Old bench test",
        "by": "Someone",
        "text": "",
    }
    with caplog.at_level("WARNING", logger="logbook.seed"):
        result = seed.apply([entry])

    assert result.created == ["l90"] and len(result.warnings) == 1
    assert "l90" in caplog.text


def test_a_seed_entry_cannot_happen_in_the_future(imported):
    from logbook import seed

    entry = {"id": "l91", "d": "2199-01-01", "type": "issue", "title": "Later", "by": "Someone"}
    with pytest.raises(seed.LogSeedError, match="in the future"):
        seed.apply([entry])
