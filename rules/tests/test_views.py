"""The Rules page, the rule page, confirmations and "Record corrected": every role on the
server, what each page offers, and a fixed number of queries."""

import re
from datetime import time, timedelta

import pytest
from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import connection, transaction
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from rules import confirmations, importer, services, status
from rules.audit_display import describe_rules
from rules.models import Alert, CheckState, Confirmation, Outcome


@pytest.fixture
def rulebook(imported, admin_user):
    """The real 2026 V7, active."""
    data, sha = importer.load(settings.BASE_DIR / "data/rules/2026-v7.json")
    draft = importer.import_rules(admin_user, data, file_sha256=sha).version
    services.activate_version(admin_user, draft.pk, "Season start")
    draft.refresh_from_db()
    return draft


def url(rule, name="rules-rule", *args):
    return reverse(name, args=[rule.version_id, rule.code, *args])


def views_of(version):
    return {v.rule.code: v for v in status.rule_views(version, timezone.now())}


def only_view(check):
    check.rule.version.refresh_from_db()
    return status.rule_views(check.rule.version, timezone.now(), pk=check.rule.pk)[0]


def page(client, address):
    response = client.get(address)
    assert response.status_code == 200
    return response.content.decode()


def client_of(client, make_user, role):
    if role == "anonymous":
        client.logout()
    elif role == "pending":
        client.force_login(make_user(Role.VIEWER, approved=False))
    else:
        client.force_login(make_user(Role(role)))
    return client


# --- reading ---------------------------------------------------------------------------

READERS = [("anonymous", 302), ("pending", 302), ("viewer", 200), ("member", 200), ("admin", 200)]


@pytest.mark.parametrize(("role", "code"), READERS)
def test_who_reads_the_rules(client, make_user, rulebook, role, code):
    rule = rulebook.rules.get(code="mass-limit")
    signed_in = client_of(client, make_user, role)

    assert signed_in.get(reverse("rules")).status_code == code
    assert signed_in.get(url(rule)).status_code == code


@pytest.mark.parametrize(("role", "code"), [("viewer", 404), ("member", 404), ("admin", 200)])
def test_a_draft_rule_is_for_admins_only(client, make_user, rows, role, code):
    rule = rows.rule()

    assert client_of(client, make_user, role).get(url(rule)).status_code == code


def test_no_active_rulebook(viewer_client):
    assert "No rulebook is active" in page(viewer_client, reverse("rules"))


def test_elimination_risks_come_first_and_the_rest_stays_closed(viewer_client, rulebook):
    html = page(viewer_client, reverse("rules"))

    assert 0 < html.index('id="g-eliminated"') < html.index('id="g-cannot_fly"')
    assert html.index('id="g-cannot_fly"') < html.index('id="g-mandatory"')
    assert '<details class="rgroup" id="g-mandatory">' in html
    assert 'id="g-broken"' not in html
    assert "Guide only" in html


def test_a_broken_rule_is_listed_first_with_what_it_found(viewer_client, rulebook, site):
    site.on("camera", units=2)

    html = page(viewer_client, reverse("rules"))

    assert html.index('id="g-broken"') < html.index('id="g-eliminated"')
    assert "Camera units on the aircraft: 2, limit 1" in html


def test_open_risks_are_folded_by_section_and_say_they_are_not_checked(
    viewer_client, rulebook, site
):
    site.on("camera", units=2)
    html = page(viewer_client, reverse("rules"))
    folds = html.split('<details class="rsec">')[1:]
    lines = [re.search(r"</svg>(\d+) not checked</span></summary>", one)[1] for one in folds]

    assert sum(int(one) for one in lines) == 37  # 38 without the broken one
    broken = html[html.index('id="g-broken"') : html.index('id="g-eliminated"')]
    assert "rsec" not in broken
    assert "rsec" not in page(viewer_client, reverse("rules") + "?status=not_checked")


def test_every_outcome_shows_its_turkish_term(viewer_client, rulebook):
    """D42: beside the English label, in the groups, in a filtered table and on the rule."""
    assert set(status.OUTCOME_TR) == set(Outcome)
    html = page(viewer_client, reverse("rules"))
    for term in status.OUTCOME_TR.values():
        assert f'<span class="tr" lang="tr">{term}</span>' in html
    found = page(viewer_client, reverse("rules") + "?q=team-size")
    assert '<td>Mandatory (<span lang="tr">ŞART</span>)</td>' in found
    rule = rulebook.rules.get(code="team-size")
    assert 'Mandatory (<span lang="tr">ŞART</span>)' in page(viewer_client, url(rule))


def test_a_mass_over_the_limit_lists_the_parts_behind_it(viewer_client, rulebook, site):
    light, heavy = site.on("other", "120.5"), site.on("airframe", "4120")

    html = page(viewer_client, url(rulebook.rules.get(code="mass-limit")))

    assert html.index(f"#unit-{heavy.pk}") < html.index(f"#unit-{light.pk}")
    assert '<span class="muted">4120 g</span>' in html and "120.5 g" in html


@pytest.mark.parametrize(("role", "links"), [("viewer", 0), ("admin", 1)])
def test_activity_links_a_rule_only_to_who_may_open_it(
    client, make_user, rulebook, rows, role, links
):
    """SPEC §3: each event links to its target. A draft is not found for others."""
    draft = rows.rule()
    user = make_user(Role(role))
    shown = describe_rules({str(draft.pk), str(rulebook.rules.get(code="helmets").pk)}, user)
    urls = {target.name: target.url for target in shown.values()}

    assert client_of(client, make_user, role).get(urls.pop("Helmets")).status_code == 200
    assert len([one for one in urls.values() if one]) == links


def test_the_filters_and_the_turkish_search(viewer_client, rulebook):
    found = page(viewer_client, reverse("rules") + "?q=UCUS+yuksekligi")
    assert "altitude-limit" in found and "team-size" not in found

    boxed = page(viewer_client, reverse("rules") + "?section=box&outcome=penalty&status=x")
    assert "box-holds-everything" in boxed and "box-cylinder" not in boxed
    assert 'data-status="1 rule"' in boxed

    assert "No rules match" in page(viewer_client, reverse("rules") + "?q=zzz")


def test_a_compliant_rule_says_so(viewer_client, rulebook, site):
    site.on("camera")

    assert views_of(rulebook)["single-camera"].label == "Compliant"


# --- confirmations ---------------------------------------------------------------------

WRITERS = [("anonymous", 302), ("pending", 302), ("viewer", 403), ("member", 302), ("admin", 302)]


@pytest.mark.parametrize(("role", "code"), WRITERS)
def test_who_confirms_and_withdraws(client, make_user, rulebook, member, role, code):
    rule = rulebook.rules.get(code="team-size")
    made = confirmations.confirm(member, rulebook.rules.get(code="team-leader").pk, "Ayşe")
    other = rulebook.rules.get(code="team-leader")
    signed_in = client_of(client, make_user, role)

    assert signed_in.post(url(rule, "rules-confirm"), {"note": "8 people"}).status_code == code
    withdrawn = signed_in.post(url(other, "rules-withdraw", made.pk), {"reason": "Left"})
    assert withdrawn.status_code == code

    allowed = role in ("member", "admin")
    assert Confirmation.objects.filter(rule=rule).exists() is allowed
    made.refresh_from_db()
    assert (made.withdrawn_at is not None) is allowed


@pytest.mark.parametrize("name", ["rules-confirm", "rules-withdraw", "rules-correct"])
def test_changes_are_posts(admin_client_app, rulebook, name):
    rule = rulebook.rules.get(code="team-size")

    address = url(rule, name, *([] if name == "rules-confirm" else [1]))

    assert admin_client_app.get(address).status_code == 405


def test_services_check_the_role_again(rulebook, viewer, member):
    rule = rulebook.rules.get(code="team-size")
    with pytest.raises(PermissionDenied):
        confirmations.confirm(viewer, rule.pk, "8 people")
    made = confirmations.confirm(member, rule.pk, "8 people")
    with pytest.raises(PermissionDenied):
        confirmations.withdraw(viewer, rule.pk, made.pk, "No")


def test_confirm_and_withdraw_are_audited_without_the_note(
    member_client, member, rulebook, new_events
):
    rule = rulebook.rules.get(code="team-size")
    start = len(new_events())

    member_client.post(url(rule, "rules-confirm"), {"note": "Eight of us, checked"})
    assert views_of(rulebook)["team-size"].label == "Compliant"
    html = page(member_client, url(rule))
    assert "Eight of us, checked" in html and member.full_name in html

    made = Confirmation.objects.get()
    member_client.post(url(rule, "rules-withdraw", made.pk), {"reason": "One left"})
    assert views_of(rulebook)["team-size"].label == "Not checked"

    confirmed, withdrawn = new_events()[start:]
    assert (confirmed.action, withdrawn.action) == ("rule.confirm", "rule.withdraw")
    assert confirmed.actor == member and withdrawn.reason == "One left"
    assert confirmed.after == {"confirmation": made.pk, "rule": "team-size", "version": "2026 V7"}
    assert "confirmed the rule" in page(member_client, url(rule))


def test_a_conduct_rule_means_the_team_was_told(member_client, rulebook):
    assert "The team has been briefed" in page(
        member_client, url(rulebook.rules.get(code="helmets"))
    )
    plain = page(member_client, url(rulebook.rules.get(code="team-size")))
    assert "The team has been briefed" not in plain


def test_an_empty_note_is_said_in_the_form(member_client, rulebook):
    rule = rulebook.rules.get(code="team-size")

    landed = member_client.post(url(rule, "rules-confirm"), {"note": "  "}, follow=True)

    assert "Say what you checked" in landed.content.decode()
    assert 'aria-invalid="true"' in landed.content.decode()
    assert not Confirmation.objects.exists()


def test_a_second_confirmation_is_a_message_not_an_error_page(member_client, rulebook):
    rule = rulebook.rules.get(code="team-size")
    member_client.post(url(rule, "rules-confirm"), {"note": "Yes"})

    landed = member_client.post(url(rule, "rules-confirm"), {"note": "Yes"}, follow=True)

    assert "has already confirmed it" in landed.content.decode()
    assert Confirmation.objects.count() == 1


def test_an_automatic_rule_cannot_be_confirmed(member_client, member, rulebook):
    rule = rulebook.rules.get(code="mass-limit")

    assert "rules-confirm" not in page(member_client, url(rule))
    member_client.post(url(rule, "rules-confirm"), {"note": "It is light"})
    assert not Confirmation.objects.exists()
    with pytest.raises(ValidationError):
        confirmations.confirm(member, rule.pk, "It is light")


def test_a_confirmation_older_than_the_activation_does_not_count(rulebook, member):
    rule = rulebook.rules.get(code="team-size")
    old = confirmations.confirm(member, rule.pk, "Before")
    # Set, not measured: two moments in a row can be the same on a slow clock.
    before = rulebook.activated_at - timedelta(seconds=1)
    type(old)._base_manager.filter(pk=old.pk).update(confirmed_at=before)
    assert views_of(rulebook)["team-size"].label == "Not checked"

    new = confirmations.confirm(member, rule.pk, "After")

    old.refresh_from_db()
    assert old.withdrawn_at is not None and new.withdrawn_at is None


def test_only_the_active_rulebook_is_confirmed(member, rows):
    with pytest.raises(ValidationError):
        confirmations.confirm(member, rows.rule().pk, "Yes")


# --- "Record corrected" (D73) --------------------------------------------------------------


@pytest.fixture
def cameras(active_check, site):
    """Two cameras on the aircraft: an open alert of the camera check."""
    check = active_check("unit_count")
    first = site.part("camera")
    second = site.part("camera")
    site.unit(first)
    site.unit(second)
    check.second = second
    return check


def refile(check, site):
    check.second.refresh_from_db()
    site.edit(check.second, category="other")


def offered(check, admin) -> bool:
    """What the page offers, checked against what the service would do."""
    one = only_view(check).checks[0]
    point = transaction.savepoint()
    try:
        services.close_as_corrected(admin, one.alert.pk, "Probe")
        accepted = True
    except ValidationError:
        accepted = False
    finally:
        transaction.savepoint_rollback(point)
    assert one.can_correct is accepted, (one.status, one.reason, one.errored)
    return accepted


def test_offered_only_when_history_alone_keeps_the_alert_open(cameras, site, admin_user):
    assert offered(cameras, admin_user) is False  # still two cameras
    assert "Have no more than 1 camera units" in only_view(cameras).checks[0].to_close

    refile(cameras, site)

    assert offered(cameras, admin_user) is True
    assert "“Record corrected”" in only_view(cameras).checks[0].to_close


def test_not_offered_while_data_is_missing(active_check, site, admin_user):
    check = active_check("measurement_max")
    entry = site.test(measured=[("failsafe_reaction", "6")])
    from logbook import services as log

    log.delete_entry(site.member, entry.pk, "Typo")

    assert offered(check, admin_user) is False
    assert only_view(check).label == "Not confirmed fixed"
    assert only_view(check).checks[0].to_close == "Log the measurement in the project log."


def test_not_offered_when_the_check_could_not_run(cameras, site, admin_user):
    refile(cameras, site)
    CheckState.objects.filter(check_row=cameras).update(error_at=timezone.now())

    one = only_view(cameras).checks[0]

    assert one.can_correct is False and "could not run" in one.to_close


@pytest.mark.parametrize(
    ("role", "code"),
    [("anonymous", 302), ("pending", 302), ("viewer", 403), ("member", 403), ("admin", 302)],
)
def test_who_closes_an_alert(client, make_user, cameras, site, role, code):
    refile(cameras, site)
    alert = Alert.objects.get()
    signed_in = client_of(client, make_user, role)

    response = signed_in.post(
        url(cameras.rule, "rules-correct", alert.pk), {"reason": "It is a flow sensor"}
    )

    assert response.status_code == code
    alert.refresh_from_db()
    assert (alert.cleared_at is not None) is (role == "admin")


@pytest.mark.parametrize(("role", "shown"), [("viewer", False), ("member", False), ("admin", True)])
def test_the_button_is_for_admins(client, make_user, cameras, site, role, shown):
    refile(cameras, site)

    html = page(client_of(client, make_user, role), url(cameras.rule))

    assert ("Close as “Record corrected”" in html) is shown
    assert "Only an admin can close it" in html


def test_an_alert_of_another_rule_is_not_found(admin_client_app, cameras, rows):
    alert = Alert.objects.get()
    other = rows.rule(cameras.rule.version)

    response = admin_client_app.post(url(other, "rules-correct", alert.pk), {"reason": "x"})

    assert response.status_code == 404


def test_a_refusal_after_the_data_changed_is_said_on_the_page(admin_client_app, cameras, site):
    refile(cameras, site)
    alert = Alert.objects.get()
    site.on("camera", units=2)  # at risk again: the page no longer offers the form

    landed = admin_client_app.post(
        url(cameras.rule, "rules-correct", alert.pk), {"reason": "x"}, follow=True
    )

    assert "does not show that the rule is met" in landed.content.decode()


def today(hour=10):
    return timezone.localdate(), time(hour, 0)


def motor_alert(active_check, site, clock):
    """An inspection at 10:00 and a different motor recorded at 11:00."""
    check = active_check("unchanged_since_inspection")
    motor = site.part("motor")
    old = site.unit(motor)
    clock.day(12, 6)  # 09:00 local
    mark = site.inspection(timezone.localdate(), time(10, 0))
    clock.day(12, 8)  # 11:00 local
    site.move(old, "spare")
    new = site.unit(site.part("motor"))
    return check, mark, old, new


def test_a_part_swapped_back_is_offered_and_stays_not_checked(
    active_check, site, clock, admin_user
):
    clock.day(10)
    check, _, old, new = motor_alert(active_check, site, clock)
    assert offered(check, admin_user) is False
    site.move(new, "spare")
    site.move(old, "on_aircraft")

    assert offered(check, admin_user) is True
    services.close_as_corrected(admin_user, Alert.objects.get().pk, "Recorded the wrong motor")
    assert only_view(check).label == "Not checked"


def test_a_late_entry_cannot_be_closed_with_the_true_time(active_check, site, clock, admin_user):
    """D74: a swap made before the inspection but recorded after it. The alert stays open;
    the app must not suggest another inspection time."""
    clock.day(10)
    check, *_ = motor_alert(active_check, site, clock)

    one = only_view(check).checks[0]

    assert offered(check, admin_user) is False
    assert "leave the inspection time as it is" in one.to_close


def test_the_calendar_form_says_to_record_the_parts_first(admin_client_app):
    html = page(admin_client_app, reverse("calendar"))

    assert "Record every part change first" in html
    assert "enter the time it was really passed" in html


# --- queries --------------------------------------------------------------------------------


def queries(client, address) -> int:
    with CaptureQueriesContext(connection) as captured:
        assert client.get(address).status_code == 200
    return len(captured)


def test_the_rules_page_takes_the_same_queries_for_any_data(member_client, member, rulebook, site):
    member_client.get(reverse("rules"))
    before = queries(member_client, reverse("rules"))

    for code in ("team-size", "team-leader", "helmets"):
        confirmations.confirm(member, rulebook.rules.get(code=code).pk, "Yes")
    site.on("camera", units=2)

    assert queries(member_client, reverse("rules")) == before
    assert before <= 14


def test_a_rule_page_takes_the_same_queries_for_any_data(admin_client_app, rulebook, site):
    address = url(rulebook.rules.get(code="single-camera"))
    site.on("camera", units=2)
    admin_client_app.get(address)
    before = queries(admin_client_app, address)

    for _ in range(3):
        site.on("camera")
    site.test(day=timedelta(days=1).days)

    assert queries(admin_client_app, address) == before
    assert before <= 22
