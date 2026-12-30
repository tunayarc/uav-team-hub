from datetime import timedelta
from decimal import Decimal

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from arch.models import Capability
from audit.models import AuditEvent
from logbook import services as log
from logbook.models import MeasurementType
from rules.models import RulebookVersion, RuleCheck, ScoreFormula
from score import flights, page, scenarios, services
from score.models import BaseValue, Scenario, ScenarioValue
from score.values import own_values

pytestmark = pytest.mark.django_db

OURS = {"box": "50", "setup1": "160", "setup2": "200", "mass": "2000", "payload": "1600"}
OURS |= {"time1": "80", "time2": "200", "drop_4x4": "1", "drop_2x2": "2", "video": "8"}
FIELD = {"box": "40", "setup": "120", "mass": "1500", "payload": "2000", "time1": "60"}
FIELD |= {"time2": "150", "drop_4x4": "0.5", "drop_2x2": "0.5"}


def today():
    return timezone.localdate()


@pytest.fixture
def member(client, make_user):
    user = make_user(Role.MEMBER)
    client.force_login(user)
    return user


@pytest.fixture
def estimates(member):
    for quantity, value in (OURS | {"autonomous": "1"}).items():
        services.set_estimate(member, quantity, value)


@pytest.fixture
def flight(admin, model):
    def make(*, results=None, days=0, **measured):
        results = {"fs": "success"} if results is None else results
        data = {"date": today() - timedelta(days=days), "type": "test", "title": "Field day"}
        rows = []
        for code, value in measured.items():
            rows.append((MeasurementType.objects.get(code=code), value))
        pairs = [(Capability.objects.get(key=key), result) for key, result in results.items()]
        return log.create_entry(admin, data | {"is_flight": True}, pairs, rows)

    return make


def scored(rulebook, entry_pk):
    """The score of one flight against the typical field."""
    entry = flights.flight_entries(today()).get(pk=entry_pk)
    current = scenarios.from_current(own_values(today()))
    formula = ScoreFormula.objects.get(version=rulebook)
    field = scenarios.from_preset(page.base_values(), "typical")
    one = flights.read(entry, current)
    return flights.score(formula, one, field, scenarios.limits_for(rulebook))


GOOD = {"task1_time": "80", "setup_time": "160"}
ALL_GOOD = {"f8": "success", "to": "success", "land": "success"}


def test_a_logged_success_has_no_note(rulebook, estimates, flight):
    made = flight(results=ALL_GOOD, **GOOD)

    (task,) = scored(rulebook, made.pk)["tasks"]

    assert task["name"] == "Task 1" and not task["failed"] and not task["at_least"]
    assert task["notes"] == [] and float(task["points"]) > 0


def test_what_was_not_logged_is_not_failed(rulebook, estimates, flight):
    good = scored(rulebook, flight(results=ALL_GOOD, **GOOD).pk)["tasks"][0]

    bare = scored(rulebook, flight(**GOOD).pk)["tasks"][0]

    assert bare["points"] == good["points"] and not bare["failed"]
    text = " ".join(bare["notes"])
    assert "Success not logged" in text and "Take-off and landing not logged" in text
    assert "with a manual one" in text


def test_partial_is_not_a_failure(rulebook, estimates, flight):
    made = flight(results={"f8": "partial", "to": "success"}, **GOOD)

    (task,) = scored(rulebook, made.pk)["tasks"]

    assert not task["failed"] and float(task["points"]) > 0
    assert "Logged as partial" in task["notes"][0] and "Landing not logged" in task["notes"][1]


@pytest.mark.parametrize(
    ("results", "measured", "why"),
    [
        ({"f8": "failed"}, {}, "Logged as failed."),
        (ALL_GOOD, {"task1_time": "301"}, "time limit"),
        (ALL_GOOD, {"setup_time": "481"}, "Setup over"),
    ],
)
def test_only_a_logged_failure_gives_0(rulebook, estimates, flight, results, measured, why):
    made = flight(results=results, **(GOOD | measured))

    (task,) = scored(rulebook, made.pk)["tasks"]

    assert task["failed"] and task["points"] == "0.0" and why in task["why"]


def test_a_manual_landing_and_a_missed_detection_count(rulebook, estimates, flight):
    measured = {"task2_time": "200", "setup_time": "200"}
    measured |= {"drop_error_4x4": "1", "drop_error_2x2": "2"}
    good = scored(rulebook, flight(results=ALL_GOOD | {"det": "success"}, **measured).pk)
    worse = ALL_GOOD | {"land": "partial", "det": "failed"}

    bad = scored(rulebook, flight(results=worse, **measured).pk)

    assert float(bad["tasks"][0]["points"]) < 0.7 * float(good["tasks"][0]["points"])


def test_a_flight_without_a_setup_time_is_at_least(rulebook, estimates, flight):
    made = flight(results=ALL_GOOD, task1_time="80")

    (task,) = scored(rulebook, made.pk)["tasks"]

    assert task["at_least"] and not task["failed"]


def test_a_task_2_flight_is_not_zeroed_by_todays_task_1(rulebook, estimates, flight, member):
    services.set_estimate(member, "time1", "400")  # over the limit
    made = flight(results=ALL_GOOD, task2_time="200", setup_time="200")

    (task,) = scored(rulebook, made.pk)["tasks"]

    assert not task["failed"]


def test_deleted_and_untimed_entries_are_no_flights(rulebook, admin, flight):
    flight(setup_time="100")
    gone = flight(**GOOD)
    log.delete_entry(admin, gone.pk, "Wrong")

    assert list(flights.flight_entries(today())) == []


def values(rulebook, ours=OURS, field=FIELD):
    given = scenarios.Given
    mine = scenarios.assumed()
    mine |= {code: given(Decimal(value), "estimate") for code, value in ours.items()}
    mine |= {code: given(Decimal("1"), "estimate") for code in ("autonomous1", "autonomous2")}
    return mine, {code: given(Decimal(value), "manual") for code, value in field.items()}


def save(actor, rulebook, name="Rev B", **changes):
    ours, field = values(rulebook, OURS | changes)
    return services.save_scenario(actor, name, "", rulebook.pk, ours, field)


def total_of(row):
    row = Scenario.objects.prefetch_related("values").get(pk=row.pk)
    formula = ScoreFormula.objects.get(version=row.version)
    return scenarios.judge(formula, *scenarios.stored(row)).headline


def test_a_saved_scenario_never_changes(rulebook, member, flight):
    row = save(member, rulebook)
    assert total_of(row) == "71.4"

    BaseValue.objects.filter(quantity="box", slot="typical").update(value=21)
    flight(results={"f8": "failed"}, **GOOD)
    services.set_estimate(member, "box", "20")
    RuleCheck.objects.filter(measurement_type__code="task1_time").update(limit=70)
    RuleCheck.objects.filter(type="mass_max").update(limit=3000)

    assert total_of(row) == "71.4"
    limits = dict(row.values.filter(side="limit").values_list("quantity", "value"))
    assert (limits["mass_g"], limits["time1_s"]) == (4000, 300)


def test_no_service_changes_a_saved_scenario():
    written = [name for name in dir(services) if "scenario" in name]

    assert sorted(written) == ["delete_scenario", "save_scenario", "scenarios"]


def test_a_draft_and_an_aircraft_over_the_limit_are_refused(rulebook, member):
    with pytest.raises(ValidationError, match="4100 g is over the 4000 g limit"):
        save(member, rulebook, mass="2500")

    RulebookVersion.objects.filter(pk=rulebook.pk).update(
        status="draft", activated_at=None, activated_by=None
    )
    with pytest.raises(ValidationError, match="active or archived"):
        save(member, rulebook)
    assert not Scenario.objects.exists()


def test_names_are_unique_among_live_scenarios(rulebook, member):
    row = save(member, rulebook)
    with pytest.raises(ValidationError, match="already saved"):
        save(member, rulebook, name="rev b")

    services.delete_scenario(member, row.pk, "Wrong payload")

    assert save(member, rulebook).pk != row.pk


def test_saving_and_deleting_are_audited(rulebook, member, new_events):
    row = save(member, rulebook)
    services.delete_scenario(member, row.pk, "Wrong payload")

    events = new_events()
    assert [event.action for event in events] == ["scenario.create", "scenario.delete"]
    assert events[1].reason == "Wrong payload" and events[0].after["name"] == "Rev B"
    row.refresh_from_db()
    assert row.deleted_by == member and row.values.exists()


def test_who_may_delete(rulebook, member, make_user):
    row = save(member, rulebook)
    viewer, other = make_user(Role.VIEWER), make_user(Role.MEMBER)
    for actor in (viewer, other):
        with pytest.raises(PermissionDenied):
            services.delete_scenario(actor, row.pk, "No")
    with pytest.raises(PermissionDenied):
        save(viewer, rulebook, name="Mine")
    with pytest.raises(ValidationError, match="why"):
        services.delete_scenario(member, row.pk, " ")

    services.delete_scenario(make_user(Role.ADMIN), row.pk, "Cleaning up")


@pytest.mark.parametrize(
    ("side", "quantity", "value"),
    [
        ("ours", "box", "0"),
        ("limit", "drop_m", "0"),
        ("field", "setup", "0"),
        ("ours", "task1", "2"),
        ("ours", "video", "11"),
        ("field", "video", "5"),
        ("ours", "box", "-1"),
    ],
)
def test_the_database_refuses_a_wrong_value(rulebook, member, side, quantity, value):
    row = save(member, rulebook)
    ScenarioValue.objects.filter(scenario=row, side=side, quantity=quantity).delete()

    with pytest.raises(IntegrityError), transaction.atomic():
        ScenarioValue.objects.create(
            scenario=row, side=side, quantity=quantity, value=value, origin="manual"
        )


# --- the pages ---------------------------------------------------------------------------------


def form_data(do="try", **changes):
    ours = OURS | {"autonomous1": "1", "autonomous2": "1", "detected": "1", "conduct": "0"}
    ours |= {"task1": "1", "task2": "1", "pole1": "0", "pole2": "0"}
    data = ours | {f"field_{code}": value for code, value in FIELD.items()}
    return data | {"do": do, "name": "Rev B"} | changes


def test_trying_saves_nothing(client, member, rulebook):
    before = AuditEvent.objects.count()

    response = client.post(reverse("score-scenario-new"), form_data())

    assert response.status_code == 200
    assert response.context["judged"].headline == "71.4"
    assert not Scenario.objects.exists() and AuditEvent.objects.count() == before


def test_saving_keeps_where_an_unchanged_value_is_from(client, member, rulebook, estimates):
    typical = {
        f"field_{code}": given.value.normalize()
        for code, given in scenarios.from_preset(page.base_values(), "typical").items()
    }
    data = form_data("save", **{key: f"{value:f}" for key, value in typical.items()})
    data["box"] = "45"

    response = client.post(reverse("score-scenario-new"), data)

    row = Scenario.objects.get()
    assert response.status_code == 302 and response.url == f"/score/scenarios/{row.pk}/"
    origins = {(v.side, v.quantity): v.origin for v in row.values.all()}
    assert origins["ours", "box"] == "manual" and origins["ours", "mass"] == "estimate"
    assert origins["field", "box"] == "assumption" and origins["limit", "mass_g"] == "rulebook"
    assert client.get(response.url).status_code == 200


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"mass": "2500"}, "4100 g is over the 4000 g limit: eliminated"),
        ({"box": "0"}, "divides by it"),
        ({"field_box": ""}, "best value of the others"),
        ({"conduct": "6"}, "0 to 5 points"),
        ({"name": ""}, "Give the scenario a name"),
    ],
)
def test_a_wrong_form_saves_nothing(client, member, rulebook, changes, message):
    response = client.post(reverse("score-scenario-new"), form_data("save", **changes))

    assert response.status_code == 400 and not Scenario.objects.exists()
    assert message in response.content.decode()


def test_a_copy_and_a_flight_start_the_form(client, member, rulebook, flight):
    row = save(member, rulebook)
    made = flight(results={"f8": "failed"}, **GOOD)

    copy = client.get(reverse("score-scenario-new") + f"?from={row.pk}").context["form"]
    flown = client.get(reverse("score-scenario-new") + f"?flight={made.pk}").context["form"]

    assert copy["box"].value() == "50" and copy["field_box"].value() == "40"
    assert flown["time1"].value() == "80" and flown["task1"].value() == "0"


@pytest.mark.parametrize(
    ("role", "read", "trying", "saving"),
    [
        (None, 302, 302, 302),
        (Role.VIEWER, 200, 200, 403),
        (Role.MEMBER, 200, 200, 302),
        (Role.ADMIN, 200, 200, 302),
    ],
)
def test_page_roles(client, make_user, rulebook, role, read, trying, saving):
    theirs = save(make_user(Role.MEMBER), rulebook, name="Theirs")
    if role:
        client.force_login(make_user(role))
    pages = [
        reverse("score-compare"),
        reverse("score-scenario-new"),
        reverse("score-scenario", args=[theirs.pk]),
    ]

    assert [client.get(url).status_code for url in pages] == [read] * 3
    assert client.post(reverse("score-scenario-new"), form_data()).status_code == trying
    assert client.post(reverse("score-scenario-new"), form_data("save")).status_code == saving
    delete = reverse("score-scenario-delete", args=[theirs.pk])
    deleted = client.post(delete, {"reason": "Wrong"})
    expected = {None: 302, Role.VIEWER: 403, Role.MEMBER: 403, Role.ADMIN: 302}
    assert deleted.status_code == expected[role]
    assert Scenario.objects.live().filter(pk=theirs.pk).exists() == (role != Role.ADMIN)


def test_a_missing_reason_is_said_on_the_page(client, member, rulebook):
    row = save(member, rulebook)

    response = client.post(reverse("score-scenario-delete", args=[row.pk]), {}, follow=True)

    assert "Say why this scenario is being deleted." in response.content.decode()
    client.post(reverse("score-scenario-delete", args=[row.pk]), {"reason": "Old"})
    assert client.get(reverse("score-scenario", args=[row.pk])).status_code == 404


def test_the_parts_shown_add_up_to_the_total(client, member, rulebook):
    ours, field = values(rulebook)
    for code, value in {"autonomous1": "0", "pole2": "1", "conduct": "3"}.items():
        ours[code] = scenarios.Given(Decimal(value), "manual")
    row = services.save_scenario(member, "Rough day", "", rulebook.pk, ours, field)

    response = client.get(reverse("score-scenario", args=[row.pk]))

    context, text = response.context, response.content.decode()
    parts = [Decimal(one["points"]) for one in (context["video"], *context["tasks"])]
    total = Decimal(context["judged"].headline)
    assert abs(sum(parts) - Decimal(context["conduct"]) - total) <= Decimal("0.2")  # rounding
    assert "multiplied by 0.7" in text and "takes 10 points off" in text
    assert "Conduct penalty <span>−3.0</span>" in text


def test_compare_uses_one_field_for_all_columns(client, member, rulebook, flight):
    mine = save(member, rulebook)
    ours, field = values(rulebook, field=FIELD | {"box": "20"})
    other = services.save_scenario(member, "Strong box", "", rulebook.pk, ours, field)
    made = flight(results=ALL_GOOD, **GOOD)
    show = f"?show=s{mine.pk}&show=s{other.pk}&show=f{made.pk}&show=s999&show=x"

    typical = client.get(reverse("score-compare") + show).context
    theirs = client.get(reverse("score-compare") + show + f"&against=s{other.pk}").context

    for context in (typical, theirs):
        first, second, third = context["table"]["totals"][0]["cells"]
        assert first["text"] == second["text"] and third["text"] == "Task points only"
    assert typical["table"]["totals"][0]["cells"] != theirs["table"]["totals"][0]["cells"]
    assert theirs["against_words"] == "the field saved in Strong box"
    box = theirs["table"]["terms"][0]
    assert (box["others"], box["basis"]) == ("20 L", "manual")


def test_compare_shows_four_columns_at_most(client, member, rulebook):
    rows = [save(member, rulebook, name=f"S{n}") for n in range(5)]
    show = "&".join(f"show=s{row.pk}" for row in rows)

    context = client.get(f"{reverse('score-compare')}?{show}").context

    assert len(context["columns"]) == 4 and context["too_many"]


def test_the_pages_take_a_fixed_number_of_queries(
    client, member, rulebook, flight, django_assert_max_num_queries
):
    def urls(rows, made):
        show = "&".join([f"show=s{row.pk}" for row in rows] + [f"show=f{made.pk}"])
        return [
            f"{reverse('score-compare')}?{show}",
            reverse("score-scenario", args=[rows[0].pk]),
            f"{reverse('score-scenario-new')}?flight={made.pk}",
        ]

    rows, made = [save(member, rulebook)], flight(results=ALL_GOOD, **GOOD)
    counts = []
    for url in urls(rows, made):
        with django_assert_max_num_queries(40) as first:
            assert client.get(url).status_code == 200
        counts.append(len(first.captured_queries))
    rows += [save(member, rulebook, name=f"S{n}") for n in range(3)]
    for days in range(4):
        flight(results=ALL_GOOD, days=days, **GOOD)

    for url, count in zip(urls(rows, made), counts, strict=True):
        with django_assert_max_num_queries(count):
            client.get(url)


def test_activity_names_the_scenario(client, member, rulebook):
    row = save(member, rulebook)

    text = client.get(reverse("activity")).content.decode()

    assert "scenario Rev B" in text and reverse("score-scenario", args=[row.pk]) in text
