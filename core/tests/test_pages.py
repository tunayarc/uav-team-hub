import pytest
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
        assert f">{item.label}</a>" in html


@pytest.mark.parametrize("name", SECTIONS)
def test_current_section_is_marked_active(viewer_client, name):
    response = viewer_client.get(reverse(name))

    active = [item for item in response.context["nav_items"] if item["active"]]
    assert [item["url"] for item in active] == [reverse(name)]
    assert 'aria-current="page"' in response.content.decode()


def test_pages_load_prototype_stylesheet(viewer_client):
    html = viewer_client.get(reverse("architecture")).content.decode()

    assert "css/hub.css" in html
    assert "css/site.css" in html


def test_sign_in_page_has_no_main_navigation(client, db):
    response = client.get(reverse("account_login"))

    assert response.status_code == 200
    assert response.context["nav_items"] == []


def test_header_shows_name_role_and_sign_out(viewer_client, viewer):
    html = viewer_client.get(reverse("architecture")).content.decode()

    assert viewer.full_name in html
    assert "Viewer" in html
    assert reverse("account_logout") in html
    assert reverse("team") not in html  # Team link is for admins only


def test_admin_sees_team_link(admin_client_app):
    html = admin_client_app.get(reverse("architecture")).content.decode()

    assert reverse("team") in html
