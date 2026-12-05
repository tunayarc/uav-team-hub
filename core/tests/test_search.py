import pytest
from django.urls import reverse

from core.search import search

URL = reverse("search")


@pytest.fixture
def ayse(make_user):
    return make_user(first_name="Ayşe", last_name="Yılmaz", department="MECH", subteam="structures")


@pytest.mark.parametrize("query", ["ayse", "AYŞE", "yilmaz", "Ayşe Yılmaz", "structures", "mech"])
def test_people_are_found_with_or_without_turkish_letters(ayse, query):
    [group] = search(query)

    assert group.label == "People"
    assert [r.title for r in group.results] == ["Ayşe Yılmaz"]


def test_every_word_must_match(ayse, make_user):
    make_user(first_name="Ayşe", last_name="Demir")

    [group] = search("ayse demir")

    assert [r.title for r in group.results] == ["Ayşe Demir"]


def test_blank_query_and_no_match_give_nothing(ayse):
    assert search("   ") == []
    assert search("zeppelin") == []


def test_renaming_keeps_search_text_current(ayse):
    ayse.last_name = "Öztürk"
    ayse.save(update_fields=["last_name"])

    assert search("ozturk")[0].results[0].title == "Ayşe Öztürk"
    assert search("yilmaz") == []


def test_search_page_lists_matches_and_explains_misses(viewer_client, ayse):
    html = viewer_client.get(URL, {"q": "yilmaz"}).content.decode()
    assert "Ayşe Yılmaz" in html
    assert reverse("person", args=[ayse.pk]) in html

    html = viewer_client.get(URL, {"q": "zeppelin"}).content.decode()
    assert "Nothing matches" in html


def test_search_needs_sign_in(client, db):
    response = client.get(URL, {"q": "x"})

    assert response.status_code == 302
