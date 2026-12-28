"""Writing and reading the log: who may change what, what the audit trail records, and
the numbers the analysis page shows (SPEC §6, §7)."""

from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.utils import timezone

from accounts.models import Role
from audit.models import AuditEvent
from logbook import services
from logbook.models import LogEntry, TestRules


@pytest.fixture
def make_entry(member, entry_data):
    def make(author=member, results=(), **changes):
        return services.create_entry(author, entry_data(**changes), results=results)

    return make


# --- create ---------------------------------------------------------------------------


def test_a_member_creates_an_entry_with_results_and_a_measurement(
    member, entry_data, cap, mtype, new_events
):
    entry = services.create_entry(
        member,
        entry_data(type="test", is_flight=True),
        results=[(cap("fs"), "success"), (cap("to"), "partial")],
        measurements=[(mtype("failsafe_reaction"), Decimal("3.2"))],
        info=[("Wind", "4", "m/s"), ("", "", "")],
    )

    entry.refresh_from_db()
    assert entry.author == member and entry.is_flight
    assert {r.capability.key: r.result for r in entry.results.all()} == {
        "fs": "success",
        "to": "partial",
    }
    assert [(m.type.code, m.value) for m in entry.measurements.all()] == [
        ("failsafe_reaction", Decimal("3.200"))
    ]
    assert [(i.key, i.value, i.unit) for i in entry.info_rows.all()] == [("Wind", "4", "m/s")]
    (event,) = new_events()
    assert event.action == "log.create" and event.actor == member
    assert event.after["results"] == {"fs": "success", "to": "partial"}
    assert event.after["measurements"] == [{"type": "failsafe_reaction", "value": "3.2"}]
    assert "search_text" not in event.after


def test_a_viewer_cannot_create(viewer, entry_data, new_events):
    with pytest.raises(PermissionDenied):
        services.create_entry(viewer, entry_data())

    assert new_events() == []


def test_a_title_is_required_and_trimmed(member, entry_data):
    with pytest.raises(ValidationError):
        services.create_entry(member, entry_data(title="   "))

    assert services.create_entry(member, entry_data(title="  Hi  ")).title == "Hi"


def test_results_and_measurements_belong_to_test_entries(
    member, entry_data, cap, mtype, new_events
):
    with pytest.raises(ValidationError):
        services.create_entry(member, entry_data(type="decision"), results=[(cap("fs"), "success")])
    with pytest.raises(ValidationError):
        services.create_entry(
            member, entry_data(type="issue"), measurements=[(mtype("lap_time"), 40)]
        )
    with pytest.raises(ValidationError):
        services.create_entry(member, entry_data(type="change", is_flight=True))

    assert new_events() == []


def test_a_retired_type_cannot_be_chosen_for_a_new_row(member, entry_data, mtype):
    kind = mtype("lap_time")
    kind.retired_at = timezone.now()
    kind.save()

    with pytest.raises(ValidationError):
        services.create_entry(member, entry_data(), measurements=[(kind, 40)])


@pytest.mark.parametrize("value", ["-1", "abc", "NaN", "Infinity", "1.2345", "1000000000"])
def test_a_measurement_value_must_be_a_plain_number(member, entry_data, mtype, value):
    with pytest.raises(ValidationError):
        services.create_entry(member, entry_data(), measurements=[(mtype("lap_time"), value)])


def test_two_results_for_one_capability_are_refused(member, entry_data, cap):
    with pytest.raises(ValidationError):
        services.create_entry(
            member, entry_data(), results=[(cap("fs"), "success"), (cap("fs"), "failed")]
        )


def test_too_many_rows_are_refused(member, entry_data):
    with pytest.raises(ValidationError):
        services.create_entry(member, entry_data(), info=[(f"k{n}", "v", "") for n in range(21)])


def test_the_text_is_capped(member, entry_data):
    with pytest.raises(ValidationError):
        services.create_entry(member, entry_data(text="x" * 20_001))


def test_the_language_is_detected_unless_the_author_chooses(member, entry_data):
    turkish = services.create_entry(member, entry_data(title="Uçuş testi", text=""))
    english = services.create_entry(member, entry_data(title="Bench test", text="All fine"))
    forced = services.create_entry(member, entry_data(title="Uçuş testi", lang="en"))

    assert (turkish.lang, english.lang, forced.lang) == ("tr", "en", "en")
    assert forced.lang_manual and not turkish.lang_manual


def test_search_text_is_folded(member, entry_data):
    entry = services.create_entry(member, entry_data(title="Uçuş İzni", text="Işık"))

    assert "ucus izni" in entry.search_text and "isik" in entry.search_text


# --- edit -------------------------------------------------------------------------------


def test_the_author_edits_their_entry_and_audit_records_only_what_changed(
    make_entry, member, entry_data, cap, new_events
):
    entry = make_entry(type="test", results=[(cap("to"), "partial")])
    before = new_events()

    services.update_entry(
        member,
        entry.pk,
        entry_data(type="test", title="Failsafe bench test 2"),
        results=[(cap("to"), "partial"), (cap("fs"), "failed")],
    )

    (event,) = new_events()[len(before) :]
    assert event.action == "log.edit"
    assert event.before == {"title": "Failsafe bench test", "results": {"to": "partial"}}
    assert event.after == {
        "title": "Failsafe bench test 2",
        "results": {"fs": "failed", "to": "partial"},
    }
    assert event.reason == ""
    entry.refresh_from_db()
    assert entry.updated_by == member


def test_saving_without_changes_writes_nothing(make_entry, member, entry_data, new_events):
    entry = make_entry()
    count = len(new_events())

    services.update_entry(member, entry.pk, entry_data())

    assert len(new_events()) == count


def test_another_member_cannot_edit(make_entry, make_user, entry_data, new_events):
    entry = make_entry()
    other = make_user(Role.MEMBER)
    count = len(new_events())

    with pytest.raises(PermissionDenied):
        services.update_entry(other, entry.pk, entry_data(title="Mine now"), reason="why")

    assert len(new_events()) == count


def test_an_admin_edits_anyone_but_must_say_why(make_entry, admin_user, entry_data, new_events):
    entry = make_entry()

    with pytest.raises(ValidationError):
        services.update_entry(admin_user, entry.pk, entry_data(title="Fixed"))
    services.update_entry(admin_user, entry.pk, entry_data(title="Fixed"), reason="Typo")

    event = new_events()[-1]
    assert event.action == "log.edit" and event.reason == "Typo" and event.actor == admin_user


def test_an_author_who_is_also_an_admin_needs_no_reason(make_user, entry_data):
    boss = make_user(Role.ADMIN)
    entry = services.create_entry(boss, entry_data())

    services.update_entry(boss, entry.pk, entry_data(title="Changed"))

    entry.refresh_from_db()
    assert entry.title == "Changed"


def test_a_demoted_author_loses_the_right_to_edit(make_entry, member, entry_data):
    entry = make_entry()
    member.role = Role.VIEWER
    member.save()

    with pytest.raises(PermissionDenied):
        services.update_entry(member, entry.pk, entry_data(title="Late"))


def test_a_deactivated_author_cannot_edit_or_delete(make_entry, member, entry_data):
    entry = make_entry()
    member.is_active = False
    member.save()

    with pytest.raises(PermissionDenied):
        services.update_entry(member, entry.pk, entry_data(title="Late"))
    with pytest.raises(PermissionDenied):
        services.delete_entry(member, entry.pk, "x")


def test_a_seeded_entry_has_no_author_so_only_admins_edit_it(member, admin_user, entry_data):
    seeded = LogEntry.objects.create(
        date=date(2026, 11, 29), type="change", title="Capella", author_label="Claude (from chat)"
    )

    with pytest.raises(PermissionDenied):
        services.update_entry(member, seeded.pk, entry_data(), reason="x")
    services.update_entry(admin_user, seeded.pk, entry_data(), reason="Cleaning up")


def test_children_are_updated_in_place(make_entry, member, entry_data, cap, mtype):
    entry = make_entry()
    services.update_entry(
        member,
        entry.pk,
        entry_data(type="test"),
        results=[(cap("fs"), "failed")],
        measurements=[(mtype("lap_time"), 41), (mtype("lap_time"), 42)],
    )
    result = entry.results.get()
    first = entry.measurements.get(order=0)

    services.update_entry(
        member,
        entry.pk,
        entry_data(type="test"),
        results=[(cap("fs"), "success")],
        measurements=[(mtype("lap_time"), 40)],
    )

    result.refresh_from_db()
    first.refresh_from_db()
    assert result.result == "success" and first.value == Decimal("40.000")
    assert entry.measurements.count() == 1


def test_changing_the_type_away_from_test_removes_results_and_says_so(
    make_entry, member, entry_data, cap, mtype, new_events
):
    entry = make_entry(type="test", is_flight=True, results=[(cap("to"), "partial")])
    services.update_entry(
        member,
        entry.pk,
        entry_data(type="test", is_flight=True),
        results=[(cap("fs"), "success")],
        measurements=[(mtype("lap_time"), 40)],
    )

    services.update_entry(member, entry.pk, entry_data(type="decision"))

    assert not entry.results.exists() and not entry.measurements.exists()
    entry.refresh_from_db()
    assert entry.is_flight is False
    event = new_events()[-1]
    assert event.before["results"] == {"fs": "success"} and event.after["results"] == {}
    assert event.before["is_flight"] is True and event.after["is_flight"] is False


def test_an_old_entry_keeps_a_retired_type_it_already_has(
    make_entry, member, entry_data, mtype, cap
):
    entry = make_entry(type="test", results=[(cap("to"), "success")])
    services.update_entry(
        member,
        entry.pk,
        entry_data(type="test"),
        results=[(cap("to"), "success")],
        measurements=[(mtype("lap_time"), 40)],
    )
    kind = mtype("lap_time")
    kind.retired_at = timezone.now()
    kind.save()

    services.update_entry(
        member,
        entry.pk,
        entry_data(type="test", title="Renamed"),
        results=[(cap("to"), "success")],
        measurements=[(kind, 40)],
    )

    assert entry.measurements.count() == 1
    with pytest.raises(ValidationError):  # but it cannot be added to another entry
        services.create_entry(
            member,
            entry_data(type="test"),
            results=[(cap("to"), "success")],
            measurements=[(kind, 40)],
        )


def test_a_manual_language_survives_an_edit(member, entry_data):
    entry = services.create_entry(member, entry_data(title="Bench", lang="tr"))

    services.update_entry(member, entry.pk, entry_data(title="Bench 2", lang=""))
    entry.refresh_from_db()
    assert entry.lang == "tr"  # "" detects only while the author has not chosen


def test_an_edit_recomputes_the_search_text(make_entry, member, entry_data):
    entry = make_entry()

    services.update_entry(member, entry.pk, entry_data(title="Gövde testi"))

    entry.refresh_from_db()
    assert "govde" in entry.search_text and "failsafe" not in entry.search_text.split()[0]


def test_a_deleted_entry_cannot_be_edited(make_entry, member, entry_data):
    entry = make_entry()
    services.delete_entry(member, entry.pk, "Duplicate")

    with pytest.raises(ValidationError):
        services.update_entry(member, entry.pk, entry_data())


# --- delete -----------------------------------------------------------------------------


def test_delete_is_soft_and_needs_a_reason(make_entry, member, new_events):
    entry = make_entry()

    with pytest.raises(ValidationError):
        services.delete_entry(member, entry.pk, "  ")
    services.delete_entry(member, entry.pk, "Duplicate of another entry")

    entry.refresh_from_db()
    assert entry.deleted_at and entry.deleted_by == member
    assert LogEntry.objects.live().count() == 0 and LogEntry.objects.count() == 1
    event = new_events()[-1]
    assert event.action == "log.delete" and event.reason == "Duplicate of another entry"
    assert event.after is None and event.before["title"] == entry.title


def test_only_the_author_or_an_admin_deletes(make_entry, make_user, admin_user):
    entry = make_entry()
    other = make_user(Role.MEMBER)

    with pytest.raises(PermissionDenied):
        services.delete_entry(other, entry.pk, "x")
    services.delete_entry(admin_user, entry.pk, "Cleaning up")


# --- defaults -----------------------------------------------------------------------------


def test_defaults_use_the_last_type_subteam_and_configuration(
    member, make_entry, entry_data, imported, cap
):
    member.subteam = "avionics"
    member.save()
    make_entry(type="test", configuration="Rev C", results=[(cap("fs"), "success")])
    make_entry(type="decision", configuration="")

    defaults = services.entry_defaults(member)

    assert defaults["date"] == timezone.localdate()
    assert defaults["type"] == "decision"  # the last one used
    assert defaults["subteam"] == "avionics"
    assert defaults["configuration"] == "Rev C"  # the last test's


def test_defaults_take_the_context_and_ignore_what_is_not_valid(member, imported, cap):
    defaults = services.entry_defaults(member, type="issue", node="F10", capability="fs")

    assert defaults["type"] == "issue" and defaults["node"].key == "F10"
    assert services.entry_defaults(member, capability="fs")["type"] == "test"
    bad = services.entry_defaults(member, type="<script>", node="nope", capability="nope")
    assert bad["type"] == "test" and bad["node"] is None and bad["capability"] is None


# --- measurement types and the rule ----------------------------------------------------------


def test_an_admin_manages_measurement_types(admin_user, new_events):
    kind = services.add_measurement_type(admin_user, "Cruise_Speed", "Cruise speed", "m/s", 7)
    services.edit_measurement_type(admin_user, kind.pk, "Cruise airspeed", "m/s", 7)
    services.retire_measurement_type(admin_user, kind.pk)
    services.retire_measurement_type(admin_user, kind.pk)  # again: nothing
    services.restore_measurement_type(admin_user, kind.pk)

    assert [e.action for e in new_events()] == [
        "measurement_type.create",
        "measurement_type.edit",
        "measurement_type.retire",
        "measurement_type.restore",
    ]
    kind.refresh_from_db()
    assert kind.code == "cruise_speed" and kind.label == "Cruise airspeed"
    assert kind.retired_at is None


def test_members_cannot_manage_types_or_the_rule(member):
    with pytest.raises(PermissionDenied):
        services.add_measurement_type(member, "x_y", "X", "m")
    with pytest.raises(PermissionDenied):
        services.set_verified_streak(member, 5, "why")


@pytest.mark.parametrize("code", ["", "A", "1abc", "has space", "x" * 41, "a-b"])
def test_a_bad_code_is_refused(admin_user, code):
    with pytest.raises(ValidationError):
        services.add_measurement_type(admin_user, code, "Label", "s")


def test_a_duplicate_code_or_name_is_refused(admin_user):
    with pytest.raises(ValidationError):
        services.add_measurement_type(admin_user, "lap_time", "Another", "s")
    with pytest.raises(ValidationError):
        services.add_measurement_type(admin_user, "lap_two", "lap TIME", "s")


def test_the_verified_rule_changes_with_a_reason_and_a_range(admin_user, new_events):
    with pytest.raises(ValidationError):
        services.set_verified_streak(admin_user, 5, " ")
    for bad in (0, 21, "x"):
        with pytest.raises(ValidationError):
            services.set_verified_streak(admin_user, bad, "why")
    services.set_verified_streak(admin_user, 5, "Judges expect five")
    services.set_verified_streak(admin_user, 5, "again")  # no change, no event

    (event,) = new_events()
    assert event.action == "analysis.rule_change" and event.reason == "Judges expect five"
    assert (event.before, event.after) == ({"verified_streak": 3}, {"verified_streak": 5})
    assert TestRules.objects.get(pk=1).verified_streak == 5


# --- reading ---------------------------------------------------------------------------------


def results_for(member, entry_data, cap, *runs):
    """runs: (date, {capability key: result}) in any order."""
    for day, results in runs:
        services.create_entry(
            member,
            entry_data(type="test", date=day),
            results=[(cap(k), r) for k, r in results.items()],
        )


def test_the_latest_result_is_by_entry_date_then_creation(member, entry_data, cap):
    results_for(
        member,
        entry_data,
        cap,
        (date(2026, 12, 5), {"fs": "failed"}),
        (date(2026, 12, 3), {"fs": "success"}),  # typed later, happened earlier
        (date(2026, 12, 5), {"fs": "partial"}),  # same day, created later: wins
    )

    assert services.latest_capability_results(["fs", "to"]) == {"fs": "partial"}


def test_a_deleted_entry_no_longer_counts(member, entry_data, cap):
    results_for(member, entry_data, cap, (date(2026, 12, 3), {"fs": "success"}))
    newest = services.create_entry(
        member, entry_data(type="test", date=date(2026, 12, 5)), results=[(cap("fs"), "failed")]
    )

    services.delete_entry(member, newest.pk, "Wrong aircraft")

    assert services.latest_capability_results(["fs"]) == {"fs": "success"}


def test_changing_an_older_entrys_date_moves_its_result(member, entry_data, cap):
    old = services.create_entry(
        member, entry_data(type="test", date=date(2026, 12, 1)), results=[(cap("fs"), "failed")]
    )
    results_for(member, entry_data, cap, (date(2026, 12, 3), {"fs": "success"}))
    assert services.latest_capability_results(["fs"]) == {"fs": "success"}

    services.update_entry(
        member,
        old.pk,
        entry_data(type="test", date=date(2026, 12, 9)),
        results=[(cap("fs"), "failed")],
    )

    assert services.latest_capability_results(["fs"]) == {"fs": "failed"}


def test_stats_count_attempts_rate_streak_and_dates(member, entry_data, cap):
    S, P, F = "success", "partial", "failed"
    for n, result in enumerate([F, S, S, P, S, S], start=1):
        results_for(member, entry_data, cap, (date(2026, 12, n), {"fs": result}))

    stat = next(s for s in services.capability_stats() if s.capability.key == "fs")

    assert (stat.attempts, stat.successes, stat.partials, stat.failures) == (6, 4, 1, 1)
    assert stat.rate == 67  # partials are attempts, not successes
    assert stat.streak == 2  # the partial ended the earlier run
    assert stat.first_success == date(2026, 12, 2) and stat.last_attempt == date(2026, 12, 6)
    assert stat.last_result == "success" and not stat.verified


def test_a_capability_never_tried_has_no_rate(imported):
    stat = next(s for s in services.capability_stats() if s.capability.key == "vid")

    assert (stat.attempts, stat.rate, stat.streak, stat.first_success) == (0, None, 0, None)
    assert not stat.tried and not stat.verified


@pytest.mark.parametrize("needed, verified", [(1, True), (3, True), (4, False), (5, False)])
def test_verified_follows_the_rule(member, entry_data, cap, admin_user, needed, verified):
    for n in range(1, 4):
        results_for(member, entry_data, cap, (date(2026, 12, n), {"to": "success"}))
    services.set_verified_streak(admin_user, needed, "Team decision") if needed != 3 else None

    stat = next(s for s in services.capability_stats() if s.capability.key == "to")

    assert stat.verified is verified


def test_the_summary(member, entry_data, cap):
    results_for(
        member,
        entry_data,
        cap,
        (date(2026, 12, 1), {"to": "success", "fs": "failed"}),
        (date(2026, 12, 2), {"to": "success"}),
    )

    s = services.summary(services.capability_stats())

    assert (s.tests, s.attempts, s.successes, s.rate) == (2, 3, 2, 67)
    assert (s.last_succeeded, s.capabilities) == (1, 10)


def test_node_progress_reaches_done_when_the_capabilities_pass(member, entry_data, cap, imported):
    from arch.models import Node
    from arch.services import node_progress
    from progress.models import Item

    node = Node.objects.get(key="fs")  # LA failsafe manager, linked to the `fs` capability
    linked = set(node.capabilities.values_list("key", flat=True))
    assert linked == {"fs"}
    from progress import services as rail

    for item in Item.objects.live().filter(node=node):
        rail.tick(member, item.pk)
    assert node_progress([node])[node.pk].status != "done"  # the capability has no result yet

    results_for(member, entry_data, cap, (date(2026, 12, 5), {"fs": "success"}))

    assert node_progress([node])[node.pk].status == "done"


def test_the_week_runs_monday_to_sunday_local(member, entry_data, cap):
    results_for(
        member,
        entry_data,
        cap,
        (date(2026, 12, 6), {"to": "success"}),  # Sunday
        (date(2026, 12, 7), {"to": "failed", "fs": "partial"}),  # Monday
    )
    services.create_entry(member, entry_data(date=date(2026, 12, 8), type="issue", title="Servo"))

    sunday_week = services.this_week(date(2026, 12, 6))
    monday_week = services.this_week(date(2026, 12, 7))

    assert (sunday_week.start, sunday_week.tests, sunday_week.passed) == (date(2026, 11, 30), 1, 1)
    assert (monday_week.start, monday_week.tests) == (date(2026, 12, 7), 1)
    assert (monday_week.failed, monday_week.partial, monday_week.passed) == (1, 1, 0)
    assert monday_week.issues == 1


# --- filters -----------------------------------------------------------------------------------


@pytest.fixture
def several(member, make_user, entry_data, cap):
    other = make_user(Role.MEMBER)
    a = services.create_entry(
        member,
        entry_data(type="test", title="Uçuş testi", date=date(2026, 12, 1)),
        results=[(cap("to"), "success")],
    )
    b = services.create_entry(
        other, entry_data(title="Servo issue", type="issue", date=date(2026, 12, 3))
    )
    c = LogEntry.objects.create(
        date=date(2026, 11, 29), type="change", title="Capella", author_label="Claude", lang="tr"
    )
    return a, b, c, other


def titles(data):
    return [e.title for e in services.filter_entries(data)]


def test_filters_by_each_field(several, member):
    a, b, c, other = several

    assert titles({}) == ["Servo issue", "Uçuş testi", "Capella"]
    assert titles({"type": "issue"}) == ["Servo issue"]
    assert titles({"author": other.pk}) == ["Servo issue"]
    assert titles({"author": "imported"}) == ["Capella"]
    assert titles({"lang": "tr"}) == ["Uçuş testi", "Capella"]
    assert titles({"capability": "to"}) == ["Uçuş testi"]
    assert titles({"date_from": date(2026, 12, 2)}) == ["Servo issue"]
    assert titles({"date_to": date(2026, 11, 30)}) == ["Capella"]
    assert titles({"type": "test", "lang": "tr", "author": member.pk}) == ["Uçuş testi"]


def test_search_is_turkish_folded_and_words_are_anded(several):
    assert titles({"q": "ucus"}) == ["Uçuş testi"]
    assert titles({"q": "UÇUŞ TESTİ"}) == ["Uçuş testi"]
    assert titles({"q": "servo issue"}) == ["Servo issue"]
    assert titles({"q": "servo ucus"}) == []


def test_search_is_bounded(several):
    assert services.search_words("a " * 50) == ["a"] * 8
    assert len(services.search_words("x" * 10_000)[0]) == 100
    assert titles({"q": "x" * 10_000}) == []


def test_a_deleted_entry_is_not_listed(several, member):
    a, *_ = several
    services.delete_entry(member, a.pk, "Wrong")

    assert "Uçuş testi" not in titles({})
    assert AuditEvent.objects.filter(action="log.delete").exists()


# --- a test entry needs a result (rule 10: here, not only in the form) --------------------


def test_a_test_entry_needs_at_least_one_result(member, entry_data, cap, new_events):
    with pytest.raises(ValidationError, match="at least one result"):
        services.create_entry(member, entry_data(type="test"))
    assert not LogEntry.objects.filter(title="Failsafe bench test").exists()
    assert new_events() == []
    # other types need none, and a test entry with one is fine
    services.create_entry(member, entry_data(type="decision"))
    services.create_entry(member, entry_data(type="test"), results=[(cap("fs"), "partial")])


def test_an_update_cannot_leave_a_test_entry_without_results(member, entry_data, cap):
    entry = services.create_entry(member, entry_data(type="test"), results=[(cap("fs"), "success")])

    with pytest.raises(ValidationError, match="at least one result"):
        services.update_entry(
            member, entry.pk, entry_data(type="test", title="Changed"), results=[]
        )

    entry.refresh_from_db()
    assert entry.title == "Failsafe bench test" and entry.results.count() == 1
    # turning it into another type is how results go away
    services.update_entry(member, entry.pk, entry_data(type="decision"))
    assert not entry.results.exists()


def test_an_entry_cannot_happen_in_the_future(member, entry_data, new_events):
    """It would stay "the latest" for the rule checks until that day (D72)."""
    today = timezone.localdate()
    entry = services.create_entry(member, entry_data(date=today))
    start = len(new_events())

    with pytest.raises(ValidationError, match="in the future"):
        services.create_entry(member, entry_data(date=today + timedelta(days=1)))
    with pytest.raises(ValidationError, match="in the future"):
        services.update_entry(member, entry.pk, entry_data(date=today + timedelta(days=1)))

    entry.refresh_from_db()
    assert entry.date == today and len(new_events()) == start


def test_today_is_the_day_in_cyprus(member, entry_data, monkeypatch):
    """Half past midnight there is still yesterday in UTC."""
    at = datetime(2026, 12, 28, 22, 30, tzinfo=UTC)
    monkeypatch.setattr(timezone, "now", lambda: at)
    services.create_entry(member, entry_data(date=date(2026, 12, 29)))
    with pytest.raises(ValidationError, match="in the future"):
        services.create_entry(member, entry_data(date=date(2026, 12, 30)))
