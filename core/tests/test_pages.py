import re
from pathlib import Path

import pytest
from django.conf import settings
from django.test import Client
from django.urls import reverse

from core.navigation import NAV_ITEMS

SECTIONS = [item.name for item in NAV_ITEMS]
# Every page of the site that is not part of signing in.
PRIVATE_PAGES = [*SECTIONS, "team"]


@pytest.mark.parametrize("name", PRIVATE_PAGES)
def test_anonymous_visitor_is_sent_to_sign_in(client, db, name):
    url = reverse(name)

    response = client.get(url)

    assert response.status_code == 302
    assert response["Location"] == f"{reverse('account_login')}?next={url}"


@pytest.mark.parametrize("name", SECTIONS)
def test_section_page_renders_with_english_nav(viewer_client, name):
    response = viewer_client.get(reverse(name))

    assert response.status_code == 200
    html = response.content.decode()
    for item in NAV_ITEMS:
        assert f"<span>{item.label}</span></a>" in html  # desktop rail
        if item.tab:
            assert f"<span>{item.short}</span></a>" in html  # phone tab bar


@pytest.mark.parametrize("name", SECTIONS)
def test_current_section_is_marked_active(viewer_client, name):
    response = viewer_client.get(reverse(name))

    active = [item for item in response.context["nav_items"] if item["active"]]
    assert [item["url"] for item in active] == [reverse(name)]
    assert 'aria-current="page"' in response.content.decode()


def test_pages_load_tokens_then_site_stylesheet(viewer_client):
    html = viewer_client.get(reverse("architecture")).content.decode()

    assert html.index("css/tokens.css") < html.index("css/site.css")
    assert "hub.css" not in html


def test_sign_in_page_has_no_main_navigation(client, db):
    response = client.get(reverse("account_login"))

    assert response.status_code == 200
    assert response.context["nav_items"] == []


def test_header_shows_name_role_and_sign_out(viewer_client, viewer):
    html = viewer_client.get(reverse("architecture")).content.decode()

    assert viewer.full_name in html
    assert "Viewer" in html
    assert reverse("account_logout") in html
    assert reverse("team") in html  # the roster is for everyone (D34)


@pytest.mark.parametrize(("role", "shown"), [("viewer", False), ("member", True), ("admin", True)])
def test_new_entry_button_is_for_members_and_admins(client, make_user, role, shown):
    client.force_login(make_user(role))

    html = client.get(reverse("log")).content.decode()

    assert (reverse("log-new") in html) is shown


@pytest.mark.parametrize(("role", "status"), [("viewer", 403), ("member", 200), ("admin", 200)])
def test_new_entry_page_needs_member_role(client, make_user, role, status):
    client.force_login(make_user(role))

    assert client.get(reverse("log-new")).status_code == status


def test_every_main_page_has_a_title_block(viewer_client):
    for item in NAV_ITEMS:
        html = viewer_client.get(reverse(item.name)).content.decode()
        assert 'class="tblock"' in html, item.name
        assert "Fixed-wing UAV, TEKNOFEST 2027" in html


def test_header_shows_countdowns_and_phase_bar(viewer_client):
    html = viewer_client.get(reverse("architecture")).content.decode()

    assert "Next deadline" in html
    assert "Competition" in html and "T−" in html
    assert 'class="phases"' in html
    assert "Project Presentation Report (PSR) submission" in html  # seeded (D32)
    assert "Estimated" in html


def test_phase_bar_is_one_line_with_a_next_label_and_an_expand_control(viewer_client):
    html = viewer_client.get(reverse("architecture")).content.decode()
    bar = html.split('class="ph-bar"')[1].split('class="ph-full"')[0]

    assert bar.count('class="ph-next"') == 1 and "Next: <b>" in bar  # the only label
    assert '<span class="today"' in bar
    assert 'aria-controls="phases-full"' in bar
    assert '<span class="tip">' in bar  # name, dates, status and days on hover or tap
    assert 'href="/calendar/">Open the Calendar</a>' in html


def test_new_entry_is_quiet_not_the_primary_button(member_client):
    html = member_client.get(reverse("architecture")).content.decode()

    assert '<a class="btn newentry"' in html
    assert "btn pri" not in html.split("</header>")[0]


def test_page_follows_device_theme_until_one_is_chosen(viewer_client, viewer):
    assert "data-theme" not in viewer_client.get(reverse("log")).content.decode()[:200]

    viewer.theme = "dark"
    viewer.save(update_fields=["theme"])

    assert (
        '<html lang="en" data-theme="dark">' in viewer_client.get(reverse("log")).content.decode()
    )


def test_robots_txt_disallows_everything_without_sign_in(client, db):
    response = client.get("/robots.txt")

    assert response.status_code == 200
    assert response["Content-Type"].startswith("text/plain")
    assert response.content.decode().splitlines() == ["User-agent: *", "Disallow: /"]


@pytest.mark.parametrize("name", ["account_login", "architecture"])
def test_every_page_says_noindex_and_has_the_favicon(viewer_client, name):
    signed_out = Client()
    response = (signed_out if name == "account_login" else viewer_client).get(reverse(name))

    html = response.content.decode()
    assert '<meta name="robots" content="noindex, nofollow">' in html
    assert 'rel="icon" href="/static/img/favicon.svg" type="image/svg+xml"' in html


def test_favicon_is_generated_from_the_brand_token_and_logo_mark():
    """tokens.py writes the favicon: the logo mark in the brand token (light and dark)."""
    root = Path(settings.BASE_DIR)
    svg = (root / "static" / "img" / "favicon.svg").read_text(encoding="utf-8")
    tokens = (root / "static" / "css" / "tokens.css").read_text(encoding="utf-8")
    light, dark = re.search(r"--brand:light-dark\((#[0-9a-f]+),(#[0-9a-f]+)\)", tokens).groups()
    assert f"svg{{color:{light}}}" in svg and f"svg{{color:{dark}}}" in svg
    mark = re.search(
        r'<symbol id="i-mark"[^>]*>(.*?)</symbol>',
        (root / "templates" / "_icons.html").read_text(encoding="utf-8"),
        re.S,
    )
    assert mark.group(1) in svg
