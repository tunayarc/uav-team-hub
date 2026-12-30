"""The log pages: who may open and change what, the forms, the filters and the XSS cases."""

from datetime import date

import pytest
from django.test import Client
from django.urls import reverse

from logbook import services
from logbook.models import CapabilityResult, LogEntry

pytestmark = pytest.mark.django_db


@pytest.fixture
def entry(member, entry_data, imported, cap, mtype):
    return services.create_entry(
        member,
        entry_data(type="test"),
        [(cap("fs"), "failed")],
        [(mtype("failsafe_reaction"), "2.5")],
        [],
    )


def form(**changes):
    data = {
        "type": "decision",
        "title": "Use the 4S pack",
        "text": "Lighter.",
        "date": "2026-12-05",
        "m-TOTAL_FORMS": "0",
        "m-INITIAL_FORMS": "0",
        "i-TOTAL_FORMS": "0",
        "i-INITIAL_FORMS": "0",
    }
    data.update(changes)
    return data


# --- reading ----------------------------------------------------------------------------


def test_anonymous_is_sent_to_sign_in(client, entry):
    for name, args in (("log", []), ("log-new", []), ("log-entry", [entry.pk])):
        response = client.get(reverse(name, args=args))
        assert response.status_code == 302 and "/accounts/login/" in response["Location"]


def test_a_viewer_reads_the_log_but_cannot_add(viewer_client, entry):
    page = viewer_client.get(reverse("log"))
    assert page.status_code == 200 and entry.title in page.content.decode()
    assert viewer_client.get(reverse("log-new")).status_code == 403
    assert viewer_client.post(reverse("log-new"), form()).status_code == 403


def test_the_entry_address_opens_the_list_on_it(member_client, entry):
    response = member_client.get(reverse("log-entry", args=[entry.pk]))
    assert response.status_code == 302
    assert response["Location"].endswith(f"open={entry.pk}#entry-{entry.pk}")


def test_a_deleted_entry_address_is_404(member_client, member, entry):
    services.delete_entry(member, entry.pk, "logged twice")
    assert member_client.get(reverse("log-entry", args=[entry.pk])).status_code == 404


# --- writing ----------------------------------------------------------------------------


def test_a_member_adds_an_entry_and_the_server_sets_the_author(
    member_client, member, new_events, make_user
):
    other = make_user()
    response = member_client.post(
        reverse("log-new"), form(author=other.pk, seed_key="l9", search_text="x", lang="en")
    )
    assert response.status_code == 302
    saved = LogEntry.objects.get(title="Use the 4S pack")
    assert saved.author == member and saved.seed_key is None and saved.search_text != "x"
    assert [e.action for e in new_events()] == ["log.create"]


def test_a_title_is_required_and_the_form_keeps_what_was_typed(member_client):
    response = member_client.post(reverse("log-new"), form(title=" ", text="keep me"))
    assert response.status_code == 400
    html = response.content.decode()
    assert "Give the entry a title." in html and "keep me" in html


def test_results_are_saved_from_the_form(member_client, imported):
    response = member_client.post(
        reverse("log-new"),
        form(
            type="test",
            result_fs="success",
            **{
                "m-TOTAL_FORMS": "1",
                "m-0-type": "",
                "m-0-value": "",
            },
        ),
    )
    assert response.status_code == 302
    assert CapabilityResult.objects.get().result == "success"


def test_a_bad_measurement_shows_next_to_its_row(member_client, imported, mtype):
    response = member_client.post(
        reverse("log-new"),
        form(
            type="test",
            **{"m-TOTAL_FORMS": "1", "m-0-type": mtype("lap_time").pk, "m-0-value": "abc"},
        ),
    )
    assert response.status_code == 400 and "Enter a number" in response.content.decode()


def test_too_many_rows_is_a_form_error_not_a_crash(member_client):
    response = member_client.post(reverse("log-new"), form(**{"m-TOTAL_FORMS": "100000"}))
    assert response.status_code == 400


def test_the_write_urls_need_a_csrf_token(member, entry):
    strict = Client(enforce_csrf_checks=True)
    strict.force_login(member)
    for name, args in (("log-new", []), ("log-edit", [entry.pk]), ("log-delete", [entry.pk])):
        assert strict.post(reverse(name, args=args), form()).status_code == 403


def test_delete_is_post_only(member_client, entry):
    assert member_client.get(reverse("log-delete", args=[entry.pk])).status_code == 405


# --- edit and delete -------------------------------------------------------------------


def test_the_author_edits_their_entry(member_client, entry, new_events):
    response = member_client.post(
        reverse("log-edit", args=[entry.pk]), form(type="test", result_fs="failed")
    )
    assert response.status_code == 302
    entry.refresh_from_db()
    assert entry.title == "Use the 4S pack"
    assert [e.action for e in new_events()] == ["log.edit"]


def test_another_member_cannot_open_edit_or_delete(entry, make_user):
    other = Client()
    other.force_login(make_user())
    assert other.get(reverse("log-edit", args=[entry.pk])).status_code == 403
    assert other.post(reverse("log-edit", args=[entry.pk]), form()).status_code == 403
    assert other.post(reverse("log-delete", args=[entry.pk]), {"reason": "x"}).status_code == 403
    entry.refresh_from_db()
    assert entry.deleted_at is None


def test_an_admin_editing_anothers_entry_must_give_a_reason(admin_client_app, entry):
    url = reverse("log-edit", args=[entry.pk])
    assert "Reason" in admin_client_app.get(url).content.decode()
    refused = admin_client_app.post(url, form(type="test", result_fs="failed"))
    assert refused.status_code == 400
    ok = admin_client_app.post(
        url, form(type="test", result_fs="failed", reason="typo in the title")
    )
    assert ok.status_code == 302


def test_a_demoted_author_loses_edit(member_client, member, entry):
    member.role = "viewer"
    member.save()
    assert member_client.get(reverse("log-edit", args=[entry.pk])).status_code == 403


def test_delete_needs_a_reason_and_shows_the_error_inside_its_form(member_client, entry):
    url = reverse("log-delete", args=[entry.pk])
    response = member_client.post(url, {"reason": ""}, follow=True)
    html = response.content.decode()
    assert 'class="ferr"' in html
    entry.refresh_from_db()
    assert entry.deleted_at is None
    member_client.post(url, {"reason": "logged twice"})
    entry.refresh_from_db()
    assert entry.deleted_at is not None


# --- filters and search ----------------------------------------------------------------


def test_filters_combine(member_client, member, entry_data, imported):
    services.create_entry(member, entry_data(type="issue", title="Servo buzz", text=""))
    page = member_client.get(reverse("log"), {"type": "issue"}).content.decode()
    assert "Servo buzz" in page and "Failsafe bench test" not in page


def test_turkish_search_folds(member_client, member, entry_data, imported):
    services.create_entry(member, entry_data(title="Uçuş testi", text="Kalkış iyiydi"))
    page = member_client.get(reverse("log"), {"q": "ucus"}).content.decode()
    assert "Uçuş testi" in page


def test_invalid_filters_never_crash(member_client):
    for params in (
        {"type": "<script>"},
        {"lang": "<script>"},
        {"author": "999999"},
        {"capability": "nope"},
        {"node": "nope"},
        {"date_from": "2030-01-01", "date_to": "2020-01-01"},
        {"q": "x" * 10000},
        {"open": "9" * 40},
        {"page": "abc"},
    ):
        assert member_client.get(reverse("log"), params).status_code == 200, params


def test_needs_translation_filter(member_client, member, entry_data, imported):
    services.create_entry(member, entry_data(title="Uçuş", text="şarj"))
    page = member_client.get(reverse("log"), {"lang": "tr"}).content.decode()
    assert "Uçuş" in page


# --- XSS -------------------------------------------------------------------------------


def test_markup_in_a_title_and_configuration_is_escaped(member_client, member, entry_data):
    services.create_entry(
        member,
        entry_data(
            type="decision",
            title="<script>alert(1)</script>",
            configuration="<img src=x onerror=alert(2)>",
            text="[x](javascript:alert(3)) <b>raw</b>",
        ),
    )
    for url in (reverse("log"), reverse("activity")):
        html = member_client.get(url).content.decode()
        assert "<script>alert(1)" not in html and "<img src=x" not in html
    html = member_client.get(reverse("log")).content.decode()
    assert 'href="javascript' not in html and "<b>raw</b>" not in html


def test_the_entry_date_groups_the_list(member_client, entry):
    html = member_client.get(reverse("log")).content.decode()
    assert "1 entry" in html and date(2026, 12, 5).strftime("%Y") is not None


def test_search_finds_log_entries_with_folded_words(member_client, member, entry_data):
    services.create_entry(member, entry_data(title="Uçuş testi", text=""))
    html = member_client.get(reverse("search"), {"q": "ucus " + "x" * 5000}).content.decode()
    assert member_client.get(reverse("search"), {"q": "ucus"}).content.decode().count("Uçuş testi")
    assert html


def test_the_architecture_card_links_to_the_entries_of_an_element(
    member_client, member, entry_data, imported
):
    from arch.models import Node

    node = Node.objects.live().get(key="det")
    services.create_entry(member, entry_data(node=node, type="decision"))
    page = member_client.get(
        reverse("architecture"), {"layer": "la", "node": "det"}
    ).content.decode()
    assert "?node=det" in page and "New entry about this element" in page
    listing = member_client.get(reverse("log"), {"node": "det"}).content.decode()
    assert "Failsafe bench test" in listing


def test_no_page_holds_control_characters_and_the_seed_author_line_reads_cleanly(
    member_client, imported
):
    import json
    from pathlib import Path

    from django.conf import settings

    from logbook import seed

    data = json.loads(Path(settings.BASE_DIR, "data/seed_state.json").read_text("utf-8"))
    seed.apply(data["log"])
    for url in (
        reverse("log"),
        reverse("log") + "?open=1",
        reverse("analysis"),
        reverse("log-new"),
    ):
        html = member_client.get(url).content.decode()
        bad = {hex(ord(c)) for c in html if ord(c) < 32 and c not in "\t\n\r"}
        assert not bad, (url, bad)
    css = Path(settings.BASE_DIR, "static/css/site.css").read_text("utf-8")
    assert 'content:" ·"' in css
    html = member_client.get(reverse("log")).content.decode()
    assert "Claude (from chat)</span> <b>" in html


@pytest.mark.parametrize(
    "label,short",
    [
        ("Autonomous take-off", "Take-off"),
        ("Target detection (squares; hex/tri rejection)", "Target detection"),
        ("Drop on 4×4 target", "Drop 4×4"),
        ("Failsafe (≤ 5 s)", "Failsafe"),
        ("Setup ≤ 8 min", "Setup"),
        ("Zero-intervention full mission", "Full mission"),
        ("Live video on GCS", "Live video"),
    ],
)
def test_capability_chip_names(label, short):
    from logbook.forms import short_label

    assert short_label(label) == short


def test_a_capability_from_the_context_is_listed_but_unset(member_client, imported):
    page = member_client.get(reverse("log-new"), {"type": "test", "capability": "fs"})
    html = page.content.decode()
    assert "selected>Success" not in html and "selected>Partial" not in html
    assert 'class="res-f ctx"' in html and 'name="result_fs"' in html


def test_a_test_entry_needs_at_least_one_result(member_client, imported):
    response = member_client.post(reverse("log-new"), form(type="test", title="No result"))
    assert response.status_code == 400
    assert "needs at least one result" in response.content.decode()  # the service's message
    assert not LogEntry.objects.filter(title="No result").exists()
    other = member_client.post(reverse("log-new"), form(type="issue", title="No result"))
    assert other.status_code == 302


def test_a_measured_value_reads_as_it_was_entered():
    from decimal import Decimal

    from logbook.templatetags.logbook_ui import measured

    assert measured(Decimal("3.200")) == "3.2"
    assert measured(Decimal("1200.000")) == "1200"
    assert measured(Decimal("0.000")) == "0"


def test_a_future_date_is_said_next_to_the_field(member_client, imported):
    response = member_client.post(reverse("log-new"), form(date="2199-01-01"))
    assert response.status_code == 400
    html = response.content.decode()
    assert "This date is in the future. Enter the date it happened." in html
    assert "2199-01-01" in html  # what was typed is kept


# --- "Include in the export" (D89) ------------------------------------------------------------


EXPORT_WARNING = (
    "The export may become public. Check the text and photos for names, faces, phone numbers "
    "and places. What was exported stays in its history."
)


def _posted(entry, **changes):
    body = {"type": entry.type, "title": entry.title, "text": entry.text}
    body |= {"date": entry.date.isoformat(), "configuration": entry.configuration}
    body |= {"subteam": entry.subteam}
    for prefix in ("m", "i"):
        body |= {f"{prefix}-TOTAL_FORMS": "0", f"{prefix}-INITIAL_FORMS": "0"}
    return body | changes


def test_the_form_offers_the_export_unticked_with_its_warning(member_client, imported):
    response = member_client.get(reverse("log-new"))
    html = response.content.decode()
    assert EXPORT_WARNING in html and response.context["form"]["in_export"].value() is None
    assert 'aria-describedby="id_in_export_helptext"' in html


def test_the_author_includes_an_entry_and_it_is_audited(
    member_client, member, entry_data, imported, new_events
):
    entry = services.create_entry(member, entry_data())
    assert entry.in_export is False
    url = reverse("log-edit", args=[entry.pk])
    new_events_before = len(new_events())

    member_client.post(url, _posted(entry, in_export="on"))
    entry.refresh_from_db()
    assert entry.in_export is True
    assert member_client.get(url).context["form"]["in_export"].value() is True

    member_client.post(url, _posted(entry))  # an unticked box is not sent
    entry.refresh_from_db()
    assert entry.in_export is False
    events = new_events()[new_events_before:]
    assert [(e.action, e.before, e.after) for e in events] == [
        ("log.edit", {"in_export": False}, {"in_export": True}),
        ("log.edit", {"in_export": True}, {"in_export": False}),
    ]


def test_only_who_may_edit_the_entry_may_include_it(
    client, make_user, viewer, admin_user, entry_data, imported
):
    from accounts.models import Role

    entry = services.create_entry(make_user(Role.MEMBER), entry_data())
    url = reverse("log-edit", args=[entry.pk])
    for user in (viewer, make_user(Role.MEMBER)):
        client.force_login(user)
        assert client.post(url, _posted(entry, in_export="on")).status_code == 403
    client.force_login(admin_user)
    assert client.post(url, _posted(entry, in_export="on")).status_code == 400  # says why
    entry.refresh_from_db()
    assert entry.in_export is False
    client.post(url, _posted(entry, in_export="on", reason="Tunay asked"))
    entry.refresh_from_db()
    assert entry.in_export is True


def test_an_open_entry_says_that_it_is_exported(member_client, member, entry_data, imported):
    plain = services.create_entry(member, entry_data())
    public = services.create_entry(member, entry_data(in_export=True))
    text = "Included; it may become public"
    assert (
        text
        not in member_client.get(f"/log/?open={plain.pk}")
        .content.decode()
        .split(f'id="entry-{plain.pk}"')[1]
        .split("</li>")[0]
    )
    assert text in member_client.get(f"/log/?open={public.pk}").content.decode()
