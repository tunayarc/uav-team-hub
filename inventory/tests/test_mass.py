"""The Mass section of a part page: the one place to enter what a unit weighed."""

import re
from decimal import Decimal

import pytest
from django.core.exceptions import PermissionDenied, ValidationError
from django.urls import reverse
from django.utils.html import strip_tags

from audit.actions import Action
from inventory import services
from inventory.models import PartType


def url(name, part):
    return reverse(f"inventory-{name}", args=[part.pk])


def section(client, part) -> str:
    html = client.get(url("part", part)).content.decode()
    return html.split('id="mass"')[1].split('id="units"')[0]


def words(html: str) -> str:
    return re.sub(r"\s+", " ", strip_tags(html).replace("\u00a0", " "))


def test_a_part_is_weighed_from_its_page(member_client, member, make_part, make_unit, new_events):
    part = make_part(mass_g="")
    make_unit(part, "on_aircraft")
    make_unit(part, "on_aircraft")
    make_unit(part, "spare")
    before = len(new_events())

    empty = section(member_client, part)
    response = member_client.post(url("mass", part), {"mass_g": "210"})
    shown = words(section(member_client, part))

    assert "Not weighed yet." in empty and "Add the mass" in empty
    assert "What one unit weighed on a scale, with the cables and connectors" in empty
    assert response["Location"] == f"{url('part', part)}#mass"
    assert "210 g" in shown and f"Entered by {member.full_name}, " in shown
    assert "2 on the aircraft: 2 × 210 g = 420 g" in shown and "Change" in shown
    [event] = new_events()[before:]
    assert (event.action, event.actor) == (Action.PART_TYPE_EDIT, member)
    assert (event.before, event.after) == ({"mass_g": ""}, {"mass_g": "210"})
    part.refresh_from_db()
    assert part.updated_by == member


def test_it_names_who_entered_the_mass_not_who_edited_last(
    make_part, member, admin_user, part_data
):
    part = make_part(mass_g="")
    services.set_mass(admin_user, part.pk, "210,5")
    services.update_part_type(member, part.pk, part_data(notes="Store it dry", mass_g="210.5"))

    part.refresh_from_db()
    assert part.updated_by == member
    assert services.mass_event(part).actor == admin_user


def test_an_imported_mass_and_one_unit(viewer_client, make_unit, part_data):
    with services.seeding():
        part = services.create_seeded_part("i99", services.check_new_part(part_data()), [])
    make_unit(part, "on_aircraft")

    shown = words(section(viewer_client, part))

    assert "Imported, " in shown and "1 on the aircraft: 1,250 g" in shown
    assert "Change" not in shown


def test_a_viewer_sees_no_form(viewer_client, make_part):
    html = section(viewer_client, make_part(mass_g=""))

    assert "Not weighed yet." in html and "<form" not in html


def test_only_a_member_sets_it(viewer, make_part):
    with pytest.raises(PermissionDenied):
        services.set_mass(viewer, make_part().pk, "1")


def test_the_same_mass_writes_nothing_and_a_wrong_one_can_be_taken_back(
    member, make_part, new_events
):
    part = make_part(mass_g="1250")
    before = len(new_events())
    services.set_mass(member, part.pk, "1250.0")
    assert len(new_events()) == before

    assert services.set_mass(member, part.pk, "").mass_g is None
    with pytest.raises(ValidationError):
        services.set_mass(member, part.pk, "")
    assert [e.after for e in new_events()[before:]] == [{"mass_g": ""}]


def test_every_change_runs_the_rule_checks(member, make_part, monkeypatch):
    part = make_part(mass_g="")
    asked = []
    monkeypatch.setattr(services.rules, "recheck", lambda source, event: asked.append(source))

    services.set_mass(member, part.pk, "4500")

    assert asked == ["inventory"]


def test_edit_part_has_no_mass_field_and_never_clears_it(member_client, make_part, new_events):
    part = make_part(mass_g="1250")
    form = member_client.get(url("edit", part))
    data = {k: "" if v is None else v for k, v in form.context["form"].initial.items()}
    before = len(new_events())

    # An old page still open in a tab sends the field: it is not read.
    member_client.post(url("edit", part), {**data, "in_use": "on", "notes": "New", "mass_g": ""})

    assert 'name="mass_g"' not in form.content.decode()
    saved = PartType.objects.get(pk=part.pk)
    assert (saved.mass_g, saved.notes) == (Decimal("1250"), "New")
    assert [e.after for e in new_events()[before:]] == [{"notes": "New"}]
    assert 'name="mass_g"' in member_client.get(reverse("inventory-new")).content.decode()


def test_the_card_leads_to_the_mass_section(viewer_client, make_part):
    bare = make_part(name="Bare", mass_g="")
    weighed = make_part(name="Weighed", manufacturer="")

    html = viewer_client.get(reverse("inventory")).content.decode()

    assert f'href="{url("part", bare)}#mass"><span class="badge pending">To verify: mass' in html
    assert f'href="{url("part", weighed)}#mass"' not in html
