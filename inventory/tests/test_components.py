import csv
import io
import json
from decimal import Decimal

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.urls import reverse

from arch.models import Tpm
from inventory import services
from inventory.services import TAKEOFF_MASS_TPM, MassBudget, Unweighed

from .conftest import MODEL_FILE


@pytest.fixture
def fleet(node, make_part, make_unit):
    battery = make_part(name="=Pil Ş", pa_node=node("p_bat"), mass_g="1250")
    make_unit(battery, "on_aircraft")
    make_unit(battery, "on_aircraft")
    radio = make_part(name="Transmitter", category="radio", pa_node=node("p_bat"), mass_g="")
    make_unit(radio, "ground")
    make_part(name="Spare only", category="esc")
    return battery


def rows(client) -> list[list[str]]:
    response = client.get(reverse("inventory-components-csv"))
    assert response.status_code == 200
    assert response["Content-Type"] == "text/csv; charset=utf-8"
    assert response["Content-Disposition"].startswith('attachment; filename="components-')
    assert response.content.startswith(b"\xef\xbb\xbf")
    return list(csv.reader(io.StringIO(response.content.decode("utf-8-sig"))))


def test_the_list_groups_the_parts_in_use(viewer_client, fleet, rulebook):
    html = viewer_client.get(reverse("inventory-components")).content.decode()
    html = html.replace("\u00a0", " ")

    aircraft, ground = html.split('id="ground-h"')
    assert "=Pil Ş" in aircraft and "2 on aircraft" in aircraft and "2,500 g" in aircraft
    assert "<b>2,500 g of 4,000 g</b> on the aircraft in total · Margin 1,500 g" in aircraft
    assert "Transmitter" in ground and "Spare only" not in html


def test_the_csv_is_what_the_page_shows_and_runs_no_formula(viewer_client, fleet):
    table = rows(viewer_client)

    assert table[0][:3] == ["Group", "Category", "Part"]
    assert [(r[0], r[2]) for r in table[1:]] == [
        ("On aircraft", "'=Pil Ş"),
        ("Ground equipment", "Transmitter"),
    ]


def test_an_empty_list_says_what_to_do(viewer_client):
    html = viewer_client.get(reverse("inventory-components")).content.decode()
    assert "No parts in use on the aircraft or the ground yet" in html


def test_both_need_a_signed_in_person(client, pending, db):
    for name in ("inventory-components", "inventory-components-csv"):
        assert client.get(reverse(name)).status_code == 302
    client.force_login(pending)
    assert client.get(reverse("inventory-components-csv")).status_code == 302


def test_the_component_list_queries_do_not_grow(viewer_client, make_part, make_unit):
    def queries() -> int:
        with CaptureQueriesContext(connection) as captured:
            assert viewer_client.get(reverse("inventory-components")).status_code == 200
        return len(captured)

    make_unit(make_part(name="One"), "on_aircraft")
    queries()  # the first request also writes the session
    one = queries()
    for n in range(3):
        make_unit(make_part(name=f"More {n}"), "on_aircraft")
    assert queries() == one


# --- the architecture page --------------------------------------------------------------


def test_the_model_still_has_the_take_off_mass_measure():
    """A rename in data/model.json would leave the current value with nowhere to show."""
    model = json.loads(MODEL_FILE.read_text(encoding="utf-8"))
    assert [t for t in model["tpm"] if t[0] == TAKEOFF_MASS_TPM and t[1] == "kg"]


@pytest.mark.parametrize(
    "total, missing, text",
    [
        ("1840", [], "1.84 kg, margin 2.16 kg"),
        ("1840.5", [Unweighed(1, "ESC", 1)], "At least 1.8405 kg, margin at most 2.1595 kg"),
        ("4100", [], "4.1 kg, over the limit by 0.1 kg"),
        ("4100", [Unweighed(1, "ESC", 1)], "At least 4.1 kg, over the limit by at least 0.1 kg"),
    ],
)
def test_the_mass_in_kilograms(total, missing, text):
    assert MassBudget(Decimal(total), 1, missing, Decimal(4000)).kg_text == text


def test_the_measure_shows_the_mass_on_the_aircraft(viewer_client, fleet, rulebook):
    assert Tpm.objects.live().filter(key=TAKEOFF_MASS_TPM).exists()

    html = viewer_client.get(reverse("architecture"), {"layer": "sa"}).content.decode()

    assert "2.5 kg, margin 1.5 kg" in html


def test_the_pages_without_an_active_rulebook(viewer_client, fleet):
    """They show the mass, never a margin nobody can vouch for."""
    for name, query in (("inventory", {}), ("inventory-components", {})):
        html = viewer_client.get(reverse(name), query).content.decode()
        assert "No rulebook is active" in html and "Margin" not in html
        assert "mass-track" not in html
    html = viewer_client.get(reverse("architecture"), {"layer": "sa"}).content.decode()
    assert "2.5 kg, no rulebook is active" in html


def test_the_physical_layer_counts_and_lists_the_parts(viewer_client, member, fleet):
    address = reverse("architecture")

    response = viewer_client.get(address, {"layer": "pa", "node": "p_bat"})

    html = response.content.decode()
    assert "2 part types in the inventory." in html
    assert reverse("inventory-part", args=[fleet.pk]) in html
    counts = {n["key"]: n["parts"] for n in response.context["diagram"]["nodes"]}
    assert (counts["p_bat"], counts["p_fc"]) == (2, 0)
    assert '<span class="parts-n">2 parts</span>' in html

    for part in list(services.parts_for_node(fleet.pa_node)):
        for unit in part.units.live():
            services.delete_unit(member, part.pk, unit.pk, "Gone")
        services.delete_part_type(member, part.pk, "Gone")
    html = viewer_client.get(address, {"layer": "pa", "node": "p_bat"}).content.decode()
    assert "No inventory part is linked" in html
