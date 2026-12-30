"""What the inventory computes: to verify, the mass budget, the component list and its CSV,
the filters, and how its events read on the Activity page."""

import csv
import io
from decimal import Decimal

import pytest
from django.utils import timezone

from audit.models import AuditEvent
from audit.targets import describe, describe_changes, describe_phrases
from core.csvfile import csv_text
from core.search import search
from inventory import services
from inventory.models import PartType
from rules.models import RulebookVersion, RuleCheck


def names(parts):
    return {p.name for p in parts}


# --- to verify -----------------------------------------------------------------------------


def test_to_verify_names_what_is_missing(make_part):
    assert services.to_verify(make_part()) == []
    bare = make_part(name="Bare", mass_g="", manufacturer="", datasheet_url="")
    assert services.to_verify(bare) == ["mass", "datasheet", "manufacturer"]


def test_a_link_or_a_live_document_counts_as_the_datasheet(member, make_part, pdf):
    part = make_part(datasheet_url="")
    assert services.to_verify(part) == ["datasheet"]

    first = services.add_document(member, part.pk, pdf(), "Datasheet", "compiled")
    second = services.add_document(member, part.pk, pdf(), "Manual", "official")
    assert services.to_verify(part) == []
    services.delete_document(member, part.pk, first.pk, "Old")
    assert services.to_verify(part) == []
    services.delete_document(member, part.pk, second.pk, "Old")
    assert services.to_verify(part) == ["datasheet"]


def test_the_to_verify_filter_and_the_badge_agree(member, make_part, pdf):
    make_part(name="complete")
    make_part(name="no mass", mass_g="")
    make_part(name="no manufacturer", manufacturer="")
    make_part(name="no datasheet", datasheet_url="")
    with_file = make_part(name="with a document", datasheet_url="")
    services.add_document(member, with_file.pk, pdf(), "Datasheet", "official")
    make_part(name="not in use", mass_g="", in_use=False, not_in_use_note="Cracked")
    deleted_file = make_part(name="document deleted", datasheet_url="")
    gone = services.add_document(member, deleted_file.pk, pdf(), "Datasheet", "official")
    services.delete_document(member, deleted_file.pk, gone.pk, "Wrong part")

    found = names(services.filter_parts({"to_verify": True}))

    assert found == {"no mass", "no manufacturer", "no datasheet", "document deleted"}
    in_use = PartType.objects.live().filter(in_use=True)
    assert found == {p.name for p in in_use if services.to_verify(p)}
    off = PartType.objects.get(name="not in use")
    assert services.to_verify(off) == ["mass"], "its own page still says what is missing"


def test_a_revision_is_shown_as_rev_and_stored_as_typed(make_part, make_unit, new_events):
    part = make_part(name="Wing", make="custom", revision="B", mass_g="")
    make_unit(part, "on_aircraft")

    assert str(part) == "Wing Rev B" and part.revision == "B"
    assert str(make_part(name="Tail", make="custom", revision="Rev C")) == "Tail Rev C"
    assert [item.name for item in services.mass_budget().unweighed] == ["Wing Rev B"]
    unit_added = [e for e in new_events() if e.action == "unit.create"]
    assert unit_added[0].after["part_name"] == "Wing B", "audit records keep their form"
    assert names(services.filter_parts({"q": "wing rev b"})) == {"Wing"}
    found = [r.title for group in search("Wing Rev B") for r in group.results]
    assert found == ["Wing Rev B"]


# --- the mass budget -------------------------------------------------------------------------


def test_only_units_on_the_aircraft_count(member, make_part, make_unit, rulebook):
    part = make_part(mass_g="0.1")
    for status in ("on_aircraft",) * 3 + ("ground", "spare", "ordered", "faulty", "retired"):
        make_unit(part, status)
    gone = make_unit(part, "on_aircraft")
    services.delete_unit(member, part.pk, gone.pk, "Lost")

    budget = services.mass_budget()

    assert budget.total_g == Decimal("0.3")  # exactly, not 0.30000000000000004
    assert budget.margin_g == Decimal("3999.7") and budget.units == 3
    assert budget.complete and not budget.over


def test_an_empty_aircraft_has_the_whole_margin(rulebook):
    budget = services.mass_budget()

    assert (budget.total_g, budget.margin_g, budget.units, budget.complete) == (0, 4000, 0, True)


def test_parts_not_weighed_are_listed_once_with_their_units(make_part, make_unit):
    weighed = make_part(name="Weighed", mass_g="1500")
    motor = make_part(name="Motor", mass_g="")
    spare = make_part(name="Spare only", mass_g="")
    make_unit(weighed, "on_aircraft")
    make_unit(motor, "on_aircraft")
    make_unit(motor, "on_aircraft")
    make_unit(spare, "spare")

    budget = services.mass_budget()

    assert budget.unweighed == [services.Unweighed(motor.pk, "Motor", 2)]
    assert not budget.complete and budget.total_g == 1500 and budget.units == 3


@pytest.mark.parametrize(("mass", "over"), [("4000", False), ("4000.1", True)])
def test_exactly_the_limit_is_not_over_it(make_part, make_unit, rulebook, mass, over):
    make_unit(make_part(mass_g=mass), "on_aircraft")

    assert services.mass_budget().over is over


def test_the_limit_is_the_one_of_the_active_rulebook(make_part, make_unit, rulebook):
    make_unit(make_part(mass_g="3600"), "on_aircraft")
    budget = services.mass_budget()
    assert (budget.limit_g, budget.rulebook, budget.over) == (4000, "2026 V7", False)

    RuleCheck.objects.update(limit=3500)
    assert services.mass_budget().over


def test_without_a_limit_the_mass_is_shown_with_no_margin(make_part, make_unit, rulebook):
    make_unit(make_part(mass_g="5000"), "on_aircraft")
    rules = RuleCheck.objects.all()
    rules.update(deleted_at=timezone.now(), deleted_by=rulebook.activated_by, delete_reason="x")
    budget = services.mass_budget()
    assert budget.margin_text == "2026 V7 has no mass limit"
    assert budget.kg_text == "5 kg, 2026 V7 has no mass limit"

    RulebookVersion.objects.update(status="archived")
    budget = services.mass_budget()
    assert budget.mass_text.replace("\u00a0", " ") == "5,000 g"
    assert budget.margin_text == "No rulebook is active"
    assert budget.kg_text == "5 kg, no rulebook is active"
    assert budget.margin_g is None and not budget.over


# --- the component list ------------------------------------------------------------------------


@pytest.fixture
def components(make_part, make_unit):
    motor = make_part(name="Motor", category="motor", mass_g="243")
    for status in ("on_aircraft", "on_aircraft", "ground", "spare"):
        make_unit(motor, status)
    charger = make_part(name="Charger", category="gcs", mass_g="")
    make_unit(charger, "ground")
    make_unit(make_part(name="Only spare"), "spare")
    make_unit(make_part(name="Unused", in_use=False, not_in_use_note="Too heavy"), "spare")
    return services.component_list()


def test_parts_are_grouped_by_where_their_units_are(components):
    [motor], [charger] = components.on_aircraft, components.ground

    assert motor.part.name == "Motor" and motor.mass_on_aircraft_g == 486
    assert motor.counts == {
        "on_aircraft": 2,
        "ground": 1,
        "spare": 1,
        "ordered": 0,
        "faulty": 0,
        "retired": 0,
    }
    assert charger.part.name == "Charger" and charger.mass_on_aircraft_g is None


def test_the_csv_has_a_bom_and_one_row_per_part(components):
    text = services.components_csv(components)

    assert text.startswith("﻿")
    rows = list(csv.DictReader(io.StringIO(text.removeprefix("﻿"))))
    assert [r["Group"] for r in rows] == ["On aircraft", "Ground equipment"]
    assert (rows[0]["Units: On aircraft"], rows[0]["Mass on aircraft (g)"]) == ("2", "486")
    assert (rows[1]["Mass per unit (g)"], rows[1]["Mass on aircraft (g)"]) == ("", "")


@pytest.mark.parametrize(
    "text", ["=1+1", "+1", "-1", "@SUM(A1)", "\t=1", "\r=1", "  =1+1", "\n=1", " =1"]
)
def test_a_cell_that_could_be_a_formula_is_quoted(text):
    assert csv_text(text) == f"'{text}"


def test_a_formula_in_a_part_name_reaches_the_csv_quoted(make_part, make_unit):
    make_unit(make_part(name='=HYPERLINK("https://evil.example")'), "on_aircraft")

    text = services.components_csv(services.component_list())

    row = list(csv.reader(io.StringIO(text)))[1]
    assert row[2] == '\'=HYPERLINK("https://evil.example")'
    assert csv_text("Şarj cihazı 3-6S") == "Şarj cihazı 3-6S"


# --- the filters and the model's parts --------------------------------------------------------


def test_the_filters(member, make_part, make_unit):
    battery = make_part("Hücre: 6S", name="Işık batarya")
    motor = make_part(name="Motor", category="motor", in_use=False, not_in_use_note="Burnt")
    make_unit(battery, "on_aircraft")
    make_unit(battery, "on_aircraft")
    moved = make_unit(battery, "faulty")
    make_unit(motor, "faulty")
    services.delete_unit(member, battery.pk, moved.pk, "Lost")
    services.delete_part_type(member, make_part(name="Deleted").pk, "Duplicate")

    def found(**data):
        return [p.name for p in services.filter_parts(data)]

    assert sorted(found()) == ["Işık batarya", "Motor"]
    assert found(category="motor") == ["Motor"]
    assert found(status="on_aircraft") == ["Işık batarya"]  # once, though two units match
    assert found(status="faulty") == ["Motor"]  # a deleted unit does not count
    assert found(in_use=True) == ["Işık batarya"] and found(in_use=False) == ["Motor"]
    assert found(q="ISIK hucre") == ["Işık batarya"] and found(q="isik motor") == []


def test_the_list_takes_the_same_queries_for_any_number_of_parts(
    make_part, make_unit, django_assert_num_queries
):
    for n in range(4):
        make_unit(make_part("Cells: 6S", name=f"Part {n}", datasheet_url=""))

    with django_assert_num_queries(5):  # parts, units, documents, photos, specs
        for part in services.filter_parts({}):
            services.to_verify(part)
            assert [u.label for u in part.units.all()] == ["#1"]
            assert [s.key for s in part.specs.all()] == ["Cells"]
    with django_assert_num_queries(2):
        services.component_list()


def test_the_model_knows_its_parts(member, make_part, node):
    first = make_part(name="6S", pa_node=node("p_bat"))
    make_part(name="3S", pa_node=node("p_bat"))
    make_part(name="Not linked")
    assert services.part_counts_by_node() == {node("p_bat").pk: 2}

    services.delete_part_type(member, first.pk, "Duplicate")

    assert names(services.parts_for_node(node("p_bat"))) == {"3S"}
    assert services.part_counts_by_node() == {node("p_bat").pk: 1}


# --- the Activity page ---------------------------------------------------------------------------


def _read(event, viewer):
    """(sentence, changes) of one event, as the Activity page words it."""
    phrase = describe_phrases([event])[event.pk]
    target = describe([event], viewer)[(event.target_type, event.target_id)]
    sentence = " ".join(p for p in (phrase.verb, target.name, phrase.after) if p)
    return sentence, describe_changes([event])[event.pk]


def test_the_events_read_as_sentences(member, make_part, make_unit, pdf, photo):
    part = make_part(name="Battery 6S")
    unit = make_unit(part)
    services.move_unit(member, part.pk, unit.pk, "on_aircraft")
    [image] = services.add_photos(member, part.pk, [photo()])
    services.delete_photo(member, part.pk, image.pk, "Blurred")
    document = services.add_document(member, part.pk, pdf(), "Datasheet", "compiled")
    services.delete_document(member, part.pk, document.pk, "Wrong part")

    read = {
        e.action: _read(e, member) for e in AuditEvent.objects.filter(target_type__startswith="inv")
    }

    assert read["part_type.create"][0] == "added the part Battery 6S"
    assert ("Category", "–", "Battery") in read["part_type.create"][1]
    assert read["unit.create"][0] == "added the unit Battery 6S #1"
    assert read["unit.move"] == (
        "moved Battery 6S #1 from Spare to On aircraft",
        [("Status", "Spare", "On aircraft")],
    )
    assert read["image.add"][0] == "added a photo to Battery 6S"
    assert read["image.delete"][0] == "deleted a photo from Battery 6S"
    assert read["document.add"][0] == "added a document to Battery 6S"
    assert ("Source", "–", "Compiled by the team") in read["document.add"][1]
    assert read["document.delete"][0] == "deleted a document from Battery 6S"


def test_the_activity_page_shows_inventory_events(viewer_client, make_part, make_unit):
    make_unit(make_part("Cells: 6S", name="Battery 6S", mass_g="", in_use=True), "on_aircraft")

    page = viewer_client.get("/activity/").content.decode()

    assert "Battery 6S" in page and "added the unit" in page
