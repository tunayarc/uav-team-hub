import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from arch.importer import ModelFileError, apply, load, validate
from arch.models import Allocation, Capability, Edge, GlossaryTerm, Node, Requirement
from audit.actions import Action
from progress.models import Item, Phase

from .conftest import MODEL_FILE


def node(key):
    return Node.objects.get(key=key)


def test_real_file_imports_every_row(db, new_events):
    data, sha = load(MODEL_FILE)
    result = apply(data, file_sha256=sha)

    assert Node.objects.live().count() == 105
    assert Edge.objects.live().count() == 79
    assert Allocation.objects.live().count() == 95
    assert Requirement.objects.count() == 24
    assert GlossaryTerm.objects.count() == 18
    assert Capability.objects.count() == 10
    assert Phase.objects.count() == 6
    assert Item.objects.count() == 53
    assert node("F1").allocations.count() == 4
    assert list(Requirement.objects.get(key="R01").functions.values_list("key", flat=True)) == [
        "F1"
    ]
    assert Item.objects.get(key="p0e").node.key == "wing"
    # D54: the approved capability map
    take_off = Capability.objects.get(key="to")
    assert set(take_off.nodes.values_list("key", flat=True)) == {
        "F1",
        "F2",
        "F3",
        "guid",
        "tecs",
        "att",
        "ekf",
        "mis",
    }
    assert set(node("F1").capabilities.values_list("key", flat=True)) == {"to"}
    assert not Capability.objects.filter(nodes__layer__key__in=["oa", "pa"]).exists()
    [event] = new_events()
    assert event.action == Action.MODEL_IMPORT
    assert event.target_id == str(result.pk)
    assert event.after["counts"]["nodes"] == {"created": 105}
    assert event.after["source"] == "cli"
    assert result.file_sha256 == sha


def test_second_run_changes_nothing_and_writes_nothing(imported, new_events):
    assert apply(imported) is None
    assert new_events() == []


def test_changed_label_updates_the_row_and_keeps_the_owner(imported, model_data, member):
    Node.objects.filter(key="cam").update(owner_subteam="software", owner_person=member)
    model_data["layers"][2]["nodes"][1]["l"] = "Main camera"

    result = apply(model_data)

    cam = node("cam")
    assert (cam.label, cam.owner_subteam, cam.owner_person) == ("Main camera", "software", member)
    assert "main camera" in cam.search_text
    assert result.summary["nodes"] == {"updated": ["cam"]}


def test_edge_label_change_keeps_the_interface_owner(imported, model_data):
    edge = Edge.objects.get(source__key="p_cam", target__key="p_jet")
    Edge.objects.filter(pk=edge.pk).update(owner_subteam="avionics")
    model_data["layers"][3]["edges"][0][2] = "MIPI CSI-2"

    apply(model_data)

    edge.refresh_from_db()
    assert (edge.label, edge.owner_subteam) == ("MIPI CSI-2", "avionics")


def test_removed_node_is_retired_with_its_links_then_restored(imported, model_data):
    original = [dict(n) for n in model_data["layers"][2]["nodes"]]
    layers = model_data["layers"]
    layers[2]["nodes"] = [n for n in layers[2]["nodes"] if n["id"] != "geo"]
    layers[2]["edges"] = [e for e in layers[2]["edges"] if "geo" not in e[:2]]
    layers[1]["nodes"] = [
        {**n, "to": [t for t in n.get("to", []) if t != "geo"]} for n in layers[1]["nodes"]
    ]
    model_data["caps"] = [
        [k, label, [n for n in ns if n != "geo"]] for k, label, ns in model_data["caps"]
    ]
    Node.objects.filter(key="geo").update(owner_subteam="software")

    result = apply(model_data)

    geo = node("geo")
    assert geo.retired_at is not None and geo.owner_subteam == ""
    assert not Allocation.objects.live().filter(source=geo).exists()
    assert not Edge.objects.live().filter(target=geo).exists()
    assert "geo" in result.summary["nodes"]["retired"]
    assert result.summary["owners_cleared"] == ["geo (was software)"]

    layers[2]["nodes"] = original
    apply(model_data | {"layers": layers})
    assert node("geo").retired_at is None


def test_owner_is_cleared_when_a_node_moves_out_of_la_pa(imported, model_data):
    Node.objects.filter(key="geo").update(owner_subteam="software")
    model_data["layers"][2]["nodes"] = [
        n for n in model_data["layers"][2]["nodes"] if n["id"] != "geo"
    ]
    # Re-home "geo" in SA: it can no longer have an owner.
    model_data["layers"][1]["nodes"].append(
        {"id": "geo", "l": "Geo", "x": 0, "y": 0, "w": 10, "h": 10, "k": "fn"}
    )
    model_data["layers"][2]["edges"] = [
        e for e in model_data["layers"][2]["edges"] if "geo" not in e[:2]
    ]
    for n in model_data["layers"][1]["nodes"]:
        n["to"] = [t for t in n.get("to", []) if t != "geo"]

    apply(model_data)

    geo = node("geo")
    assert (geo.layer.key, geo.owner_subteam) == ("sa", "")


@pytest.mark.parametrize(
    "change, message",
    [
        (lambda d: d["layers"][1]["nodes"][1].__setitem__("to", ["nope"]), "not a node"),
        (lambda d: d["layers"][1]["nodes"][1].__setitem__("to", ["p_fc"]), "next layer down"),
        (lambda d: d["layers"][0]["edges"].append(["oa1", "cam", "x"]), "not in this layer"),
        (lambda d: d["layers"][0]["edges"].append(["oa1", "oa1", "x"]), "to itself"),
        (lambda d: d["layers"][0]["nodes"][1].__setitem__("k", "box"), "kind"),
        (lambda d: d["layers"][0]["nodes"][1].__setitem__("w", 0), "more than 0"),
        (lambda d: d["req"].append(list(d["req"][0])), "appears twice"),
        (lambda d: d["phases"][0]["items"].append(["p0x", "Step", "missing"]), "not a node"),
        (lambda d: d["layers"][0]["nodes"][1].__setitem__("l", "x" * 201), "longer than"),
        (lambda d: d["caps"][0][2].append("p_fc"), "SA and LA elements only"),
        (lambda d: d["caps"][0][2].append("nope"), "does not exist"),
    ],
)
def test_invalid_file_writes_nothing(db, model_data, change, message, new_events):
    change(model_data)

    with pytest.raises(ModelFileError) as exc:
        apply(model_data)

    assert any(message in p for p in exc.value.problems), exc.value.problems
    assert Node.objects.count() == 0
    assert new_events() == []


def test_duplicate_json_key_is_refused(tmp_path):
    path = tmp_path / "model.json"
    path.write_text('{"layers": [], "layers": []}', encoding="utf-8")

    with pytest.raises(ModelFileError, match="appears twice"):
        load(path)


def test_real_file_is_valid_without_warnings():
    data, _ = load(MODEL_FILE)
    assert validate(data) == []


def test_command_reports_no_changes_on_second_run(db, capsys):
    call_command("import_model", str(MODEL_FILE))
    call_command("import_model", str(MODEL_FILE))
    assert capsys.readouterr().out.strip().endswith("No changes.")


def test_command_actor_must_be_an_admin(db, member):
    with pytest.raises(CommandError, match="not an active admin"):
        call_command("import_model", str(MODEL_FILE), actor=member.email)


def test_command_records_the_admin(db, admin_user, new_events):
    call_command("import_model", str(MODEL_FILE), actor=admin_user.email)
    [event] = new_events()
    assert event.actor == admin_user
