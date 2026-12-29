"""Rulebook versions: copy, edit a draft, diff, activate, and correct the active version.
Every role on the server, stale pages and double clicks."""

import re

import pytest
from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from logbook import services as log
from rules import confirmations, diff, importer, services, status, versions
from rules.models import Alert, CheckState, Confirmation, Rule, RulebookVersion, RuleCheck

SHA = "cd" * 32
NEXT = {
    "year": 2027,
    "revision": "V1",
    "published_on": None,
    "source_name": "2027_V1.pdf",
    "source_sha256": SHA,
}


@pytest.fixture
def v7(imported, admin_user):
    """The real 2026 V7, active."""
    data, sha = importer.load(settings.BASE_DIR / "data/rules/2026-v7.json")
    draft = importer.import_rules(admin_user, data, file_sha256=sha).version
    services.activate_version(admin_user, draft.pk, "Season start")
    draft.refresh_from_db()
    return draft


@pytest.fixture
def draft(v7, admin_user):
    return versions.copy_version(admin_user, v7.pk, NEXT)


def row_of(version, code) -> dict:
    """A rule as the forms hand it over."""
    snapshot = diff.snapshots(version)[code]
    return {**snapshot, "code": code}


def seen_of(version, code) -> str:
    version = RulebookVersion.objects.get(pk=version.pk)
    return diff.rule_seen(version, diff.snapshots(version)[code])


def save(user, version, code, reason="", **changes):
    row = {**row_of(version, code), **changes}
    seen = seen_of(version, code)
    return versions.save_rule(user, version.pk, code, row, seen=seen, reason=reason)


def limit(version, code, value) -> list[dict]:
    [check] = row_of(version, code)["checks"]
    return [{**check, "limit": value}]


def activate(user, version, reason="The 2027 rulebook is out", read=True):
    version = RulebookVersion.objects.get(pk=version.pk)
    seen = diff.activation(version).seen
    return versions.activate(user, version.pk, reason, seen=seen, read=read)


def state():
    """Everything a refused change must leave alone."""
    return (
        list(RulebookVersion.objects.order_by("pk").values()),
        list(Rule.objects.order_by("pk").values()),
        list(RuleCheck.objects.order_by("pk").values()),
        list(Alert.objects.order_by("pk").values()),
        list(Confirmation.objects.order_by("pk").values()),
    )


# --- copy ------------------------------------------------------------------------------


def test_a_copy_has_every_rule_check_and_link_in_one_event(v7, admin_user, new_events):
    made = versions.copy_version(admin_user, v7.pk, NEXT)

    assert made.status == "draft" and str(made) == "2027 V1"
    assert diff.snapshots(made) == diff.snapshots(v7)
    assert list(diff.snapshots(made)) == list(diff.snapshots(v7))  # the same order
    assert made.rules.count() == 105
    assert RuleCheck.objects.filter(rule__version=made).count() == 19
    [event] = new_events()
    assert (event.action, event.actor) == ("rulebook.create", admin_user)
    assert event.after["copied_from"] == "2026 V7" and len(event.after["rules"]) == 105


def test_a_copy_leaves_removed_rows_states_and_confirmations_behind(v7, admin_user, member, draft):
    seen = seen_of(draft, "helmets")
    versions.remove_rule(admin_user, draft.pk, "helmets", "Dropped", seen=seen)
    confirmations.confirm(member, v7.rules.get(code="team-size").pk, "Eight")
    activate(admin_user, draft)
    third = versions.copy_version(admin_user, draft.pk, {**NEXT, "revision": "V2"})

    assert not third.rules.filter(code="helmets").exists()
    assert not CheckState.objects.filter(check_row__rule__version=third).exists()
    assert not Confirmation.objects.exclude(rule__version=v7).exists()


@pytest.mark.parametrize(
    ("changes", "field"),
    [
        ({"year": 2026, "revision": "v7"}, "revision"),
        ({"revision": " "}, "revision"),
        ({"source_sha256": "abc"}, "source_sha256"),
        ({"source_name": ""}, "source_name"),
        ({"year": 1999}, "year"),
    ],
)
def test_a_copy_needs_its_own_name_and_file(v7, admin_user, changes, field):
    before = state()
    with pytest.raises(ValidationError) as error:
        versions.copy_version(admin_user, v7.pk, {**NEXT, **changes})
    assert field in error.value.error_dict and state() == before


def test_a_draft_is_not_copied(draft, admin_user):
    with pytest.raises(ValidationError, match="is a draft"):
        versions.copy_version(admin_user, draft.pk, {**NEXT, "revision": "V2"})


# --- editing a draft -------------------------------------------------------------------


def test_editing_a_draft_changes_nothing_else(v7, draft, admin_user, site, new_events):
    site.on("camera", units=2)
    [alert] = Alert.objects.all()
    start = len(new_events())

    keys = save(admin_user, draft, "single-camera", outcome="mandatory", checks=[])

    assert set(keys) == {"outcome", "checks"}
    [event] = new_events()[start:]
    assert (event.action, event.reason) == ("rule.update", "")
    alert.refresh_from_db()
    assert alert.cleared_at is None and services.active_version() == v7
    assert row_of(v7, "single-camera")["outcome"] == "eliminated"


def test_saving_without_a_change_writes_nothing(draft, admin_user, new_events):
    start = len(new_events())
    assert save(admin_user, draft, "mass-limit") == [] and len(new_events()) == start


def test_a_removed_code_comes_back_as_the_same_row(draft, admin_user):
    old = draft.rules.get(code="helmets")
    row = row_of(draft, "helmets")
    versions.remove_rule(
        admin_user, draft.pk, "helmets", "Not in 2027", seen=seen_of(draft, "helmets")
    )
    assert "helmets" not in diff.snapshots(draft)

    assert versions.add_rule(admin_user, draft.pk, row).pk == old.pk
    with pytest.raises(ValidationError, match="already has a rule"):
        versions.add_rule(admin_user, draft.pk, row)


def test_a_rule_is_held_to_the_rules_of_the_import(draft, admin_user):
    with pytest.raises(ValidationError) as error:
        save(admin_user, draft, "mass-limit", outcome="nonsense", summary_en="")
    assert len(error.value.messages) == 2


@pytest.mark.parametrize("what", ["edit", "remove"])
def test_a_stale_rule_page_is_refused(draft, admin_user, what):
    row, seen = row_of(draft, "mass-limit"), seen_of(draft, "mass-limit")
    save(admin_user, draft, "mass-limit", summary_en="Another admin was first.")
    before = state()

    with pytest.raises(ValidationError, match="changed this since you opened"):
        if what == "edit":
            versions.save_rule(admin_user, draft.pk, "mass-limit", row, seen=seen)
        else:
            versions.remove_rule(admin_user, draft.pk, "mass-limit", "x", seen=seen)
    assert state() == before


def test_a_form_opened_on_a_draft_does_not_correct_the_active_version(draft, admin_user):
    row, seen = row_of(draft, "mass-limit"), seen_of(draft, "mass-limit")
    activate(admin_user, draft)
    with pytest.raises(ValidationError, match="changed this since you opened"):
        versions.save_rule(
            admin_user, draft.pk, "mass-limit", {**row, "page": 3}, seen=seen, reason="x"
        )


def test_an_archived_version_cannot_change(v7, draft, admin_user):
    activate(admin_user, draft)
    before = state()
    seen = seen_of(v7, "helmets")
    with pytest.raises(ValidationError, match="archived"):
        save(admin_user, v7, "helmets", reason="x", page=3)
    with pytest.raises(ValidationError, match="only a draft"):
        versions.remove_rule(admin_user, v7.pk, "helmets", "x", seen=seen)
    with pytest.raises(ValidationError, match="only a draft"):
        versions.discard_version(admin_user, v7.pk, "x")
    with pytest.raises(ValidationError, match="only a draft"):
        versions.update_version(admin_user, v7.pk, NEXT, seen="")
    assert state() == before


def test_discarding_a_draft_keeps_its_rows_and_frees_its_name(draft, admin_user, new_events):
    start = len(new_events())
    versions.discard_version(admin_user, draft.pk, "Wrong file")

    [event] = new_events()[start:]
    assert (event.action, event.reason) == ("rulebook.delete", "Wrong file")
    draft.refresh_from_db()
    assert draft.deleted_by == admin_user and draft.rules.count() == 105
    with pytest.raises(ValidationError, match="no longer exists"):
        versions.discard_version(admin_user, draft.pk, "Again")
    v7 = services.active_version()
    assert versions.copy_version(admin_user, v7.pk, NEXT).pk != draft.pk


# --- the diff ---------------------------------------------------------------------------


def test_the_diff_by_code(v7, draft, admin_user):
    save(admin_user, draft, "mass-limit", checks=limit(draft, "mass-limit", "3500"))
    save(admin_user, draft, "helmets", page=99)
    versions.remove_rule(
        admin_user, draft.pk, "team-size", "Gone", seen=seen_of(draft, "team-size")
    )
    versions.add_rule(admin_user, draft.pk, {**row_of(draft, "helmets"), "code": "gloves"})

    found = diff.compare(v7, draft)

    assert [one.code for one in found.changed] == ["mass-limit"]
    assert [one.code for one in found.moved] == ["helmets"]
    assert [one.code for one in found.added] == ["gloves"]
    assert [one.code for one in found.removed] == ["team-size"]
    assert found.same == 102
    [change] = found.changed[0].changes
    assert "4000 g" in change.old and "3500 g" in change.new


def rule_row(**changes) -> dict:
    row = dict.fromkeys(("requirements", "capabilities", "checks"), [])
    row |= {"outcome": "eliminated", "discretionary": False}
    return {**row, **changes}


def camera(units):
    return {"type": "unit_count", "category": "camera", "units": units}


def mass(**changes):
    check = {"type": "mass_max", "limit": "4000", "unit": "g", "category": "payload"}
    return {**check, "units": 2, "measurement_type": "takeoff_mass", **changes}


def timed(limit, unit="s"):
    return {
        "type": "measurement_max",
        "limit": limit,
        "unit": unit,
        "measurement_type": "failsafe_reaction",
    }


@pytest.mark.parametrize(
    ("old", "new", "said"),
    [
        ({}, None, "Removed"),
        ({}, {"outcome": "mandatory"}, "Eliminated before, Mandatory now"),
        ({}, {"discretionary": True}, "officials now decide"),
        ({"checks": [camera(1)]}, {}, "No longer checked"),
        ({"checks": [camera(1)]}, {"checks": [camera(2)]}, "More units allowed"),
        ({"checks": [timed("5")]}, {"checks": [timed("10")]}, "Limit raised from 5 to 10 s"),
        ({"checks": [timed("5")]}, {"checks": [timed("4", "ms")]}, "another unit"),
        ({"checks": [mass()]}, {"checks": [mass(units=1)]}, "Fewer payloads"),
        ({"checks": [mass()]}, {"checks": [mass(category="camera")]}, "reads other data"),
        (
            {"checks": [mass()]},
            {"checks": [mass(measurement_type="takeoff_mass_unloaded")]},
            "reads other data",
        ),
    ],
)
def test_what_gets_weaker(old, new, said):
    found = diff.weaker(rule_row(**old), None if new is None else rule_row(**new), {})
    assert any(said in text for text in found)


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ({}, {}),
        ({"outcome": "mandatory"}, {"outcome": "eliminated"}),
        ({"discretionary": True}, {}),
        ({}, {"checks": [camera(1)]}),
        ({"checks": [timed("10")]}, {"checks": [timed("5")]}),
        ({"checks": [camera(2)]}, {"checks": [camera(1)]}),
        ({"checks": [mass()]}, {"checks": [mass(limit="3500")]}),
    ],
)
def test_what_does_not_get_weaker(old, new):
    assert diff.weaker(rule_row(**old), rule_row(**new), {}) == []


# --- activation --------------------------------------------------------------------------


def test_activating_a_copy_archives_the_old_one_and_raises_again(
    v7, draft, admin_user, member, site
):
    site.on("camera", units=2)
    [old] = Alert.objects.all()
    confirmations.confirm(member, v7.rules.get(code="team-size").pk, "Eight")
    plan = diff.activation(draft)
    assert (plan.confirmed, plan.manual, plan.must_read) == (1, 91, False)
    assert [one.returns for one in plan.alerts] == [True]

    activate(admin_user, draft, read=False)

    v7.refresh_from_db()
    old.refresh_from_db()
    assert (v7.status, old.clear_reason) == ("archived", "version")
    [new] = Alert.objects.filter(cleared_at__isnull=True)
    assert new.check_row.rule.version_id == draft.pk
    assert not any(
        v.confirmation for v in status.rule_views(services.active_version(), new.raised_at)
    )


def test_what_gets_weaker_must_be_read(draft, admin_user):
    save(admin_user, draft, "mass-limit", checks=limit(draft, "mass-limit", "4500"))
    before = state()
    with pytest.raises(ValidationError) as error:
        activate(admin_user, draft, read=False)
    assert "read" in error.value.error_dict and state() == before
    activate(admin_user, draft)
    assert services.active_version() == draft


def test_an_alert_that_does_not_come_back_must_be_read(draft, admin_user, site):
    """An unproven alert closes with the version, though nothing shows that it was fixed."""
    entry = site.test(measured=[("failsafe_reaction", "6")])
    log.delete_entry(site.member, entry.pk, "Typo")

    plan = diff.activation(draft)

    assert plan.must_read and [one.returns for one in plan.alerts] == [False]
    assert "does not come back" in plan.alerts[0].then


def test_an_alert_whose_limit_is_raised_may_not_come_back(draft, admin_user, site):
    site.on("camera", units=2)
    save(admin_user, draft, "single-camera", checks=[camera(2)])

    [one] = diff.activation(draft).alerts

    assert one.returns is False and "may not come back" in one.then
    activate(admin_user, draft)
    assert not Alert.objects.filter(cleared_at__isnull=True).exists()


HOSTILE = [
    {"checks-TOTAL_FORMS": "x"},
    {"checks-TOTAL_FORMS": "999999999"},
    {"checks-0-limit": "NaN"},
    {"checks-0-limit": "Infinity"},
    {"checks-0-limit": "1e999"},
    {"checks-0-limit": "0"},
    {"checks-0-units": "9" * 40},
    {"checks-0-type": "drop"},
    {"page": "9" * 40},
    {"quote_tr": "x" * 5000},
    {"outcome": "nonsense"},
    {"requirements": ["R99"]},
]


@pytest.mark.parametrize("hostile", HOSTILE)
def test_hostile_form_data_is_an_error_on_the_page(admin_client_app, draft, hostile):
    address = reverse("rules-rule-edit", args=[draft.pk, "mass-limit"])
    form = fields_of(admin_client_app.get(address).content.decode())
    before = state()
    assert admin_client_app.post(address, {**form, **hostile}).status_code == 400
    assert state() == before


def test_hostile_reasons_and_versions(admin_client_app, v7, draft):
    before = state()
    activate_at = reverse("rules-version-activate", args=[draft.pk])
    for data in ({}, {"seen": "x" * 9999, "reason": "x"}, {"seen": "", "reason": "\x00"}):
        assert admin_client_app.post(activate_at, data).status_code == 400
    copy = reverse("rules-version-copy", args=[v7.pk])
    for data in ({"year": "9" * 50}, {**NEXT, "published_on": "nope", "revision": "\x00"}):
        assert admin_client_app.post(copy, data).status_code == 400
    assert admin_client_app.get(f"/rules/versions/{'9' * 18}/").status_code == 404
    assert state() == before


@pytest.mark.parametrize("what", ["draft", "active", "alert"])
def test_a_stale_activation_page_is_refused(v7, draft, admin_user, site, what):
    seen = diff.activation(draft).seen
    if what == "draft":
        save(admin_user, draft, "helmets", page=99)
    elif what == "active":
        save(admin_user, v7, "helmets", reason="Misread", page=99)
    else:
        site.on("camera", units=2)
    before = state()

    with pytest.raises(ValidationError, match="changed since you opened"):
        versions.activate(admin_user, draft.pk, "Go", seen=seen, read=True)
    assert state() == before


def test_an_empty_version_or_a_retired_type_blocks(v7, draft, admin_user, rows):
    empty = rows.version(year=2028)
    assert diff.activation(empty).blockers == [f"{empty} has no rules."]
    with pytest.raises(ValidationError, match="no rules"):
        activate(admin_user, empty)


def test_an_archived_version_comes_back_without_its_confirmations(v7, draft, admin_user, member):
    confirmations.confirm(member, v7.rules.get(code="team-size").pk, "Eight")
    activate(admin_user, draft)
    activate(admin_user, v7, "The wrong one was chosen")
    v7.refresh_from_db()
    views = status.rule_views(v7, timezone.now())
    assert v7.status == "active" and not any(v.confirmation for v in views)


# --- correcting the active version -----------------------------------------------------------


def test_a_correction_needs_a_reason_and_is_shown(v7, admin_user, admin_client_app, new_events):
    with pytest.raises(ValidationError, match="Say what was wrong"):
        save(admin_user, v7, "helmets", page=99)
    start = len(new_events())

    save(admin_user, v7, "helmets", reason="The page was misread", page=99)

    [event] = new_events()[start:]
    assert (event.action, event.reason) == ("rule.update", "The page was misread")
    html = admin_client_app.get(reverse("rules-rule", args=[v7.pk, "helmets"])).content.decode()
    assert "Corrected on" in html and "The page was misread" in html and ">99</td>" in html
    assert "corrected the rule" in admin_client_app.get("/activity/").content.decode()


@pytest.mark.parametrize(
    ("changes", "withdrawn"),
    [
        ({"quote_tr": "Başka bir metin"}, True),
        ({"page": 99}, True),
        ({"outcome": "eliminated"}, True),
        ({"checks": [camera(1)]}, True),
        ({"summary_en": "Clearer."}, False),
        ({"open_question": "Which?"}, False),
    ],
)
def test_which_corrections_withdraw_the_confirmation(v7, admin_user, member, changes, withdrawn):
    rule = v7.rules.get(code="box-cylinder")
    assert rule.outcome != "eliminated" and not rule.checks.exists()
    made = confirmations.confirm(member, rule.pk, "Measured")

    save(admin_user, v7, "box-cylinder", reason="Misread", **changes)

    made.refresh_from_db()
    assert (made.withdrawn_by == admin_user) is withdrawn


@pytest.mark.parametrize(
    "checks",
    [
        [],
        [{"type": "unit_count", "category": "motor", "units": 1}],
        [{"type": "unchanged_since_inspection", "category": "camera"}],
    ],
)
def test_a_check_of_the_active_version_stays(v7, admin_user, checks):
    before = state()
    with pytest.raises(ValidationError, match="make a new version"):
        save(admin_user, v7, "single-camera", reason="x", checks=checks)
    assert state() == before


def test_the_mass_check_cannot_be_pointed_elsewhere(v7, admin_user):
    [check] = row_of(v7, "mass-limit")["checks"]
    with pytest.raises(ValidationError, match="make a new version"):
        other = {**check, "measurement_type": "takeoff_mass_unloaded"}
        save(admin_user, v7, "mass-limit", reason="x", checks=[other])


def test_no_rule_is_added_to_or_removed_from_the_active_version(v7, admin_user):
    row = {**row_of(v7, "helmets"), "code": "gloves"}
    with pytest.raises(ValidationError, match="only a draft"):
        versions.add_rule(admin_user, v7.pk, row)
    with pytest.raises(ValidationError, match="only a draft"):
        versions.remove_rule(admin_user, v7.pk, "helmets", "x", seen=seen_of(v7, "helmets"))


def test_a_corrected_limit_closes_the_alert_as_rule_changed(v7, admin_user, site):
    site.on("camera", units=2)
    [alert] = Alert.objects.all()

    save(admin_user, v7, "single-camera", reason="Two are allowed", checks=[camera(2)])

    alert.refresh_from_db()
    assert alert.clear_reason == "rule_changed"


def test_a_better_summary_is_not_why_an_alert_closes(v7, admin_user, site):
    """Only a changed check makes it "The rule was corrected"."""
    site.on("camera", units=2)
    alert = Alert.objects.select_related("check_row").get()
    event = log_event(admin_user, v7.rules.get(code="single-camera"))
    assert not services._corrects(event, alert.check_row)


def log_event(user, rule):
    from audit.services import record

    data = {"summary_en": "Clearer"}
    return record(
        actor=user, action="rule.update", target=rule, before={"summary_en": "x"}, after=data
    )


def test_a_correction_does_not_close_an_unproven_alert(v7, admin_user, site):
    """D72: the check keeps its row, so the alert stays "Not confirmed fixed"."""
    entry = site.test(measured=[("failsafe_reaction", "6")])
    log.delete_entry(site.member, entry.pk, "Typo")
    [alert] = Alert.objects.all()
    code = alert.check_row.rule.code
    checks = [
        {**one, "limit": "20"} if one["type"] == "measurement_max" else one
        for one in row_of(v7, code)["checks"]
    ]

    save(admin_user, v7, code, reason="Misread", checks=checks)

    alert.refresh_from_db()
    assert alert.cleared_at is None
    assert RuleCheck.objects.get(pk=alert.check_row_id).limit == 20


# --- who may do it ----------------------------------------------------------------------------


def actions(v7, draft):
    return [
        lambda user: versions.copy_version(user, v7.pk, {**NEXT, "revision": "V9"}),
        lambda user: versions.update_version(user, draft.pk, NEXT, seen=""),
        lambda user: versions.discard_version(user, draft.pk, "x"),
        lambda user: versions.activate(user, draft.pk, "x", seen="", read=True),
        lambda user: versions.add_rule(user, draft.pk, {}),
        lambda user: versions.save_rule(user, v7.pk, "helmets", {}, seen="", reason="x"),
        lambda user: versions.remove_rule(user, draft.pk, "helmets", "x", seen=""),
    ]


def test_the_services_refuse_everyone_but_admins(v7, draft, viewer, member, make_user):
    left = make_user(Role.ADMIN, active=False)
    before = state()
    for user in (viewer, member, left, None):
        for action in actions(v7, draft):
            with pytest.raises(PermissionDenied):
                action(user)
    assert state() == before


def sign_in(client, make_user, role):
    if role == "pending":
        client.force_login(make_user(Role.VIEWER, approved=False))
    elif role != "anonymous":
        client.force_login(make_user(Role(role)))
    return client


READERS = [("anonymous", 302), ("pending", 302), ("viewer", 200), ("member", 200), ("admin", 200)]


@pytest.mark.parametrize(("role", "code"), READERS)
def test_who_reads_versions(client, make_user, v7, draft, admin_user, role, code):
    activate(admin_user, draft)
    signed_in = sign_in(client, make_user, role)
    for address in (
        reverse("rules-versions"),
        reverse("rules-version", args=[v7.pk]),
        reverse("rules-version", args=[draft.pk]),
        reverse("rules-diff", args=[v7.pk, draft.pk]),
    ):
        assert signed_in.get(address).status_code == code


@pytest.mark.parametrize(("role", "code"), [("viewer", 404), ("member", 404), ("admin", 200)])
def test_a_draft_is_for_admins_only(client, make_user, v7, draft, role, code):
    signed_in = sign_in(client, make_user, role)
    for address in (
        reverse("rules-version", args=[draft.pk]),
        reverse("rules-diff", args=[v7.pk, draft.pk]),
        reverse("rules-diff", args=[draft.pk, v7.pk]),
        reverse("rules-rule", args=[draft.pk, "helmets"]),
    ):
        assert signed_in.get(address).status_code == code
    html = signed_in.get(reverse("rules-versions")).content.decode()
    assert ("2027 V1" in html) is (role == "admin")
    assert ("New version from" in html) is (role == "admin")


WRITERS = [("anonymous", 302), ("pending", 302), ("viewer", 403), ("member", 403)]


@pytest.mark.parametrize(("role", "code"), WRITERS)
def test_who_writes_versions(client, make_user, v7, draft, role, code):
    signed_in, before = sign_in(client, make_user, role), state()
    pages = [
        reverse("rules-version-copy", args=[v7.pk]),
        reverse("rules-version-edit", args=[draft.pk]),
        reverse("rules-version-activate", args=[draft.pk]),
        reverse("rules-rule-add", args=[draft.pk]),
        reverse("rules-rule-edit", args=[v7.pk, "helmets"]),
        reverse("rules-rule-edit", args=[draft.pk, "helmets"]),
    ]
    posts = [
        reverse("rules-version-discard", args=[draft.pk]),
        reverse("rules-rule-remove", args=[draft.pk, "helmets"]),
    ]
    for address in pages:
        assert signed_in.get(address).status_code == code
    for address in pages + posts:
        assert signed_in.post(address, {"reason": "x"}).status_code == code
    html = signed_in.get(reverse("rules-rule", args=[v7.pk, "helmets"])).content.decode()
    assert "Correct this rule" not in html
    assert state() == before


# --- the pages, as an admin uses them ------------------------------------------------------------


def fields_of(html: str) -> dict:
    """What a browser would send back for the page's main form."""
    form = html[html.index('<form method="post" class="lf') :]
    form = form[: form.index("</form>")]
    data = {}
    for tag in re.findall(r"<input[^>]*>", form):
        got = dict(re.findall(r'(\w+)="([^"]*)"', tag))
        name, kind = got.get("name"), got.get("type")
        if not name or " disabled" in tag:
            continue
        if kind == "checkbox":
            if " checked" in tag:
                data.setdefault(name, []).append(got.get("value", "on"))
        else:
            data[name] = got.get("value", "")
    for name, body in re.findall(r'<textarea[^>]*name="([^"]+)"[^>]*>(.*?)</textarea>', form, re.S):
        import html as entities

        data[name] = entities.unescape(body).lstrip("\n")
    for attrs, body in re.findall(r"<select([^>]*)>(.*?)</select>", form, re.S):
        if " disabled" in attrs:
            continue
        chosen = re.search(r'<option value="([^"]*)" selected', body)
        data[re.search(r'name="([^"]+)"', attrs).group(1)] = chosen.group(1) if chosen else ""
    return data


def test_the_whole_way_in_the_browser(admin_client_app, v7):
    client = admin_client_app
    copy = reverse("rules-version-copy", args=[v7.pk])
    data = {"year": "2027", "revision": "V1", "source_name": "a.pdf", "source_sha256": SHA}
    assert client.post(copy, data).status_code == 302
    again = client.post(copy, data)  # a double click
    assert again.status_code == 400 and "2027 V1 already exists" in again.content.decode()
    draft = RulebookVersion.objects.get(status="draft")

    edit = reverse("rules-rule-edit", args=[draft.pk, "mass-limit"])
    form = fields_of(client.get(edit).content.decode())
    assert form["checks-0-limit"] == "4000" and form["requirements"] == ["R01"]
    assert client.post(edit, form).status_code == 302  # nothing changed
    assert diff.snapshots(draft) == diff.snapshots(v7)
    form |= {"checks-0-limit": "4500", "checks-1-type": "unit_count"}
    form |= {"checks-1-category": "camera", "checks-1-units": "1"}
    assert client.post(edit, form).status_code == 302
    assert len(row_of(draft, "mass-limit")["checks"]) == 2

    page = reverse("rules-version-activate", args=[draft.pk])
    html = client.get(page).content.decode()
    assert "Limit raised from 4000 to 4500 g" in html
    form = {**fields_of(html), "reason": "2027 is out"}
    unread = client.post(page, form)
    assert unread.status_code == 400 and "Tick that you have read" in unread.content.decode()
    assert client.post(page, {**form, "read": "yes"}).status_code == 302
    double = client.post(page, {**form, "read": "yes"}, follow=True)
    assert "2027 V1 is the active version" in double.content.decode()


def test_the_form_adds_a_rule_with_a_check(admin_client_app, draft):
    address = reverse("rules-rule-add", args=[draft.pk])
    form = fields_of(admin_client_app.get(address).content.decode())
    form |= {"code": "gust-limit", "quote_tr": "Rüzgâr\n sınırı", "page": "12"}
    form |= {"summary_en": "Wind.", "section": "flying", "outcome": "mandatory"}
    form |= {"checks-0-type": "measurement_max", "other_pages": "14 15"}

    missing = admin_client_app.post(address, form)
    assert missing.status_code == 400 and "This check needs it." in missing.content.decode()

    form |= {"checks-0-measurement_type": "failsafe_reaction", "checks-0-limit": "5"}
    form["checks-0-category"] = "motor"  # hidden for this kind of check: ignored
    assert admin_client_app.post(address, form).status_code == 302
    row = row_of(draft, "gust-limit")
    assert row["quote_tr"] == "Rüzgâr sınırı" and row["other_pages"] == "14, 15"
    [check] = row["checks"]
    assert (check["limit"], check["unit"]) == ("5", "s") and "category" not in check


def test_the_form_of_the_active_version_cannot_change_what_a_check_reads(admin_client_app, v7):
    address = reverse("rules-rule-edit", args=[v7.pk, "single-camera"])
    form = fields_of(admin_client_app.get(address).content.decode())
    assert "checks-0-type" not in form  # disabled in the page
    form |= {"checks-0-type": "", "checks-0-category": "motor", "reason": "Trying"}
    form["checks-0-units"] = "2"

    assert admin_client_app.post(address, form).status_code == 302

    [check] = row_of(v7, "single-camera")["checks"]
    assert (check["type"], check["category"], check["units"]) == ("unit_count", "camera", 2)


def test_a_stale_edit_form_keeps_what_was_typed(admin_client_app, admin_user, draft):
    address = reverse("rules-rule-edit", args=[draft.pk, "helmets"])
    form = fields_of(admin_client_app.get(address).content.decode())
    save(admin_user, draft, "helmets", page=99)

    stale = admin_client_app.post(address, {**form, "summary_en": "Mine"})

    html = stale.content.decode()
    assert stale.status_code == 400 and "changed this since you opened" in html and "Mine" in html
    # A second click on the same page does not overwrite what the other admin saved.
    assert admin_client_app.post(address, fields_of(html)).status_code == 400
    assert row_of(draft, "helmets")["page"] == 99


def test_the_draft_forms_that_go_back_to_the_page(admin_client_app, draft):
    rule = reverse("rules-rule", args=[draft.pk, "helmets"])
    seen = re.search(r'name="seen" value="(\w+)"', admin_client_app.get(rule).content.decode())
    remove = reverse("rules-rule-remove", args=[draft.pk, "helmets"])
    empty = admin_client_app.post(remove, {"seen": seen.group(1)}, follow=True)
    assert "Say why this rule goes." in empty.content.decode()
    data = {"seen": seen.group(1), "reason": "Gone"}
    assert admin_client_app.post(remove, data).status_code == 302
    assert admin_client_app.post(remove, data).status_code == 404  # a double click

    discard = reverse("rules-version-discard", args=[draft.pk])
    assert "Say why this draft" in admin_client_app.post(discard, follow=True).content.decode()
    done = admin_client_app.post(discard, {"reason": "Wrong"}, follow=True)
    assert "Discarded the draft 2027 V1." in done.content.decode()


def test_the_new_rule_names_its_old_confirmation(member_client, member, v7, draft, admin_user):
    confirmations.confirm(member, v7.rules.get(code="helmets").pk, "Told")
    confirmations.confirm(member, v7.rules.get(code="team-size").pk, "Eight")
    save(admin_user, draft, "team-size", quote_tr="Yeni metin")
    activate(admin_user, draft)

    same = member_client.get(reverse("rules-rule", args=[draft.pk, "helmets"])).content.decode()
    other = member_client.get(reverse("rules-rule", args=[draft.pk, "team-size"])).content.decode()

    assert f"Confirmed under 2026 V7 by {member.full_name}" in same and "is the same" in same
    assert "has changed since" in other
    assert "Not checked" in same


def test_typed_text_is_escaped(admin_client_app, admin_user, v7, draft):
    save(admin_user, draft, "helmets", summary_en="<script>x</script>", quote_tr="<b>k</b>")
    for address in (
        reverse("rules-diff", args=[v7.pk, draft.pk]),
        reverse("rules-version", args=[draft.pk]),
        reverse("rules-rule", args=[draft.pk, "helmets"]),
        reverse("rules-rule-edit", args=[draft.pk, "helmets"]),
    ):
        html = admin_client_app.get(address).content.decode()
        assert "<script>x" not in html and "<b>k</b>" not in html


def test_the_pages_take_a_fixed_number_of_queries(admin_client_app, admin_user, v7, draft, site):
    pages = [
        reverse("rules-versions"),
        reverse("rules-version", args=[draft.pk]),
        reverse("rules-diff", args=[v7.pk, draft.pk]),
        reverse("rules-version-activate", args=[draft.pk]),
        reverse("rules-rule-edit", args=[draft.pk, "mass-limit"]),
    ]

    def count():
        out = []
        for address in pages:
            with CaptureQueriesContext(connection) as captured:
                assert admin_client_app.get(address).status_code == 200
            out.append(len(captured))
        return out

    count()
    before = count()
    for code in ("helmets", "team-size", "team-leader"):
        save(admin_user, draft, code, summary_en="Other")
    assert count() == before
    assert max(before) <= 32, before
