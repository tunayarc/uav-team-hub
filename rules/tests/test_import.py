import copy
import json
from io import StringIO

import pytest
from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.management import CommandError, call_command
from django.utils import timezone

from accounts.models import Role
from rules import importer
from rules.importer import RulesFileError, import_rules, load
from rules.models import Rule, RulebookVersion, RuleCheck

FILE = settings.BASE_DIR / "data/rules/2026-v7.json"


@pytest.fixture
def data(imported):
    return load(FILE)[0]


@pytest.fixture
def few(data):
    """A file with three rules, one of them with two checks."""
    keep = {"mass-limit", "failsafe-time", "helmets"}
    return {**data, "rules": [rule for rule in data["rules"] if rule["code"] in keep]}


def rule_of(data, code):
    return next(rule for rule in data["rules"] if rule["code"] == code)


def run(actor, data):
    return import_rules(actor, data, file_sha256="ab" * 32)


def test_the_2026_rules_import_as_a_draft_with_one_event(admin_user, data, new_events):
    result = run(admin_user, data)

    version = RulebookVersion.objects.get()
    assert (version.year, version.revision, version.status) == (2026, "V7", "draft")
    assert version.source_name.endswith("_V7.pdf")
    assert version.rules.count() == 105 == len(result.added)
    assert RuleCheck.objects.count() == 19
    [event] = new_events()
    assert (event.action, event.actor) == ("rulebook.create", admin_user)
    assert len(event.after["rules"]) == 105
    assert event.after["source_sha256"] == version.source_sha256

    mass = Rule.objects.get(code="mass-limit")
    assert mass.outcome_inferred and mass.other_pages == "26, 61"
    assert [one.key for one in mass.requirements.all()] == ["R01"]
    [check] = mass.checks.all()
    assert (check.limit, check.units, check.measurement_type.code) == (4000, 2, "takeoff_mass")


def test_a_second_import_writes_nothing(admin_user, data, new_events):
    run(admin_user, data)
    before = len(new_events())
    assert run(admin_user, data).nothing
    assert len(new_events()) == before


def test_a_changed_file_updates_the_draft_by_code(admin_user, few, new_events):
    run(admin_user, few)
    start = len(new_events())
    new = copy.deepcopy(few)
    rule_of(new, "mass-limit")["checks"][0]["limit"] = "3500.5"
    rule_of(new, "failsafe-time")["summary_en"] = "Shorter."
    new["rules"] = [rule for rule in new["rules"] if rule["code"] != "helmets"]
    new["rules"].append({**rule_of(few, "helmets"), "code": "hats"})

    result = run(admin_user, new)

    assert (result.added, result.changed, result.removed) == (
        ["hats"],
        ["mass-limit", "failsafe-time"],
        ["helmets"],
    )
    events = {event.action: event for event in new_events()[start:]}
    assert set(events) == {"rule.create", "rule.update", "rule.delete"}
    assert events["rule.delete"].reason == "Not in the imported file"
    [mass] = [e for e in new_events()[start:] if "checks" in (e.before or {}) and e.after]
    assert mass.before["checks"][0]["limit"] == "4000"
    assert mass.after["checks"][0]["limit"] == "3500.5"
    checks = RuleCheck.objects.filter(rule__code="mass-limit")
    assert checks.live().get().limit == importer.Decimal("3500.5")
    assert checks.count() == 2  # the old one is kept, deleted
    assert Rule.objects.get(code="helmets").deleted_by == admin_user


def test_a_removed_rule_comes_back_as_the_same_row(admin_user, few):
    run(admin_user, few)
    old = Rule.objects.get(code="helmets")
    less = {**few, "rules": [rule for rule in few["rules"] if rule["code"] != "helmets"]}
    run(admin_user, less)
    assert run(admin_user, few).added == ["helmets"]
    back = Rule.objects.get(code="helmets")
    assert back.pk == old.pk and back.deleted_at is None and back.delete_reason == ""
    assert run(admin_user, few).nothing


def test_a_new_order_is_one_event(admin_user, few, new_events):
    run(admin_user, few)
    start = len(new_events())
    turned = {**few, "rules": few["rules"][::-1]}
    assert run(admin_user, turned).updated
    [event] = new_events()[start:]
    assert event.action == "rulebook.update"
    assert event.after["order"] == [rule["code"] for rule in turned["rules"]]
    assert list(Rule.objects.values_list("code", flat=True)) == event.after["order"]


def test_a_rule_put_in_the_middle_moves_the_others_without_events(admin_user, few, new_events):
    run(admin_user, few)
    start = len(new_events())
    new = {**few, "rules": [{**few["rules"][0], "code": "first"}, *few["rules"]]}
    run(admin_user, new)
    assert [event.action for event in new_events()[start:]] == ["rule.create"]
    assert run(admin_user, new).nothing


@pytest.mark.parametrize("status", ["active", "archived"])
def test_only_a_draft_can_be_written(admin_user, few, new_events, status):
    run(admin_user, few)
    start = len(new_events())
    RulebookVersion.objects.update(
        status=status, activated_at=timezone.now(), activated_by=admin_user
    )
    rule_of(few, "mass-limit")["summary_en"] = "Changed"
    with pytest.raises(RulesFileError, match="only a draft can change"):
        run(admin_user, few)
    assert new_events()[start:] == []


@pytest.mark.parametrize("role", [Role.VIEWER, Role.MEMBER])
def test_only_an_admin_imports(make_user, few, role):
    with pytest.raises(PermissionDenied):
        run(make_user(role), few)
    with pytest.raises(PermissionDenied):
        run(None, few)
    assert not RulebookVersion.objects.exists()


@pytest.mark.parametrize(
    ("change", "message"),
    [
        (lambda d: d.update(status="active"), "unknown field 'status'"),
        (lambda d: d.update(year=26), "year must be"),
        (lambda d: d.update(rules=[]), "at least one rule"),
        (lambda d: d.update(published_on="6 Sep"), "must be a date"),
        (lambda d: d.update(source="docs/rules/../../.env.example"), "must name a rulebook file"),
        (lambda d: d.update(source="docs/rules/2027/none.pdf"), "must name a rulebook file"),
        (lambda d: d["rules"].append(d["rules"][0]), "appears twice"),
        (lambda d: d["rules"][0].update(deleted_at="x"), "unknown field 'deleted_at'"),
        (lambda d: d["rules"][0].update(code="Mass Limit"), "small letters"),
        (lambda d: d["rules"][0].update(quote_tr=" "), "quote_tr"),
        (lambda d: d["rules"][0].update(quote_tr="x" * 601), "longer than 600"),
        (lambda d: d["rules"][0].update(summary_en="a\nb"), "one line"),
        (lambda d: d["rules"][0].update(outcome="death"), "'death' is not known"),
        (lambda d: d["rules"][0].update(outcome=["x"]), "is not known"),
        (lambda d: d["rules"][0].update(outcome="penalty", discretionary=True), "discretion"),
        (lambda d: d["rules"][0].update(other_pages="26,61"), "other_pages must look like"),
        (lambda d: d["rules"][0].update(requirements=["R99"]), "R99 is not in the model"),
        (lambda d: d["rules"][0].update(outcome_inferred="yes"), "true or false"),
        (lambda d: d["rules"][0].update(checks={}), "checks must be a list"),
    ],
)
def test_a_bad_file_writes_nothing(admin_user, few, new_events, change, message):
    change(few)
    with pytest.raises(RulesFileError, match=message):
        run(admin_user, few)
    assert not RulebookVersion.objects.exists()
    assert new_events() == []


@pytest.mark.parametrize(
    ("check", "message"),
    [
        ({"type": "magic"}, "'magic' is not known"),
        ({"type": "capability", "capability": "x"}, "'x' is not known"),
        ({"type": "capability", "capability": "fs", "limit": "1"}, "unknown field 'limit'"),
        ({"type": "unit_count", "category": "camera"}, "units must be"),
        ({"type": "unit_count", "category": "wings", "units": 1}, "'wings' is not known"),
        *[
            (
                {
                    "type": "measurement_max",
                    "measurement_type": "setup_time",
                    "unit": "s",
                    "limit": limit,
                },
                message,
            )
            for limit, message in (
                (480, "written as text"),
                ("0", "positive"),
                ("NaN", "positive"),
                ("1.0005", "3 decimals"),
            )
        ],
        (
            {
                "type": "measurement_max",
                "measurement_type": "setup_time",
                "unit": "min",
                "limit": "8",
            },
            "is measured in s",
        ),
    ],
)
def test_a_bad_check_writes_nothing(admin_user, few, check, message):
    few["rules"][0]["checks"] = [check]
    with pytest.raises(RulesFileError, match=message):
        run(admin_user, few)
    assert not RulebookVersion.objects.exists()


def test_the_mass_limit_is_in_grams(admin_user, few, mtype):
    """The masses of the parts are; "4000 kg" would never be over."""
    type(mtype("takeoff_mass")).objects.filter(code="takeoff_mass").update(unit="kg")
    few["rules"][0]["checks"] = [
        {
            "type": "mass_max",
            "measurement_type": "takeoff_mass",
            "unit": "kg",
            "limit": "4",
            "category": "payload",
            "units": 2,
        }
    ]
    with pytest.raises(RulesFileError, match="must be in g"):
        run(admin_user, few)


def test_the_same_check_twice_is_refused(admin_user, few):
    rule = rule_of(few, "failsafe-time")
    rule["checks"].append(rule["checks"][0])
    with pytest.raises(RulesFileError, match="same check twice"):
        run(admin_user, few)


def test_a_missing_measurement_type_is_named(admin_user, few, mtype):
    kind = mtype("takeoff_mass")
    kind.retired_at = timezone.now()
    kind.save()
    with pytest.raises(RulesFileError, match="'takeoff_mass' is not known"):
        run(admin_user, few)


def test_reading_the_file(tmp_path):
    file = tmp_path / "rules.json"
    for content, message in (
        (b"\xff", "Not a UTF-8 JSON file"),
        (b'{"year": 1, "year": 2}', "appears twice"),
        (b" " * (importer.MAX_BYTES + 1), "larger than 1 MB"),
    ):
        file.write_bytes(content)
        with pytest.raises(RulesFileError, match=message):
            load(file)


# --- the command -------------------------------------------------------------------------


def command(*args, **options):
    out = StringIO()
    call_command("import_rules", *args, stdout=out, **options)
    return out.getvalue()


def test_the_command_imports_and_says_so(admin_user, imported):
    assert "Dry run: nothing was written" in command(FILE, actor=admin_user.email, dry_run=True)
    assert not RulebookVersion.objects.exists()
    text = command(FILE, actor=admin_user.email)
    assert "2026 V7: new draft with 105 rules" in text
    assert "no changes" in command(FILE, actor=admin_user.email)


def test_the_command_needs_an_admin_and_a_good_file(admin_user, member, imported, tmp_path):
    with pytest.raises(CommandError, match="--actor"):
        call_command("import_rules", str(FILE))
    with pytest.raises(CommandError, match="Name the admin"):
        command(FILE, actor="")
    with pytest.raises(CommandError, match="not an active admin"):
        command(FILE, actor=member.email)
    with pytest.raises(CommandError, match="Cannot read"):
        command(tmp_path / "none.json", actor=admin_user.email)
    bad = tmp_path / "bad.json"
    bad.write_text(json.dumps({"year": 2026}), encoding="utf-8")
    with pytest.raises(CommandError, match="Nothing was imported"):
        command(bad, actor=admin_user.email)


def test_the_activity_page_tells_it(client, admin_user, few):
    run(admin_user, few)
    rule_of(few, "mass-limit")["checks"][0]["limit"] = "3500"
    run(admin_user, few)
    client.force_login(admin_user)
    html = client.get("/activity/").content.decode()
    assert "imported the rulebook" in html and "2026 V7" in html
    assert "edited the rule" in html and "mass-limit" in html
    assert "mass_max 3500 g payload 2 takeoff_mass" in html
