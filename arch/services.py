"""The architecture model's domain logic (CLAUDE.md rule 10): ownership (SPEC §4.1),
node progress, the owner filter and the allocation check."""

from collections import Counter
from dataclasses import dataclass

from django.conf import settings
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Count, Q

from accounts.models import Role
from audit.actions import Action
from audit.services import record

from .models import Allocation, Edge, Kind, Node

# --- ownership ------------------------------------------------------------------


def subteam_name(code: str) -> str:
    return dict(settings.TEAM_SUBTEAMS).get(code, code)


def owner_snapshot(obj) -> dict:
    person = obj.owner_person
    return {
        "owner_subteam": obj.owner_subteam,
        "owner_person": person.pk if person else None,
        "owner_person_name": person.full_name if person else "",
    }


def _require_member(actor) -> None:
    if not (actor is not None and actor.is_authenticated and actor.has_role(Role.MEMBER)):
        raise PermissionDenied("Only members and admins can change owners.")


def _check_owner(subteam: str, person) -> str:
    """The subteam to store; raises ValidationError for an owner that cannot be set."""
    subteam = subteam or ""
    if subteam and subteam not in dict(settings.TEAM_SUBTEAMS):
        raise ValidationError({"subteam": "Choose one of the subteams."})
    if person is not None:
        if not (person.is_active and person.is_approved):
            raise ValidationError({"person": f"{person.full_name} is not an active member."})
        # The chosen subteam wins: a person can own work for another subteam.
        subteam = subteam or person.subteam
        if not subteam:
            raise ValidationError(
                {"subteam": f"{person.full_name} has no subteam: choose the owner subteam."}
            )
    return subteam


def _set_owner(actor, model, pk, subteam, person, action, *, request=None):
    _require_member(actor)
    with transaction.atomic():
        obj = (
            model.objects.select_for_update(of=("self",))
            .select_related("layer", "owner_person")
            .get(pk=pk)
        )
        if not obj.can_have_owner:
            raise ValidationError("Only LA and PA elements and PA interfaces have owners.")
        if person is not None:
            # Read again under the lock: a person deactivated since the form was shown is refused.
            person = type(person).objects.get(pk=person.pk)
        subteam = _check_owner(subteam, person)
        before = owner_snapshot(obj)
        obj.owner_subteam, obj.owner_person = subteam, person
        after = owner_snapshot(obj)
        if after == before:
            return obj
        obj.save(update_fields=["owner_subteam", "owner_person"])
        changed = [k for k in after if after[k] != before[k]]
        record(
            actor=actor,
            action=action,
            target=obj,
            before={k: before[k] for k in changed},
            after={k: after[k] for k in changed},
            request=request,
        )
    return obj


def set_node_owner(actor, node: Node, subteam: str, person=None, *, request=None) -> Node:
    return _set_owner(
        actor, Node, node.pk, subteam, person, Action.NODE_OWNER_CHANGE, request=request
    )


def set_edge_owner(actor, edge: Edge, subteam: str, person=None, *, request=None) -> Edge:
    return _set_owner(
        actor, Edge, edge.pk, subteam, person, Action.EDGE_OWNER_CHANGE, request=request
    )


# --- the owner filter -------------------------------------------------------------

EVERYONE, ME = "", "me"


def filter_choices() -> list[tuple[str, str]]:
    return [(EVERYONE, "Everyone"), (ME, "Me"), *settings.TEAM_SUBTEAMS]


def owner_q(viewer, value: str) -> Q | None:
    """The condition a node or interface must meet to match the filter; None for everyone."""
    if value == ME:
        q = Q(owner_person=viewer)
        if viewer.subteam:
            q |= Q(owner_subteam=viewer.subteam)
        return q
    if value in dict(settings.TEAM_SUBTEAMS):
        return Q(owner_subteam=value)
    return None


# --- node progress -----------------------------------------------------------------

NOT_STARTED, IN_PROGRESS, DONE = "not_started", "in_progress", "done"
STATUS_LABELS = {NOT_STARTED: "Not started", IN_PROGRESS: "In progress", DONE: "Done"}


@dataclass(frozen=True)
class Progress:
    """Ticked steps plus passed capabilities, out of the node's steps and capabilities."""

    done: int
    total: int

    @property
    def status(self) -> str | None:
        if self.total == 0:
            return None
        if self.done == 0:
            return NOT_STARTED
        return DONE if self.done == self.total else IN_PROGRESS

    @property
    def status_label(self) -> str:
        return STATUS_LABELS.get(self.status, "")


def latest_capability_results(capability_keys) -> dict[str, str]:
    """{capability key: latest result}, from the project log (logbook.services)."""
    from logbook.services import latest_capability_results as latest

    return latest(capability_keys)


def node_progress(nodes) -> dict[int, Progress]:
    """Progress for each node (by pk), in two queries for any number of nodes."""
    from progress.models import Item

    pks = [n.pk for n in nodes]
    steps = {
        row["node"]: (row["done"], row["total"])
        for row in Item.objects.live()
        .filter(node__in=pks)
        .values("node")
        .annotate(total=Count("pk"), done=Count("checked_at"))
    }
    links = list(
        Node.capabilities.through.objects.filter(
            node__in=pks, capability__retired_at__isnull=True
        ).values_list("node_id", "capability__key")
    )
    results = latest_capability_results({key for _, key in links})
    caps_total = Counter(node for node, _ in links)
    caps_passed = Counter(node for node, key in links if results.get(key) == "success")
    return {
        pk: Progress(
            done=steps.get(pk, (0, 0))[0] + caps_passed[pk],
            total=steps.get(pk, (0, 0))[1] + caps_total[pk],
        )
        for pk in pks
    }


# --- the allocation check (Kossiakoff: no orphan function, no purposeless part) ----


@dataclass
class AllocationCheck:
    unallocated_functions: list[Node]
    purposeless_components: list[Node]
    components_without_hardware: list[Node]
    hardware_without_component: list[Node]


def allocation_check() -> AllocationCheck:
    live = Node.objects.live().select_related("layer")
    sources = set(Allocation.objects.live().values_list("source_id", flat=True))
    targets = set(Allocation.objects.live().values_list("target_id", flat=True))
    functions = [n for n in live if n.layer.key == "sa" and n.kind == Kind.FUNCTION]
    components = [n for n in live if n.layer.key == "la" and n.kind == Kind.COMPONENT]
    hardware = [n for n in live if n.layer.key == "pa" and n.kind == Kind.PHYSICAL]
    return AllocationCheck(
        unallocated_functions=[n for n in functions if n.pk not in sources],
        purposeless_components=[n for n in components if n.pk not in targets],
        components_without_hardware=[n for n in components if n.pk not in sources],
        hardware_without_component=[n for n in hardware if n.pk not in targets],
    )
