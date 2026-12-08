"""The Test analysis page and its admin panels."""

from datetime import date

import pytest
from django.urls import reverse

from logbook import services
from logbook.models import MeasurementType, TestRules

pytestmark = pytest.mark.django_db


@pytest.fixture
def tested(member, entry_data, imported, cap):
    for day in (1, 2, 3):
        services.create_entry(
            member,
            entry_data(type="test", date=date(2026, 12, day), title=f"Run {day}"),
            [(cap("fs"), "success")],
        )


def test_the_analysis_shows_each_capability_and_the_verified_badge(member_client, tested):
    html = member_client.get(reverse("analysis")).content.decode()
    assert "Failsafe" in html and "Verified" in html and "3 of 10" not in html
    assert "100%" in html and "Log a test" in html


def test_a_viewer_reads_but_has_no_log_a_test_link(viewer_client, tested):
    html = viewer_client.get(reverse("analysis")).content.decode()
    assert "Log a test" not in html and "Change the rule" not in html


def test_anonymous_is_sent_to_sign_in(client):
    assert client.get(reverse("analysis")).status_code == 302


@pytest.mark.parametrize(
    "name,args",
    [
        ("analysis-rule", []),
        ("analysis-type-add", []),
        ("analysis-type-edit", [1]),
        ("analysis-type-retire", [1]),
        ("analysis-type-restore", [1]),
    ],
)
def test_the_admin_writes_refuse_everyone_else(member_client, viewer_client, client, name, args):
    url = reverse(name, args=args)
    assert member_client.post(url, {}).status_code == 403
    assert member_client.get(url).status_code == 403


def test_an_admin_changes_the_rule_with_a_reason(admin_client_app, new_events):
    url = reverse("analysis-rule")
    admin_client_app.post(url, {"streak": "5", "reason": ""})
    assert TestRules.objects.get().verified_streak == 3
    admin_client_app.post(url, {"streak": "5", "reason": "judges fly twice"})
    assert TestRules.objects.get().verified_streak == 5
    assert [e.action for e in new_events()] == ["analysis.rule_change"]
    admin_client_app.post(url, {"streak": "99", "reason": "x"})
    assert TestRules.objects.get().verified_streak == 5


def test_an_admin_adds_edits_retires_and_restores_a_type(admin_client_app, new_events):
    admin_client_app.post(
        reverse("analysis-type-add"),
        {"code": "descent_rate", "label": "Descent rate", "unit": "m/s", "order": "7"},
    )
    kind = MeasurementType.objects.get(code="descent_rate")
    admin_client_app.post(
        reverse("analysis-type-edit", args=[kind.pk]),
        {"label": "Sink rate", "unit": "m/s", "order": "7", "code": "hacked"},
    )
    kind.refresh_from_db()
    assert kind.label == "Sink rate" and kind.code == "descent_rate"
    admin_client_app.post(reverse("analysis-type-retire", args=[kind.pk]))
    kind.refresh_from_db()
    assert kind.retired_at
    admin_client_app.post(reverse("analysis-type-restore", args=[kind.pk]))
    kind.refresh_from_db()
    assert kind.retired_at is None
    assert [e.action for e in new_events()] == [
        "measurement_type.create",
        "measurement_type.edit",
        "measurement_type.retire",
        "measurement_type.restore",
    ]


def test_a_bad_type_shows_its_error_inside_the_form(admin_client_app):
    response = admin_client_app.post(
        reverse("analysis-type-add"),
        {"code": "Bad Code!", "label": "x", "unit": "y", "order": "0"},
        follow=True,
    )
    assert 'class="ferr"' in response.content.decode()
    assert not MeasurementType.objects.filter(label="x").exists()
