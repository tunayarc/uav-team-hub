"""What the Architecture page shows for a state (layer, selected node, owner filter).

Every state has an address (`page_url`), so the page works without JavaScript and
a write can send the person back to exactly where they were.
"""

from dataclasses import dataclass
from urllib.parse import urlencode

from django.conf import settings
from django.urls import reverse

from inventory import services as inventory
from progress.services import rail

from . import services
from .forms import OwnerForm, active_people
from .models import (
    CONTAINER_KINDS,
    LAYER_KEYS,
    BookNote,
    ConopsStep,
    Edge,
    Kind,
    Layer,
    Moe,
    Node,
    OffNominal,
    Requirement,
    Tpm,
)

DEFAULT_LAYER = "oa"

# The V-model: each design layer is verified by the phase opposite it.
V_PAIRS = (
    ("oa", "OA · Operational", "Who needs what?", "p4", "Validation", "Mission, real conditions"),
    ("sa", "SA · System", "What must it do?", "p3", "System verification", "Against requirements"),
    ("la", "LA · Logical", "Which parts?", "p2", "Integration", "Parts together"),
    (
        "pa",
        "PA · Physical",
        "Which hardware?",
        "p1",
        "Component verification",
        "Each part on its own",
    ),
)

# What the boxes and lines mean, per layer (the legend under the diagram).
LEGENDS = {
    "oa": [
        ("ent", "Operational entity (person or organization)"),
        ("act", "Operational activity (its work)"),
        ("neg", "Emergency flow"),
        ("opt", "Optional (emergency only)"),
    ],
    "sa": [
        ("fn", "System function"),
        ("actor", "Actor"),
        ("neg", "Input to reject or emergency"),
        ("opt", "Optional (emergency only)"),
    ],
    "la": [("lc", "Logical component"), ("custom", "Own work")],
    "pa": [("pn", "Physical node"), ("custom", "Own work"), ("tbd", "Not chosen yet (TBD)")],
}


def page_url(layer: str = "", node: str = "", owner: str = "", anchor: str = "") -> str:
    params = {k: v for k, v in (("layer", layer), ("node", node), ("owner", owner)) if v}
    url = reverse("architecture")
    if params:
        url += "?" + urlencode(params)
    return url + (f"#{anchor}" if anchor else "")


@dataclass
class VBox:
    layer: str
    title: str
    question: str
    phase: str
    phase_title: str
    phase_text: str
    done: int
    total: int
    x: int
    y: int
    rx: int

    @property
    def bar(self) -> float:
        return round(202 * self.done / self.total, 1) if self.total else 0

    # Coordinates in the 1000 × 330 figure (the prototype's geometry).
    @property
    def coords(self) -> dict:
        x, y, rx = self.x, self.y, self.rx
        return {
            "link_x": x + 230,
            "link_y": y + 25,
            "note_x": (x + 230 + rx) // 2,
            "note_y": y + 20,
            "tx": x + 14,
            "ty1": y + 21,
            "ty2": y + 40,
            "rtx": rx + 14,
            "rnx": rx + 216,
            "bar_y": y + 45,
        }


def vmodel(the_rail) -> list[VBox]:
    boxes = []
    for i, (layer, title, question, phase, ptitle, ptext) in enumerate(V_PAIRS):
        row = the_rail.phase(phase)
        boxes.append(
            VBox(
                layer,
                title,
                question,
                phase,
                ptitle,
                ptext,
                row.done if row else 0,
                row.total if row else 0,
                x=20 + i * 70,
                y=14 + i * 66,
                rx=750 - i * 70,
            )
        )
    return boxes


# The build box at the foot of the V, and the two arrows that join it to the PA box (down the
# design side) and to the component-verification box (up the verification side). The arrows are
# elbows under the boxes, so they never cross a box or its text (test_vmodel_arrows_cross_no_box).
VM_BOX = (230, 50)  # width, height of every layer and phase box
VM_BUILD = (335, 284, 330, 40)  # x, y, width, height
VM_ARROWS = (
    ((290, 262), (290, 304), (333, 304)),
    ((667, 304), (710, 304), (710, 264)),
)


def vm_rects(boxes: list[VBox]) -> list[tuple[int, int, int, int]]:
    """Every box of the figure as (x, y, width, height)."""
    w, h = VM_BOX
    rects = [(b.x, b.y, w, h) for b in boxes] + [(b.rx, b.y, w, h) for b in boxes]
    return rects + [VM_BUILD]


def vm_paths() -> list[str]:
    return ["M" + " L".join(f"{x} {y}" for x, y in arrow) for arrow in VM_ARROWS]


def node_json(node, progress, match, owner_names, parts) -> dict:
    p = progress.get(node.pk)
    return {
        "key": node.key,
        "label": node.label,
        "kind": node.kind,
        "x": node.x,
        "y": node.y,
        "w": node.w,
        "h": node.h,
        "state": node.state,
        "container": node.kind in CONTAINER_KINDS,
        "owner": node.owner_subteam,
        "ownerName": owner_names.get(node.owner_subteam, ""),
        "done": p.done if p else 0,
        "total": p.total if p else 0,
        "status": p.status if p else None,
        "match": match is None or node.pk in match,
        "parts": parts.get(node.pk, 0),
    }


def build(viewer, layer_key: str, node_key: str, owner: str) -> dict:
    """The page context. Raises Node.DoesNotExist / Layer.DoesNotExist for a bad address."""
    layers = list(Layer.objects.live())
    layer = next(L for L in layers if L.key == layer_key) if layer_key in LAYER_KEYS else None
    if layer is None:
        raise Layer.DoesNotExist
    nodes = list(
        Node.objects.live()
        .filter(layer=layer)
        .select_related("owner_person")
        .prefetch_related("requirements")
    )
    by_key = {n.key: n for n in nodes}
    selected = None
    if node_key:
        selected = by_key.get(node_key)
        if selected is None:
            raise Node.DoesNotExist
    edges = list(
        Edge.objects.live()
        .filter(layer=layer)
        .select_related("source__layer", "target__layer", "owner_person")
    )
    progress = services.node_progress(nodes)
    q = services.owner_q(viewer, owner)
    match = None
    if q is not None:
        match = set(Node.objects.live().filter(layer=layer).filter(q).values_list("pk", flat=True))
    owner_names = getattr(settings, "TEAM_SUBTEAM_SHORT_NAMES", {})
    the_rail = rail()
    can_edit = viewer.has_role("member")
    people = active_people() if can_edit else []

    # Only physical elements have inventory parts (SPEC §4).
    parts = inventory.part_counts_by_node() if layer.key == "pa" else {}

    groups = []  # the element list: containers as headings, leaves under them
    leaves = [n for n in nodes if n.kind not in CONTAINER_KINDS]
    for kind in dict.fromkeys(n.kind for n in leaves):
        rows = [
            {
                "node": n,
                "progress": progress.get(n.pk),
                "match": match is None or n.pk in match,
                "parts": parts.get(n.pk, 0),
                "url": page_url(layer.key, n.key, owner, "details"),
            }
            for n in leaves
            if n.kind == kind
        ]
        groups.append({"label": Kind(kind).label, "rows": rows})

    context = {
        "layers": layers,
        "layer": layer,
        "owner": owner,
        "owner_choices": services.filter_choices(),
        "selected": selected,
        "diagram": {
            "layer": layer.key,
            "height": layer.canvas_height,
            "selected": selected.key if selected else "",
            "base": page_url(layer.key, "", owner),
            "nodes": [node_json(n, progress, match, owner_names, parts) for n in nodes],
            "edges": [
                {"a": e.source.key, "b": e.target.key, "label": e.label, "neg": e.negative}
                for e in edges
            ],
        },
        "legend": LEGENDS[layer.key],
        "groups": groups,
        "element_count": len(leaves),
        "edge_count": len(edges),
        "custom_count": sum(1 for n in nodes if n.state == "custom"),
        "tbd_count": sum(1 for n in nodes if n.state == "tbd"),
        "rail": the_rail,
        "vmodel": vmodel(the_rail),
        "vm_build": VM_BUILD,
        "vm_paths": vm_paths(),
        "can_edit": can_edit,
        "page_title": "Architecture",
        "sheet": layer.code,
        "sheet_counts": [
            ("Progress", f"{the_rail.percent} %"),
            ("Steps", f"{the_rail.done} / {the_rail.total}"),
        ],
        "book_notes": BookNote.objects.live(),
    }
    if selected:
        context["details"] = node_details(selected, edges, progress, owner, people, can_edit)
    else:
        context["check"] = services.allocation_check() if layer.key != "oa" else None
    context.update(extras(layer, owner, people, can_edit, edges))
    return context


def chip(node: Node, owner: str = "") -> dict:
    return {
        "label": node.label,
        "layer": node.layer.key,
        "code": node.layer.code,
        "url": page_url(node.layer.key, node.key, owner, "details"),
    }


def node_details(node, edges, progress, owner, people, can_edit) -> dict:
    from progress.models import Item

    up = [a.source for a in node.realises.live().select_related("source__layer")]
    down = [a.target for a in node.allocations.live().select_related("target__layer")]
    reqs = list(node.requirements.all()) or list(node.traced_requirements.live())
    flows = []
    for e in edges:
        if e.source_id == node.pk:
            flows.append(("→", e.label, "to", e.target.label))
        elif e.target_id == node.pk:
            flows.append(("←", e.label, "from", e.source.label))
    open_items = list(
        Item.objects.live().filter(node=node, checked_at__isnull=True).select_related("phase")
    )
    form = None
    if can_edit and node.can_have_owner:
        form = OwnerForm(
            initial={"subteam": node.owner_subteam, "person": node.owner_person_id},
            auto_id="own_%s",
            people=people,
        )
    return {
        "node": node,
        "progress": progress.get(node.pk),
        "reqs": reqs,
        "flows": flows,
        "up": [chip(n, owner) for n in up],
        "down": [chip(n, owner) for n in down],
        "open_items": open_items,
        "owner_form": form,
        "parts": list(inventory.parts_for_node(node)) if node.layer.key == "pa" else [],
        "owner_name": dict(settings.TEAM_SUBTEAMS).get(node.owner_subteam, ""),
    }


def extras(layer, owner, people, can_edit, edges) -> dict:
    if layer.key == "oa":
        moe = list(Moe.objects.live())
        top = max((m.weight for m in moe), default=1) or 1
        return {
            "moe": [(m, round(m.weight * 100 / top)) for m in moe],
            "conops": ConopsStep.objects.live(),
            "offnominal": OffNominal.objects.live(),
        }
    if layer.key == "sa":
        return {
            "requirements": Requirement.objects.live().prefetch_related("functions"),
            "tpms": Tpm.objects.live().select_related("requirement"),
            "takeoff_key": inventory.TAKEOFF_MASS_TPM,
            "takeoff": inventory.mass_budget(),
        }
    if layer.key == "la":
        keys = ("ekf", "mis", "rel", "carp")
        found = {n.key: n for n in Node.objects.live().filter(key__in=keys).select_related("layer")}
        return {"budget": {k: chip(found[k], owner) for k in keys if k in found}}
    rows = []
    for e in edges:
        rows.append(
            {
                "edge": e,
                "a": chip(e.source, owner),
                "b": chip(e.target, owner),
                "owner_name": dict(settings.TEAM_SUBTEAMS).get(e.owner_subteam, ""),
                "form": OwnerForm(
                    initial={"subteam": e.owner_subteam, "person": e.owner_person_id},
                    auto_id=f"if{e.pk}_%s",
                    people=people,
                )
                if can_edit
                else None,
            }
        )
    return {"icd": rows}
