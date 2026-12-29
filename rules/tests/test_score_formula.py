"""The score formula's numbers belong to a rulebook version: import, copy, comparison,
activation, audit and the migration for a V7 that is already active (D82)."""

import copy
import importlib
from decimal import Decimal

import pytest
from django.apps import apps
from django.conf import settings
from django.core.exceptions import ValidationError
from django.urls import reverse

from rules import diff, importer, services, versions
from rules.audit_display import describe_changes
from rules.models import SCORE_FIELDS, SCORE_NUMBERS, RulebookVersion, ScoreFormula

from .test_models import broken

FILE = settings.BASE_DIR / "data/rules/2026-v7.json"
NEXT = {
    "year": 2027,
    "revision": "V1",
    "published_on": None,
    "source_name": "2027_V1.pdf",
    "source_sha256": "cd" * 32,
}
seed = importlib.import_module("rules.migrations.0005_v7_score_formula")


@pytest.fixture
def few(imported):
    data = importer.load(FILE)[0]
    return {**data, "rules": data["rules"][:2]}


def run(actor, data):
    return importer.import_rules(actor, data, file_sha256="ab" * 32)


@pytest.fixture
def v7(few, admin_user):
    version = run(admin_user, few).version
    services.activate_version(admin_user, version.pk, "Season start")
    version.refresh_from_db()
    return version


@pytest.fixture
def draft(v7, admin_user):
    return versions.copy_version(admin_user, v7.pk, NEXT)


def numbers(**changes):
    return {**importer.load(FILE)[0]["score"], **changes}


# --- the table -------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "changes"),
    [
        ("structure_valid", {"structure": "rotary"}),
        ("not_negative", {"pole_penalty": "-1"}),
        ("not_negative", {"task1_box": "-6", "task1_time": "24"}),
        ("factor_range", {"manual_factor": "0"}),
        ("factor_range", {"manual_factor": "1.01"}),
        ("video_adds_up", {"video_max": "100"}),
        ("task1_adds_up", {"task1_time": "21"}),
        ("task2_adds_up", {"task2_drop_2x2": "2"}),
    ],
)
def test_formula_constraints(rows, name, changes):
    version = rows.version()
    broken(
        f"rules_formula_{name}",
        lambda: ScoreFormula.objects.create(version=version, **numbers(**changes)),
    )


def test_weights_with_decimals_add_up_on_every_database(rows):
    fields = numbers(task1_box="6.1", task1_setup="5.9", task1_mass="6.15", task1_time="11.85")
    ScoreFormula.objects.create(version=rows.version(), **fields)


# --- the file --------------------------------------------------------------------------


def test_the_import_writes_the_formula_and_names_it_in_its_event(admin_user, few, new_events):
    version = run(admin_user, few).version
    assert version.score_formula.task2_payload == 20
    assert importer.score_snapshot(version) == few["score"]
    [event] = new_events()
    assert event.after["score"] == few["score"]
    assert run(admin_user, few).nothing


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda data: data.pop("score"), "score: is missing"),
        (lambda data: data["score"].pop("task1_box"), "score: task1_box must be a number"),
        (lambda data: data["score"].update(task1_box=6), "written as text"),
        (lambda data: data["score"].update(task1_box="6.001"), "more than 2 decimals"),
        (lambda data: data["score"].update(task1_box="NaN"), "must be a number"),
        (lambda data: data["score"].update(extra="1"), "unknown field 'extra'"),
        (lambda data: data["score"].update(structure="rotary"), "'rotary' is not known"),
        (lambda data: data["score"].update(manual_factor="0"), "manual_factor must be more"),
        (lambda data: data["score"].update(video_max="100"), "video_max must be 10"),
        (lambda data: data["score"].update(task2_time="80"), "add up to 142, not 70"),
    ],
)
def test_a_bad_formula_writes_nothing(admin_user, few, new_events, change, message):
    data = copy.deepcopy(few)
    change(data)
    with pytest.raises(importer.RulesFileError, match=message):
        run(admin_user, data)
    assert not RulebookVersion.objects.exists() and new_events() == []


def test_a_changed_formula_updates_the_draft_in_one_event(admin_user, few, new_events):
    version = run(admin_user, few).version
    start = len(new_events())
    result = run(admin_user, {**few, "score": numbers(manual_factor="0.5")})
    assert result.updated and not result.changed
    [event] = new_events()[start:]
    assert (event.action, event.before["score"]["manual_factor"]) == ("rulebook.update", "0.7")
    assert event.after["score"]["manual_factor"] == "0.5"
    assert ScoreFormula.objects.get(version=version).manual_factor == Decimal("0.5")


def test_null_means_no_formula_but_never_removes_one(admin_user, few):
    run(admin_user, few)
    with pytest.raises(importer.RulesFileError, match="discard the draft"):
        run(admin_user, {**few, "score": None})
    other = run(admin_user, {**few, "revision": "V8", "score": None})
    assert importer.score_snapshot(other.version) is None
    assert run(admin_user, {**few, "revision": "V8"}).updated  # it can get one later


# --- copy, compare, activate -------------------------------------------------------------


def test_a_copy_takes_every_column(v7, draft, new_events):
    """Every column but the row's own: one added later is copied too, or this fails."""
    old, new = (ScoreFormula.objects.filter(version=one).values().get() for one in (v7, draft))
    own = {"id", "version_id"}
    assert {k: v for k, v in old.items() if k not in own} == {
        k: v for k, v in new.items() if k not in own
    }
    assert set(SCORE_FIELDS) == set(old) - own
    assert diff.compare(v7, draft).nothing


def test_a_changed_formula_is_a_difference(v7, draft):
    ScoreFormula.objects.filter(version=draft).update(manual_factor="0.5")
    found = diff.compare(v7, draft)
    [change] = found.formula
    assert (change.name, change.old, change.new) == ("manual_factor", "0.7", "0.5")
    assert not found.nothing and not found.weaker


def test_losing_the_formula_must_be_read_before_activating(v7, draft, admin_user):
    ScoreFormula.objects.filter(version=draft).delete()
    plan = diff.activation(draft)
    assert plan.must_read and plan.diff.weaker[-1].title == "Score formula"
    with pytest.raises(ValidationError, match="Tick that you have read"):
        versions.activate(admin_user, draft.pk, "New season", seen=plan.seen, read=False)
    versions.activate(admin_user, draft.pk, "New season", seen=plan.seen, read=True)
    assert services.active_version() == draft


def test_a_formula_changed_meanwhile_stops_the_activation(v7, draft, admin_user):
    seen = diff.activation(draft).seen
    ScoreFormula.objects.filter(version=draft).update(pole_penalty="5")
    with pytest.raises(ValidationError, match="changed since you opened it"):
        versions.activate(admin_user, draft.pk, "New season", seen=seen, read=True)


def test_the_pages_say_that_the_formula_changes(v7, draft, admin_client_app):
    ScoreFormula.objects.filter(version=draft).update(manual_factor="0.5")
    page = admin_client_app.get(reverse("rules-diff", args=[v7.pk, draft.pk])).content.decode()
    assert "Factor with a manual take-off or landing" in page and "No difference" not in page
    page = admin_client_app.get(reverse("rules-version-activate", args=[draft.pk]))
    assert "the score formula changes" in page.content.decode()


# --- the migration ---------------------------------------------------------------------


def test_the_migration_has_the_numbers_of_the_file():
    assert importer.load(FILE)[0]["score"] == {**seed.NAMES, **seed.NUMBERS}
    assert set(seed.NUMBERS) == set(SCORE_NUMBERS)


def test_the_migration_fills_every_version_from_the_v7_pdf(rows, new_events, capsys):
    active = rows.active(source_sha256=seed.V7_PDF)
    draft = rows.version(source_sha256=seed.V7_PDF)
    gone = rows.version(source_sha256=seed.V7_PDF, **rows.deleted())
    other = rows.version(revision="V9")
    seed.add(apps, None)
    seed.add(apps, None)  # once is enough

    assert set(ScoreFormula.objects.values_list("version", flat=True)) == {active.pk, draft.pk}
    assert gone.pk and "V9 has no score formula" in capsys.readouterr().out
    events = new_events()
    assert [(e.action, e.actor, e.target_id) for e in events] == [
        ("rulebook.update", None, str(active.pk)),
        ("rulebook.update", None, str(draft.pk)),
    ]
    assert importer.score_snapshot(active) == events[0].after["score"]
    [(label, before, after)] = describe_changes(events[:1])[events[0].pk]
    assert (label, before) == ("Score formula", "–")
    assert after.startswith("Fixed wing 2026; Page 62; Video, maximum 10; Task 1: box volume 6;")

    ScoreFormula.objects.filter(version=draft).update(pole_penalty="5")
    seed.remove(apps, None)
    assert not ScoreFormula.objects.filter(version=active).exists()
    assert ScoreFormula.objects.filter(version=draft).exists()  # somebody changed it
    assert other.pk
