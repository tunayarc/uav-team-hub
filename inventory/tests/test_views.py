from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from inventory import services
from inventory.services import MassBudget, Unweighed


def page(client, **query) -> str:
    response = client.get(reverse("inventory"), query)
    assert response.status_code == 200
    return response.content.decode().replace("\u00a0", " ")


def names(client, **query) -> list[str]:
    response = client.get(reverse("inventory"), query)
    return [card["part"].name for card in response.context["cards"]]


@pytest.mark.parametrize(
    "total, weighed, mass, margin",
    [
        ("1840", True, "1,840 g of 4,000 g", "Margin 2,160 g"),
        ("1840", False, "Mass: at least 1,840 g of 4,000 g", "Margin: at most 2,160 g"),
        ("4100.5", True, "4,100.5 g of 4,000 g", "Over the limit by 100.5 g"),
        (
            "4100",
            False,
            "Mass: at least 4,100 g of 4,000 g",
            "Margin: over the limit by at least 100 g",
        ),
    ],
)
def test_the_mass_is_never_described_as_better_than_it_is(total, weighed, mass, margin):
    missing = [] if weighed else [Unweighed(1, "ESC", 1)]
    budget = MassBudget(Decimal(total), 1, missing, Decimal(4000), "2026 V7")

    texts = (budget.mass_text, budget.margin_text)
    assert tuple(text.replace("\u00a0", " ") for text in texts) == (mass, margin)
    assert not any(" g" in text for text in texts), "a number and its unit stay on one line"
    assert "at least" not in margin or budget.over


def test_the_bar_fills_to_the_mass_and_marks_the_limit():
    under = MassBudget(Decimal(1000), 1, [], Decimal(4000))
    over = MassBudget(Decimal(5000), 1, [], Decimal(4000))

    assert (under.fill_percent, under.limit_percent) == ("25.0%", "100.0%")
    assert (over.fill_percent, over.limit_percent) == ("100.0%", "80.0%")


def test_the_list_shows_each_part_its_units_and_what_to_verify(
    viewer_client, member, make_part, make_unit, photo, rulebook
):
    battery = make_part(mass_g="1250", datasheet_url="")
    make_unit(battery, "on_aircraft")
    make_unit(battery, "spare")
    esc = make_part(name="ESC 80A", category="esc", mass_g="", manufacturer="")
    make_unit(esc, "on_aircraft")
    make_part(
        name="Old servo", category="servo", mass_g="", in_use=False, not_in_use_note="Stripped gear"
    )
    [image] = services.add_photos(member, battery.pk, [photo()])

    html = page(viewer_client)

    assert "Mass: at least 1,250 g of 4,000 g" in html and "Margin: at most 2,750 g" in html
    assert f'href="{reverse("inventory-part", args=[esc.pk])}">ESC 80A</a>' in html
    assert "The limit of 2026 V7 includes the payloads." in html
    assert "1 on aircraft · 1 spare" in html
    assert "To verify: datasheet" in html and "To verify: mass, manufacturer" in html
    assert "Not in use: Stripped gear" in html
    assert html.count("To verify:") == 2, "a part that is not in use has no badge"
    assert reverse("photo", kwargs={"kind": "part", "pk": image.pk, "size": "thumb"}) in html
    assert "<dd>≥ 1,250 g</dd>" in html


@pytest.mark.parametrize(
    "query, found",
    [
        ({}, ["6S LiPo 10000 mAh", "Old servo", "Pervane Şaftı"]),
        ({"category": "servo"}, ["Old servo"]),
        ({"status": "on_aircraft"}, ["6S LiPo 10000 mAh"]),
        ({"in_use": "no"}, ["Old servo"]),
        ({"in_use": "yes"}, ["6S LiPo 10000 mAh", "Pervane Şaftı"]),
        ({"to_verify": "yes"}, ["Pervane Şaftı"]),
        ({"q": "PERVANE safti"}, ["Pervane Şaftı"]),
        ({"q": "x" * 500}, []),
        (
            {"category": "nope", "status": "nope", "in_use": "maybe", "to_verify": "x"},
            ["6S LiPo 10000 mAh", "Old servo", "Pervane Şaftı"],
        ),
    ],
)
def test_filters(viewer_client, make_part, make_unit, query, found):
    make_unit(make_part(), "on_aircraft")
    make_part(name="Old servo", category="servo", in_use=False, not_in_use_note="Stripped gear")
    make_part(name="Pervane Şaftı", category="prop", mass_g="")

    assert names(viewer_client, **query) == found


def test_empty_states(viewer_client, make_part):
    assert "No parts yet" in page(viewer_client)
    make_part()
    assert "No parts match these filters" in page(viewer_client, q="zzz")


def test_deleted_parts_and_units_are_not_shown(viewer_client, member, make_part, make_unit):
    part = make_part()
    unit = make_unit(part, "on_aircraft")
    services.delete_unit(member, part.pk, unit.pk, "Crushed")
    assert "No units" in page(viewer_client)

    services.delete_part_type(member, part.pk, "Added twice")

    assert "No parts yet" in page(viewer_client)


def test_the_list_needs_an_approved_account(client, pending):
    assert client.get(reverse("inventory")).status_code == 302
    client.force_login(pending)  # not yet approved: treated as signed out
    assert client.get(reverse("inventory")).status_code == 302


def test_the_queries_do_not_grow_with_the_parts(viewer_client, member, make_part, make_unit, photo):
    def queries() -> int:
        with CaptureQueriesContext(connection) as captured:
            page(viewer_client)
        return len(captured)

    def add(name):
        part = make_part(name=name, mass_g="", specs="Pack: 6S")
        make_unit(part, "on_aircraft")
        services.add_photos(member, part.pk, [photo()])

    add("First")
    one = queries()
    add("Second")
    add("Third")

    assert queries() == one


def test_parts_are_found_by_the_search_page(viewer_client, make_part, make_unit):
    part = make_part(name="Pervane Şaftı", category="prop")
    make_unit(part)

    html = viewer_client.get(reverse("search"), {"q": "safti"}).content.decode()

    assert f'href="{reverse("inventory-part", args=[part.pk])}">Pervane Şaftı</a>' in html
    assert "Propeller · Leopard Power · 1 unit" in html
