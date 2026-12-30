"""The banner and the status light on every signed-in page, and the sentence after a save."""

import pytest
from django.db import DatabaseError, connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from logbook import services as log
from rules import banner, status
from rules.models import Alert, CheckState


def page(client, name="architecture", **extra):
    response = client.get(reverse(name), **extra)
    assert response.status_code == 200
    return response.content.decode()


@pytest.fixture
def two_cameras(active_check, site):
    check = active_check("unit_count")
    site.on("camera", units=2)
    return check


@pytest.mark.parametrize("role", ["viewer", "member", "admin"])
def test_everyone_approved_sees_the_banner(client, make_user, two_cameras, role):
    client.force_login(make_user(Role(role)))

    for name in ("architecture", "log", "inventory", "calendar", "rules"):
        html = page(client, name)
        assert "Broken rules, 1" in html
        assert '<span class="sr">Rules, 2026 V7: 1 broken, 0 to check</span>' in html


def test_not_on_sign_in_or_waiting_pages(client, pending, two_cameras):
    assert "rbanner" not in page(client, "account_login")
    client.force_login(pending)
    waiting = client.get("/accounts/awaiting-approval/").content.decode()
    assert "rbanner" not in waiting and 'class="lights"' not in waiting


def test_only_elimination_and_cannot_fly_raise_the_banner(viewer_client, active_check, site):
    active_check("measurement_max", outcome="mandatory")
    site.test(measured=[("failsafe_reaction", "9")])

    html = page(viewer_client)

    assert "rbanner" not in html
    assert "1 broken, 0 to check" in html


def test_a_line_reads_as_one_sentence(viewer_client, active_check, site):
    check = active_check("measurement_max", outcome="cannot_fly")
    check.rule.outcome_inferred, check.rule.other_pages = True, "61"
    check.rule.save()
    site.test(measured=[("failsafe_reaction", "6.2")])

    html = page(viewer_client)

    assert (
        'Cannot fly, <span lang="tr">UÇAMAZ</span>. Failsafe reaction time 6.2 seconds, '
        "limit 5 seconds. 2026 V7, pages 34 and 61, inferred from page 61" in html
    )


def test_an_alert_no_longer_proven_says_so(viewer_client, active_check, site):
    active_check("measurement_max")
    entry = site.test(measured=[("failsafe_reaction", "6")])
    log.delete_entry(site.member, entry.pk, "Typo")

    html = page(viewer_client)

    assert "Not confirmed fixed: failsafe reaction time was 6 seconds" in html
    # Counted apart, in violet: red is only for what is broken now.
    assert '<span class="sr">Rules, 2026 V7: 0 broken, 1 not confirmed, 0 to check</span>' in html
    assert "Rules not confirmed fixed, 1" in html and "Broken rules" not in html
    assert "rb-red" not in html and "li-w st-fail" not in html


def test_eliminated_comes_first_and_a_rule_has_one_line(active_check, site):
    active_check("measurement_max", outcome="cannot_fly")
    active_check("unit_count")
    site.test(measured=[("failsafe_reaction", "6")])
    site.on("camera", units=2)

    found = banner.load()

    assert [line.outcome for line in found.lines] == ["Eliminated", "Cannot fly"]
    assert found.more_phone.text == "1 more broken rule"
    assert (found.broken_serious, found.broken) == (2, 2)


def test_a_check_that_could_not_run_never_looks_like_all_well(viewer_client, two_cameras, site):
    Alert.objects.update(cleared_at=timezone.now(), clear_reason="compliant")
    CheckState.objects.update(status="compliant", error_at=timezone.now())

    html = page(viewer_client)

    assert "Rule checks that could not run" in html
    assert "1 could not run" in html
    assert "the check could not run" in html


def test_no_rulebook(viewer_client):
    assert '<span class="sr">Rules: no rulebook is active</span>' in page(viewer_client)


def test_a_failure_to_read_does_not_break_the_page(viewer_client, monkeypatch):
    def fail(now):
        raise DatabaseError("gone")

    monkeypatch.setattr(banner, "_read", fail)

    html = page(viewer_client)

    assert "Rule status unavailable" in html


def test_two_queries_for_any_data(active_check, site):
    def queries():
        with CaptureQueriesContext(connection) as captured:
            banner.load()
        return [q["sql"] for q in captured if q["sql"].startswith("SELECT")]

    active_check("unit_count")
    assert len(queries()) == 2
    active_check("measurement_max")
    site.on("camera", units=2)
    site.test(measured=[("failsafe_reaction", "6")])

    assert len(queries()) == 2


def test_the_counts_agree_with_the_rules_page(active_check, rows, site, member):
    active_check("unit_count")
    check = active_check("measurement_max")
    active_check("capability", outcome="mandatory")
    version = check.rule.version
    confirmed = rows.rule(version, outcome="cannot_fly")
    rows.confirmation(confirmed)
    rows.rule(version, outcome="eliminated")
    rows.rule(version, outcome="penalty")
    site.on("camera")
    site.test(measured=[("failsafe_reaction", "6")])
    version.refresh_from_db()

    views = status.rule_views(version, timezone.now())
    found = banner.load()

    assert found.broken == sum(v.status == status.BROKEN for v in views) == 1
    assert found.to_check == sum(v.serious and v.status == status.NOT_CHECKED for v in views) == 1


def test_what_is_broken_now_comes_before_what_is_not_confirmed(active_check, site):
    active_check("measurement_max", outcome="cannot_fly")
    active_check("unit_count")
    site.on("camera", units=2)
    site.part("camera")
    entry = site.test(measured=[("failsafe_reaction", "6")])
    log.delete_entry(site.member, entry.pk, "Typo")
    assert banner.load().more_phone.text == "1 more rule"

    site.test(measured=[("failsafe_reaction", "7")])
    found = banner.load()

    assert (found.broken, found.unconfirmed) == (2, 0)


# --- the sentence after a save ----------------------------------------------------------


def said(response) -> str:
    html = response.content.decode()
    return html.split('<ul class="msgs"')[1].split("</ul>")[0] if 'class="msgs"' in html else ""


def test_the_save_that_breaks_and_the_one_that_mends(member_client, active_check, site):
    active_check("unit_count")
    part = site.part("camera")
    site.unit(part)
    add = reverse("inventory-unit-add", args=[part.pk])

    broke = member_client.post(add, {"status": "on_aircraft"}, follow=True)

    assert "This breaks a rule: camera units on the aircraft 2, limit 1." in said(broke)

    unit = part.units.order_by("pk").last()
    move = reverse("inventory-unit-move", args=[part.pk, unit.pk])
    mended = member_client.post(move, {"status": "spare"}, follow=True)

    assert "Rule no longer broken: camera units on the aircraft." in said(mended)


def test_a_save_that_changes_no_alert_says_nothing_about_rules(member_client, active_check, site):
    active_check("unit_count")
    part = site.part("camera")

    response = member_client.post(
        reverse("inventory-unit-add", args=[part.pk]), {"status": "on_aircraft"}, follow=True
    )

    assert "rule" not in said(response).lower()


def test_a_rule_with_another_open_alert_is_not_called_mended(
    member_client, active_check, rows, mtype, site
):
    first = active_check("measurement_max")
    rows.check(first.rule, type="unit_count", category="camera", units=1)
    site.on("camera", units=2)
    site.test(day=1, measured=[("failsafe_reaction", "6")])

    good = {
        "date": timezone.localdate().isoformat(),
        "type": "test",
        "title": "Again",
        "result_zero": "success",
        "m-TOTAL_FORMS": "1",
        "m-INITIAL_FORMS": "0",
        "m-0-type": str(mtype("failsafe_reaction").pk),
        "m-0-value": "4",
        "i-TOTAL_FORMS": "0",
        "i-INITIAL_FORMS": "0",
    }
    response = member_client.post(reverse("log-new"), good, follow=True)

    assert Alert.objects.filter(cleared_at__isnull=False).count() == 1
    assert "no longer broken" not in said(response)
