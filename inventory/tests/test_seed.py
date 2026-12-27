import json

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from audit.actions import Action
from inventory import services
from inventory.models import PartType, SpecRow, Status, Unit
from inventory.seed import InventorySeedError, apply

SEED = "data/seed_state.json"


def part(**changes):
    entry = {
        "id": "i1",
        "cat": "battery",
        "name": "6S LiPo",
        "mfr": "Leopard Power",
        "kind": "cots",
        "rev": "",
        "pa": "p_bat",
        "mass": "",
        "ds": "",
        "specs": "Pack: 6S1P",
        "notes": "",
        "units": [{"label": "#1", "status": "stock", "notes": ""}],
    }
    entry.update(changes)
    return entry


def test_the_checked_parts_are_imported_once(imported, new_events):
    call_command("import_seed", SEED)

    assert PartType.objects.count() == 8
    assert Unit.objects.count() == 10
    assert all(p.mass_g is None and p.pa_node.layer.key == "pa" for p in PartType.objects.all())
    assert set(Unit.objects.values_list("status", flat=True)) == {Status.SPARE}
    cube = PartType.objects.get(seed_key="i1")
    assert (cube.name, cube.manufacturer, cube.category) == ("Cube Orange+", "CubePilot", "fc")
    assert cube.specs.count() == 6
    assert Unit.objects.get(seed_key="i4#2").label == "#2"
    assert list(services.filter_parts({"q": "stm32h757"})) == [cube]
    events = [e for e in new_events() if e.action.startswith(("part_type.", "unit."))]
    assert [e.action for e in events].count(Action.PART_TYPE_CREATE) == 8
    assert [e.action for e in events].count(Action.UNIT_CREATE) == 10
    assert all(e.actor is None and e.after["source"] == "seed" for e in events)

    before = len(new_events())
    call_command("import_seed", SEED)
    assert (PartType.objects.count(), Unit.objects.count()) == (8, 10)
    assert len(new_events()) == before


def test_an_edited_or_deleted_part_is_left_alone(imported, member, new_events):
    apply([part(), part(id="i2", name="Receiver", cat="radio", pa="p_rx")])
    battery, receiver = PartType.objects.get(seed_key="i1"), PartType.objects.get(seed_key="i2")
    PartType.objects.filter(pk=battery.pk).update(notes="Swollen; do not charge.")
    services.delete_unit(member, receiver.pk, receiver.units.get().pk, "Lost")
    services.delete_part_type(member, receiver.pk, "Returned to the shop")
    before = len(new_events())

    result = apply([part(), part(id="i2", name="Receiver", cat="radio", pa="p_rx")])

    assert (result.created, result.existing) == ([], ["i1", "i2"])
    assert PartType.objects.get(pk=battery.pk).notes == "Swollen; do not charge."
    assert PartType.objects.live().count() == 1
    assert len(new_events()) == before


def test_a_part_added_by_hand_is_not_added_twice(imported, make_part):
    make_part(name="6s lipo")

    result = apply([part()])

    assert (result.created, result.existing) == ([], ["i1"])
    assert "already there" in result.warnings[0]
    assert PartType.objects.count() == 1


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"pa": "p_nope"}, "no physical element"),
        ({"pa": "s_nav"}, "no physical element"),
        ({"cat": "gadget"}, "category"),
        ({"ds": "http://example.com"}, "datasheet_url"),
        ({"mass": "1,500"}, "mass_g"),
        ({"specs": "no colon"}, "specs"),
        ({"name": 7}, "`name` must be text"),
        ({"units": [{"label": "#1", "status": "lost"}]}, "status"),
        ({"units": [{"label": "left", "status": "stock"}]}, "#1, #2"),
        ({"units": [{"label": "#1", "status": "stock"}] * 2}, "two units"),
        ({"id": "x1"}, "must look like"),
    ],
)
def test_one_wrong_part_writes_nothing(imported, new_events, changes, message):
    good = part(id="i9", name="Good part")

    with pytest.raises(InventorySeedError, match=message):
        apply([good, part(**changes)])

    assert not PartType.objects.exists() and not SpecRow.objects.exists()
    assert new_events() == []


def test_every_problem_is_named_at_once(imported):
    with pytest.raises(InventorySeedError) as caught:
        apply([part(cat="gadget"), part(id="i2", pa="p_nope"), part(id="i2")])

    message = str(caught.value)
    assert "category" in message and "p_nope" in message and "twice" in message


def test_installed_means_on_the_aircraft(imported):
    apply([part(units=[{"label": "#1", "status": "installed", "notes": ""}])])
    assert Unit.objects.get().status == Status.ON_AIRCRAFT


def test_a_broken_inventory_stops_the_whole_seed(imported, tmp_path, new_events):
    data = {"checks": {"p0c": "2026-11-30"}, "inv": [part(cat="gadget")]}
    path = tmp_path / "seed.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    with pytest.raises(CommandError, match="Nothing was imported"):
        call_command("import_seed", str(path))

    assert new_events() == []
