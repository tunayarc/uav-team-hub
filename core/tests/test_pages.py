import pytest
from django.urls import reverse

from core.navigation import NAV_ITEMS

SECTIONS = [item.name for item in NAV_ITEMS]


@pytest.mark.parametrize("name", SECTIONS)
def test_section_page_renders_with_english_nav(client, name):
    response = client.get(reverse(name))

    assert response.status_code == 200
    html = response.content.decode()
    for item in NAV_ITEMS:
        assert f">{item.label}</a>" in html


@pytest.mark.parametrize("name", SECTIONS)
def test_current_section_is_marked_active(client, name):
    response = client.get(reverse(name))

    active = [item for item in response.context["nav_items"] if item["active"]]
    assert [item["url"] for item in active] == [reverse(name)]
    assert 'aria-current="page"' in response.content.decode()


def test_pages_load_prototype_stylesheet(client):
    html = client.get(reverse("architecture")).content.decode()

    assert "css/hub.css" in html
    assert "css/site.css" in html
