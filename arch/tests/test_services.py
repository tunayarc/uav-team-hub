import pytest
from django.core.exceptions import PermissionDenied, ValidationError

from arch import services
from arch.models import Edge, Node
from audit.actions import Action
from progress.models import Item


def node(key):
    return Node.objects.get(key=key)


def pa_edge():
    return Edge.objects.get(source__key="p_cam", target__key="p_jet")


def test_member_sets_a_node_owner(imported, member, make_user, new_events):
    person = make_user(subteam="software")

    services.set_node_owner(member, node("cam"), "", person)

    cam = node("cam")
    assert (cam.owner_subteam, cam.owner_person) == ("software", person)
    [event] = new_events()
    assert event.action == Action.NODE_OWNER_CHANGE
    assert event.before == {"owner_subteam": "", "owner_person": None, "owner_person_name": ""}
    assert event.after["owner_person_name"] == person.full_name


def test_chosen_subteam_wins_over_the_persons(imported, member, make_user):
    person = make_user(subteam="software")
    services.set_node_owner(member, node("cam"), "avionics", person)
    assert node("cam").owner_subteam == "avionics"


def test_same_owner_again_writes_no_event(imported, member, new_events):
    services.set_node_owner(member, node("cam"), "avionics")
    services.set_node_owner(member, node("cam"), "avionics")
    assert len(new_events()) == 1


def test_clearing_the_owner(imported, member, new_events):
    services.set_node_owner(member, node("cam"), "avionics")
    services.set_node_owner(member, node("cam"), "")
    assert node("cam").owner_subteam == ""
    assert new_events()[-1].after == {"owner_subteam": ""}


@pytest.mark.parametrize("key", ["oa1", "F1"])
def test_oa_and_sa_elements_have_no_owner(imported, member, key, new_events):
    with pytest.raises(ValidationError):
        services.set_node_owner(member, node(key), "avionics")
    assert node(key).owner_subteam == ""
    assert new_events() == []


def test_flows_outside_pa_have_no_owner(imported, member):
    flow = Edge.objects.filter(layer__key="la").first()
    with pytest.raises(ValidationError):
        services.set_edge_owner(member, flow, "avionics")


def test_member_sets_an_interface_owner(imported, member, new_events):
    services.set_edge_owner(member, pa_edge(), "avionics")
    assert pa_edge().owner_subteam == "avionics"
    assert new_events()[0].action == Action.EDGE_OWNER_CHANGE


def test_viewer_cannot_set_an_owner(imported, viewer):
    with pytest.raises(PermissionDenied):
        services.set_node_owner(viewer, node("cam"), "avionics")


def test_inactive_or_pending_person_is_refused(imported, member, make_user):
    for person in (make_user(active=False, subteam="software"), make_user(approved=False)):
        with pytest.raises(ValidationError):
            services.set_node_owner(member, node("cam"), "software", person)


def test_person_without_subteam_needs_one_chosen(imported, member, make_user):
    with pytest.raises(ValidationError, match="no subteam"):
        services.set_node_owner(member, node("cam"), "", make_user(subteam=""))


def test_unknown_subteam_is_refused(imported, member):
    with pytest.raises(ValidationError):
        services.set_node_owner(member, node("cam"), "marketing")


# --- progress and filter


def test_node_progress_counts_live_linked_steps_and_capabilities(imported, member, monkeypatch):
    wing = node("wing")
    steps = list(Item.objects.filter(node=wing))
    progress = services.node_progress([wing, node("sens")])
    # The wing's rail steps plus "setup", its one capability, with no test result yet (D54).
    assert progress[wing.pk] == services.Progress(0, len(steps) + 1)
    assert progress[wing.pk].status == services.NOT_STARTED
    assert progress[node("sens").pk].status is None  # nothing linked

    Item.objects.filter(pk=steps[0].pk).update(checked_at="2026-12-01T10:00Z")
    status = services.node_progress([wing])[wing.pk]
    assert status.status == services.IN_PROGRESS

    # Every step ticked is not enough: "setup" has no passing test yet.
    Item.objects.filter(node=wing).update(checked_at="2026-12-01T10:00Z")
    assert services.node_progress([wing])[wing.pk].status == services.IN_PROGRESS

    monkeypatch.setattr(services, "latest_capability_results", lambda keys: {"setup": "success"})
    assert services.node_progress([wing])[wing.pk] == services.Progress(
        len(steps) + 1, len(steps) + 1
    )
    assert services.node_progress([wing])[wing.pk].status == services.DONE


def test_owner_filter(imported, make_user):
    me = make_user(subteam="software")
    services.set_node_owner(me, node("cam"), "avionics", me)
    services.set_node_owner(me, node("det"), "software")
    services.set_node_owner(me, node("geo"), "structures")
    la = Node.objects.filter(layer__key="la")

    def keys(value):
        q = services.owner_q(me, value)
        return set(la.filter(q).values_list("key", flat=True)) if q is not None else None

    assert keys("me") == {"cam", "det"}
    assert keys("structures") == {"geo"}
    assert keys("") is None
    assert keys("nonsense") is None


def test_allocation_check_on_the_real_model(imported):
    check = services.allocation_check()
    assert check.unallocated_functions == []
    assert check.purposeless_components == []
    assert check.components_without_hardware == []
    assert check.hardware_without_component == []


def test_allocation_check_finds_gaps(imported):
    from arch.models import Allocation

    Allocation.objects.filter(source__key="F5").update(retired_at="2026-12-01T10:00Z")
    check = services.allocation_check()
    assert [n.key for n in check.unallocated_functions] == ["F5"]
    assert [n.key for n in check.purposeless_components] == ["geo"]
