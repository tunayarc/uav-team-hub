"""How model imports and owner changes read on the Activity page (ArchConfig.ready)."""

from urllib.parse import urlencode

from django.urls import reverse

from audit.targets import Phrase, Target

from .models import Edge, ModelImport, Node
from .services import subteam_name

TABLE_LABELS = {
    "layers": "Layers",
    "nodes": "Elements",
    "requirements": "Requirements",
    "allocations": "Allocations",
    "edges": "Flows and interfaces",
    "moe": "Measures of effectiveness",
    "tpm": "Performance measures",
    "conops": "ConOps steps",
    "offnominal": "Off-nominal scenarios",
    "glossary": "Glossary terms",
    "book_notes": "Book notes",
    "capabilities": "Capabilities",
    "links": "Trace links",
    "phases": "Phases",
    "items": "Rail steps",
    "owners_cleared": "Owners cleared",
}


def node_url(node: Node) -> str:
    query = urlencode({"layer": node.layer.key, "node": node.key})
    return f"{reverse('architecture')}?{query}#details"


def edge_url(edge: Edge) -> str:
    return f"{reverse('architecture')}?{urlencode({'layer': edge.layer.key})}#if-{edge.pk}"


def _ints(ids):
    return [int(i) for i in ids if i.isdigit()]


def describe_nodes(ids, viewer):
    found = Node.objects.select_related("layer").in_bulk(_ints(ids))
    return {
        str(pk): Target(
            f"{n.label} ({n.layer.code})", None if n.retired_at else node_url(n), n.label
        )
        for pk, n in found.items()
    }


def describe_edges(ids, viewer):
    found = Edge.objects.select_related("layer", "source", "target").in_bulk(_ints(ids))
    return {
        str(pk): Target(
            f"{e.source.label} → {e.target.label} ({e.label})",
            None if e.retired_at else edge_url(e),
            f"{e.source.label} → {e.target.label}",
        )
        for pk, e in found.items()
    }


def describe_imports(ids, viewer):
    return {str(pk): Target("the model", None) for pk in _ints(ids)}


def _owner_text(snapshot: dict) -> str:
    subteam = subteam_name(snapshot.get("owner_subteam") or "")
    person = snapshot.get("owner_person_name") or ""
    return " · ".join(p for p in (subteam, person) if p) or "nobody"


def describe_owner_changes(events):
    result = {}
    for event in events:
        before, after = event.before or {}, event.after or {}
        rows = []
        if "owner_subteam" in before or "owner_subteam" in after:
            rows.append(
                (
                    "Owner subteam",
                    subteam_name(before.get("owner_subteam") or "") or "–",
                    subteam_name(after.get("owner_subteam") or "") or "–",
                )
            )
        if "owner_person_name" in before or "owner_person_name" in after:
            rows.append(
                (
                    "Owner",
                    before.get("owner_person_name") or "–",
                    after.get("owner_person_name") or "–",
                )
            )
        result[event.pk] = rows
    return result


def describe_owner_phrases(events):
    result = {}
    for event in events:
        after = {**(event.before or {}), **(event.after or {})}
        text = _owner_text(after)
        if not (after.get("owner_subteam") or after.get("owner_person_name")):
            result[event.pk] = Phrase(
                "cleared the owner of", tag="Owner", short="cleared the owner"
            )
        else:
            result[event.pk] = Phrase(
                "gave", f"to {text}", tag="Owner", short=f"gave to {text}", qualifier=text
            )
    return result


def describe_import_changes(events):
    result = {}
    for event in events:
        counts = (event.after or {}).get("counts", {})
        rows = []
        for table, changed in counts.items():
            if isinstance(changed, dict):
                text = ", ".join(f"{n} {kind}" for kind, n in changed.items())
            else:
                text = f"{changed} changed"
            rows.append((TABLE_LABELS.get(table, table), "–", text))
        result[event.pk] = rows
    return result


def describe_import_phrases(events):
    result = {}
    for event in events:
        counts = (event.after or {}).get("counts", {})
        total = sum(sum(c.values()) if isinstance(c, dict) else c for c in counts.values())
        result[event.pk] = Phrase(
            "imported", f"from data/model.json ({total} changes)", tag="Model", short="imported"
        )
    return result


def register() -> None:
    from audit import targets

    for model, describer in (
        (Node, describe_nodes),
        (Edge, describe_edges),
        (ModelImport, describe_imports),
    ):
        targets.register(model._meta.label_lower, describer)
    for model in (Node, Edge):
        targets.register_changes(model._meta.label_lower, describe_owner_changes)
        targets.register_phrases(model._meta.label_lower, describe_owner_phrases)
    targets.register_changes(ModelImport._meta.label_lower, describe_import_changes)
    targets.register_phrases(ModelImport._meta.label_lower, describe_import_phrases)
