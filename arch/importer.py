"""`import_model`: load data/model.json into the database, idempotently (SPEC §4, D51).

1. `load()` reads the file; a key repeated inside one JSON object is an error
   (Python's json would silently keep the last one).
2. `validate()` checks the whole file (types, lengths, references, allocation
   layers) and returns every problem at once. Nothing is written if any is found.
3. `apply()` writes in one transaction: rows are matched by their natural key and
   created, updated, retired (gone from the file) or restored (back in the file).
   Nothing is deleted except many-to-many links, which carry no state. Ownership
   and ticks are never changed, except that an owner is cleared when its node or
   interface leaves the layers that can have one. A run that changes something
   writes one ModelImport row and one audit event; a run that changes nothing
   writes nothing.
"""

import hashlib
import json
from dataclasses import dataclass, field
from pathlib import Path

from django.db import transaction
from django.utils import timezone

from audit.actions import Action
from audit.services import record
from core.text import fold
from rules import services as rules

from .models import (
    LAYER_KEYS,
    OWNED_LAYERS,
    Allocation,
    BookNote,
    Capability,
    ConopsStep,
    Edge,
    GlossaryTerm,
    Kind,
    Layer,
    Method,
    ModelImport,
    Moe,
    Node,
    NodeState,
    OffNominal,
    Requirement,
    Tpm,
)

NEXT_LAYER = {"oa": "sa", "sa": "la", "la": "pa"}
CAPABILITY_LAYERS = ("sa", "la")  # D54: never OA or PA
SHORT, MEDIUM, LONG = 120, 300, 4000


class ModelFileError(ValueError):
    """The file cannot be imported; `problems` lists every reason."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("\n".join(problems))


def _no_duplicates(pairs):
    seen = {}
    for k, v in pairs:
        if k in seen:
            raise ModelFileError([f"The key {k!r} appears twice in one object."])
        seen[k] = v
    return seen


def load(path) -> tuple[dict, str]:
    raw = Path(path).read_bytes()
    try:
        data = json.loads(raw.decode("utf-8"), object_pairs_hook=_no_duplicates)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ModelFileError([f"Not a UTF-8 JSON file: {exc}"]) from None
    return data, hashlib.sha256(raw).hexdigest()


# --- validation -------------------------------------------------------------


@dataclass
class Checker:
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def fail(self, where: str, message: str) -> None:
        self.problems.append(f"{where}: {message}")

    def text(self, where, value, *, limit=SHORT, blank=False) -> str:
        if not isinstance(value, str):
            self.fail(where, "must be text")
            return ""
        if not blank and not value.strip():
            self.fail(where, "must not be blank")
        if len(value) > limit:
            self.fail(where, f"is longer than {limit} characters")
        return value

    def number(self, where, value, *, positive=False) -> int:
        if not isinstance(value, int) or isinstance(value, bool) or value < 0:
            self.fail(where, "must be a whole number, 0 or more")
            return 0
        if positive and value == 0:
            self.fail(where, "must be more than 0")
        if value > 32767:
            self.fail(where, "is too large")
        return value

    def row(self, where, value, sizes) -> list:
        if not isinstance(value, list) or len(value) not in sizes:
            self.fail(where, f"must be a list of {' or '.join(map(str, sizes))} items")
            return []
        return value

    def items(self, data, name) -> list:
        value = data.get(name)
        if not isinstance(value, list):
            self.fail(name, "must be a list")
            return []
        return value


def validate(data) -> list[str]:
    """Every problem with the file, or [] if it can be imported. Warnings are
    returned by `warnings()`; they never stop an import."""
    return _check(data).problems


def warnings(data) -> list[str]:
    return _check(data).warnings


def _check(data) -> Checker:
    c = Checker()
    if not isinstance(data, dict):
        c.fail("file", "must be a JSON object")
        return c

    layers = c.items(data, "layers")
    layer_ids = []
    nodes = {}  # key -> (layer key, node dict)
    for i, layer in enumerate(layers):
        where = f"layers[{i}]"
        if not isinstance(layer, dict):
            c.fail(where, "must be an object")
            continue
        lid = layer.get("id")
        if lid not in LAYER_KEYS:
            c.fail(where, f"id must be one of {', '.join(LAYER_KEYS)}")
            continue
        if lid in layer_ids:
            c.fail(where, f"layer {lid} appears twice")
        layer_ids.append(lid)
        c.text(f"{where}.code", layer.get("code"), limit=4)
        c.text(f"{where}.name", layer.get("name"))
        c.text(f"{where}.tr", layer.get("tr", ""), limit=200, blank=True)
        c.number(f"{where}.H", layer.get("H"), positive=True)
        guide = layer.get("g", {})
        if not isinstance(guide, dict):
            c.fail(f"{where}.g", "must be an object")
        else:
            for k in ("q", "book", "out", "read"):
                c.text(f"{where}.g.{k}", guide.get(k, ""), limit=LONG, blank=True)
        for j, node in enumerate(
            layer.get("nodes", []) if isinstance(layer.get("nodes"), list) else []
        ):
            nw = f"{where}.nodes[{j}]"
            if not isinstance(node, dict):
                c.fail(nw, "must be an object")
                continue
            key = c.text(f"{nw}.id", node.get("id"), limit=40)
            if key in nodes:
                c.fail(nw, f"node id {key!r} is used twice")
            nodes[key] = (lid, node)
            c.text(f"{nw}.l", node.get("l"), limit=200)
            if node.get("k") not in Kind.values:
                c.fail(nw, f"kind {node.get('k')!r} is not one of {', '.join(Kind.values)}")
            if node.get("st", "") not in NodeState.values:
                c.fail(nw, f"state {node.get('st')!r} is not one of custom, tbd, opt")
            c.text(f"{nw}.d", node.get("d", ""), limit=LONG, blank=True)
            for dim in ("x", "y"):
                c.number(f"{nw}.{dim}", node.get(dim))
            for dim in ("w", "h"):
                c.number(f"{nw}.{dim}", node.get(dim), positive=True)
        if not isinstance(layer.get("nodes"), list):
            c.fail(f"{where}.nodes", "must be a list")
    for lid in LAYER_KEYS:
        if lid not in layer_ids:
            c.fail("layers", f"layer {lid} is missing")

    reqs = {}
    for i, r in enumerate(c.items(data, "req")):
        where = f"req[{i}]"
        r = c.row(where, r, (6,))
        if not r:
            continue
        key = c.text(f"{where} id", r[0], limit=40)
        if key in reqs:
            c.fail(where, f"requirement {key!r} appears twice")
        reqs[key] = r
        c.text(f"{where} text", r[1], limit=LONG)
        c.text(f"{where} rationale", r[2], limit=LONG, blank=True)
        if r[3] not in Method.values:
            c.fail(where, f"method {r[3]!r} is not one of T, A, I, D")
        c.text(f"{where} source", r[4], blank=True)
        if not isinstance(r[5], list):
            c.fail(where, "functions must be a list")
        else:
            for f in r[5]:
                if f not in nodes:
                    c.fail(where, f"function {f!r} is not a node")

    # Node references: allocations, requirement lists.
    for key, (lid, node) in nodes.items():
        for t in node.get("to", []) or []:
            if t not in nodes:
                c.fail(f"node {key}", f"allocated to {t!r}, which is not a node")
            elif nodes[t][0] != NEXT_LAYER.get(lid):
                c.fail(
                    f"node {key}",
                    f"allocated to {t} in {nodes[t][0].upper()}; allocations go to the next "
                    f"layer down ({NEXT_LAYER.get(lid, 'none').upper()})",
                )
            elif t == key:
                c.fail(f"node {key}", "allocated to itself")
        for r in node.get("r", []) or []:
            if r not in reqs:
                c.fail(f"node {key}", f"lists requirement {r!r}, which does not exist")
            elif lid == "sa" and isinstance(reqs[r][5], list) and key not in reqs[r][5]:
                c.warnings.append(f"{key} lists {r}, but {r} does not list {key} as a function")

    for i, layer in enumerate(layers):
        if not isinstance(layer, dict) or layer.get("id") not in LAYER_KEYS:
            continue
        pairs = set()
        edges = layer.get("edges", [])
        if not isinstance(edges, list):
            c.fail(f"layers[{i}].edges", "must be a list")
            continue
        for j, e in enumerate(edges):
            where = f"{layer['id']} edge {j}"
            e = c.row(where, e, (3, 4))
            if not e:
                continue
            a, b = e[0], e[1]
            for end in (a, b):
                if end not in nodes:
                    c.fail(where, f"{end!r} is not a node")
                elif nodes[end][0] != layer["id"]:
                    c.fail(where, f"{end} is in {nodes[end][0].upper()}, not in this layer")
            if a == b:
                c.fail(where, "goes from a node to itself")
            if (a, b) in pairs:
                c.fail(where, f"{a} → {b} appears twice")
            pairs.add((a, b))
            c.text(f"{where} label", e[2], limit=200)
            if len(e) == 4 and e[3] != "neg":
                c.fail(where, 'the fourth item may only be "neg"')

    terms = set()
    for i, g in enumerate(c.items(data, "gloss")):
        g = c.row(f"gloss[{i}]", g, (2,))
        if g:
            term = c.text(f"gloss[{i}] term", g[0])
            if term in terms:
                c.fail(f"gloss[{i}]", f"term {term!r} appears twice")
            terms.add(term)
            c.text(f"gloss[{i}] definition", g[1], limit=LONG)
    names = set()
    for i, m in enumerate(c.items(data, "moe")):
        m = c.row(f"moe[{i}]", m, (2,))
        if m:
            name = c.text(f"moe[{i}] name", m[0])
            if name in names:
                c.fail(f"moe[{i}]", f"{name!r} appears twice")
            names.add(name)
            c.number(f"moe[{i}] weight", m[1])
    measures = set()
    for i, t in enumerate(c.items(data, "tpm")):
        t = c.row(f"tpm[{i}]", t, (4,))
        if t:
            measure = c.text(f"tpm[{i}] measure", t[0])
            if measure in measures:
                c.fail(f"tpm[{i}]", f"{measure!r} appears twice")
            measures.add(measure)
            c.text(f"tpm[{i}] unit", t[1], limit=40, blank=True)
            c.text(f"tpm[{i}] limit", t[2], blank=True)
            if t[3] and t[3] not in reqs:
                c.fail(f"tpm[{i}]", f"requirement {t[3]!r} does not exist")
    for name in ("conops", "offn"):
        for i, s in enumerate(c.items(data, name)):
            s = c.row(f"{name}[{i}]", s, (2,))
            if s:
                c.text(f"{name}[{i}] title", s[0])
                c.text(f"{name}[{i}] text", s[1], limit=LONG)
    for i, note in enumerate(c.items(data, "audit")):
        c.text(f"audit[{i}]", note, limit=LONG)
    caps = set()
    for i, cap in enumerate(c.items(data, "caps")):
        cap = c.row(f"caps[{i}]", cap, (2, 3))
        if not cap:
            continue
        key = c.text(f"caps[{i}] id", cap[0], limit=40)
        if key in caps:
            c.fail(f"caps[{i}]", f"capability {key!r} appears twice")
        caps.add(key)
        c.text(f"caps[{i}] label", cap[1])
        if len(cap) == 3:
            if not isinstance(cap[2], list):
                c.fail(f"caps[{i}]", "nodes must be a list")
            else:
                for n in cap[2]:
                    if n not in nodes:
                        c.fail(f"caps[{i}]", f"node {n!r} does not exist")
                    elif nodes[n][0] not in CAPABILITY_LAYERS:
                        # D54: a capability counts toward SA functions and LA components only.
                        c.fail(
                            f"caps[{i}]",
                            f"{n} is in {nodes[n][0].upper()}; capabilities link SA and LA "
                            "elements only",
                        )

    phase_ids, item_ids = set(), set()
    for i, p in enumerate(c.items(data, "phases")):
        where = f"phases[{i}]"
        if not isinstance(p, dict):
            c.fail(where, "must be an object")
            continue
        pid = c.text(f"{where}.id", p.get("id"), limit=40)
        if pid in phase_ids:
            c.fail(where, f"phase {pid!r} appears twice")
        phase_ids.add(pid)
        c.text(f"{where}.name", p.get("name"))
        c.text(f"{where}.lt", p.get("lt", ""), limit=200, blank=True)
        gate = p.get("gate")
        if gate is not None:
            gate = c.row(f"{where}.gate", gate, (2,))
            if gate:
                c.text(f"{where}.gate code", gate[0], limit=60)
                c.text(f"{where}.gate text", gate[1], limit=200, blank=True)
        items = p.get("items", [])
        if not isinstance(items, list):
            c.fail(f"{where}.items", "must be a list")
            continue
        for j, item in enumerate(items):
            iw = f"{where}.items[{j}]"
            item = c.row(iw, item, (2, 3))
            if not item:
                continue
            iid = c.text(f"{iw} id", item[0], limit=40)
            if iid in item_ids:
                c.fail(iw, f"item {iid!r} appears twice")
            item_ids.add(iid)
            c.text(f"{iw} text", item[1], limit=MEDIUM)
            if len(item) == 3 and item[2] not in nodes:
                c.fail(iw, f"links to {item[2]!r}, which is not a node")
    return c


# --- applying -----------------------------------------------------------------


@dataclass
class Changes:
    created: list = field(default_factory=list)
    updated: list = field(default_factory=list)
    retired: list = field(default_factory=list)
    restored: list = field(default_factory=list)

    def as_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if v}


def _upsert(model, rows: dict, now, *, key_of=lambda o: o.key, make=None) -> tuple[Changes, dict]:
    """Create or update `rows` ({key: field values}) and retire the rest.

    Returns the changes and {key: object} for every row in the file."""
    changes = Changes()
    existing = {key_of(o): o for o in model.objects.all()}
    result = {}
    for key, values in rows.items():
        obj = existing.get(key)
        if obj is None:
            obj = make(key, values) if make else model(key=key, **values)
            obj.full_clean(validate_unique=False, validate_constraints=False)
            obj.save()
            changes.created.append(_label(key))
        else:
            dirty = [f for f, v in values.items() if getattr(obj, f) != v]
            for f in dirty:
                setattr(obj, f, values[f])
            if obj.retired_at is not None:
                obj.retired_at = None
                dirty.append("retired_at")
                changes.restored.append(_label(key))
            elif dirty:
                changes.updated.append(_label(key))
            if dirty:
                obj.save(update_fields=dirty)
        result[key] = obj
    for key, obj in existing.items():
        if key not in rows and obj.retired_at is None:
            obj.retired_at = now
            obj.save(update_fields=["retired_at"])
            changes.retired.append(_label(key))
    return changes, result


def _label(key) -> str:
    return " → ".join(key) if isinstance(key, tuple) else key


def _set_links(manager, wanted: list, label: str, links: list) -> None:
    current = sorted(manager.values_list("key", flat=True))
    if current != sorted(wanted):
        manager.set(manager.model.objects.filter(key__in=wanted))
        links.append(label)


def apply(
    data: dict, *, actor=None, file_sha256: str = "", source: str = "cli"
) -> ModelImport | None:
    """Import a validated model file. Returns the ModelImport, or None if nothing changed."""
    problems = validate(data)
    if problems:
        raise ModelFileError(problems)
    from progress.models import Item, Origin, Phase

    now = timezone.now()
    summary: dict = {}
    with transaction.atomic():
        layer_rows = {
            L["id"]: {
                "code": L["code"],
                "name": L["name"],
                "question": L.get("tr", ""),
                "canvas_height": L["H"],
                "guide_question": L.get("g", {}).get("q", ""),
                "guide_books": L.get("g", {}).get("book", ""),
                "guide_outputs": L.get("g", {}).get("out", ""),
                "guide_reading": L.get("g", {}).get("read", ""),
                "order": LAYER_KEYS.index(L["id"]),
            }
            for L in data["layers"]
        }
        changes, layers = _upsert(Layer, layer_rows, now)
        summary["layers"] = changes.as_dict()

        node_rows, order = {}, 0
        for L in data["layers"]:
            for n in L["nodes"]:
                node_rows[n["id"]] = {
                    "layer_id": layers[L["id"]].pk,
                    "label": n["l"],
                    "kind": n["k"],
                    "description": n.get("d", ""),
                    "x": n["x"],
                    "y": n["y"],
                    "w": n["w"],
                    "h": n["h"],
                    "state": n.get("st", ""),
                    "order": order,
                    "search_text": fold(f"{n['id']} {n['l']} {n.get('d', '')}"),
                }
                order += 1
        changes, nodes = _upsert(Node, node_rows, now, make=lambda k, v: Node(key=k, **v))
        summary["nodes"] = changes.as_dict()

        req_rows = {
            r[0]: {
                "text": r[1],
                "rationale": r[2],
                "method": r[3],
                "source": r[4],
                "order": i,
                "search_text": fold(f"{r[0]} {r[1]}"),
            }
            for i, r in enumerate(data["req"])
        }
        changes, reqs = _upsert(Requirement, req_rows, now)
        summary["requirements"] = changes.as_dict()

        # Allocations, keyed by (source, target).
        alloc_rows = {}
        for L in data["layers"]:
            for n in L["nodes"]:
                for i, t in enumerate(n.get("to", []) or []):
                    alloc_rows[(n["id"], t)] = {
                        "source_id": nodes[n["id"]].pk,
                        "target_id": nodes[t].pk,
                        "order": i,
                    }
        node_key = {o.pk: k for k, o in nodes.items()}
        node_key.update(Node.objects.exclude(key__in=nodes).values_list("pk", "key"))
        changes, _ = _upsert(
            Allocation,
            alloc_rows,
            now,
            key_of=lambda a: (node_key[a.source_id], node_key[a.target_id]),
            make=lambda k, v: Allocation(**v),
        )
        summary["allocations"] = changes.as_dict()

        edge_rows = {}
        for L in data["layers"]:
            for i, e in enumerate(L["edges"]):
                edge_rows[(L["id"], e[0], e[1])] = {
                    "layer_id": layers[L["id"]].pk,
                    "source_id": nodes[e[0]].pk,
                    "target_id": nodes[e[1]].pk,
                    "label": e[2],
                    "negative": len(e) == 4,
                    "order": i,
                }
        layer_key = dict(Layer.objects.values_list("pk", "key"))
        changes, _ = _upsert(
            Edge,
            edge_rows,
            now,
            key_of=lambda e: (layer_key[e.layer_id], node_key[e.source_id], node_key[e.target_id]),
            make=lambda k, v: Edge(**v),
        )
        summary["edges"] = changes.as_dict()

        links: list[str] = []
        for L in data["layers"]:
            for n in L["nodes"]:
                _set_links(nodes[n["id"]].requirements, n.get("r", []) or [], n["id"], links)
        for r in data["req"]:
            _set_links(reqs[r[0]].functions, r[5], r[0], links)

        lists = {
            "moe": (Moe, {m[0]: {"name": m[0], "weight": m[1]} for m in data["moe"]}),
            "tpm": (
                Tpm,
                {
                    t[0]: {
                        "measure": t[0],
                        "unit": t[1],
                        "limit": t[2],
                        "requirement_id": reqs[t[3]].pk if t[3] else None,
                    }
                    for t in data["tpm"]
                },
            ),
            "conops": (
                ConopsStep,
                {str(i + 1): {"title": s[0], "text": s[1]} for i, s in enumerate(data["conops"])},
            ),
            "offnominal": (
                OffNominal,
                {str(i + 1): {"title": s[0], "text": s[1]} for i, s in enumerate(data["offn"])},
            ),
            "glossary": (
                GlossaryTerm,
                {
                    g[0]: {"term": g[0], "definition": g[1], "search_text": fold(f"{g[0]} {g[1]}")}
                    for g in data["gloss"]
                },
            ),
            "book_notes": (
                BookNote,
                {str(i + 1): {"text": t} for i, t in enumerate(data["audit"])},
            ),
            "capabilities": (Capability, {c[0]: {"label": c[1]} for c in data["caps"]}),
        }
        for name, (model, rows) in lists.items():
            for i, values in enumerate(rows.values()):
                values["order"] = i
            changes, objs = _upsert(model, rows, now)
            summary[name] = changes.as_dict()
            if model is Capability:
                for c in data["caps"]:
                    _set_links(objs[c[0]].nodes, c[2] if len(c) == 3 else [], c[0], links)
        summary["links"] = links

        phase_rows = {
            p["id"]: {
                "name": p["name"],
                "lead": p.get("lt", ""),
                "gate_code": (p.get("gate") or ["", ""])[0],
                "gate_text": (p.get("gate") or ["", ""])[1],
                "order": i,
            }
            for i, p in enumerate(data["phases"])
        }
        changes, phases = _upsert(Phase, phase_rows, now)
        summary["phases"] = changes.as_dict()
        item_rows = {}
        for p in data["phases"]:
            for i, item in enumerate(p["items"]):
                item_rows[item[0]] = {
                    "phase_id": phases[p["id"]].pk,
                    "text": item[1],
                    "node_id": nodes[item[2]].pk if len(item) == 3 else None,
                    "order": i,
                }
        changes, _ = _upsert(
            _ModelItems(Item, Origin),
            item_rows,
            now,
            make=lambda k, v: Item(key=k, origin=Origin.MODEL, **v),
        )
        summary["items"] = changes.as_dict()

        summary["owners_cleared"] = _clear_lost_owners()

        summary = {k: v for k, v in summary.items() if v}
        if not summary:
            return None
        model_import = ModelImport.objects.create(
            at=now, actor=actor, file_sha256=file_sha256, summary=summary
        )
        event = record(
            actor=actor,
            action=Action.MODEL_IMPORT,
            target=model_import,
            after={
                "source": source,
                "file_sha256": file_sha256,
                "counts": counts(summary),
                "changes": summary,
            },
        )
        rules.recheck("model", event)
    return model_import


class _ModelItems:
    """Item.objects limited to the model's items, for `_upsert` (team items have no key)."""

    def __init__(self, item_model, origin):
        self._model, self._origin = item_model, origin
        self.objects = self

    def all(self):
        return self._model.objects.filter(origin=self._origin.MODEL)


def _clear_lost_owners() -> list[str]:
    """Owners only exist on live LA/PA nodes and live PA interfaces (SPEC §4.1)."""
    cleared = []
    lost = Node.objects.exclude(owner_subteam="").exclude(
        retired_at__isnull=True, layer__key__in=OWNED_LAYERS
    )
    for node in lost:
        cleared.append(f"{node.key} (was {node.owner_subteam})")
    lost.update(owner_subteam="", owner_person=None)
    lost_edges = Edge.objects.exclude(owner_subteam="").exclude(
        retired_at__isnull=True, layer__key="pa"
    )
    for edge in lost_edges.select_related("source", "target"):
        cleared.append(f"{edge.source.key} → {edge.target.key} (was {edge.owner_subteam})")
    lost_edges.update(owner_subteam="", owner_person=None)
    return cleared


def counts(summary: dict) -> dict:
    """{"nodes": {"created": 105}, ...} from a summary of key lists."""
    return {
        table: {kind: len(keys) for kind, keys in changes.items()}
        if isinstance(changes, dict)
        else len(changes)
        for table, changes in summary.items()
    }
