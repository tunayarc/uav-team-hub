"""Ticking, unticking, adding and deleting steps on the progress rail (SPEC §5).

Every change needs a member or admin, runs in one transaction with its audit
event, and is safe to repeat: ticking a ticked step changes nothing and writes no
event (the UPDATE only matches a step in the expected state).
"""

import re
from dataclasses import dataclass, field

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from accounts.models import Role
from audit.actions import Action
from audit.services import record
from core.csvfile import to_csv

from .models import ITEM_TEXT_MAX, Item, Origin, Phase

_CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def _require_member(actor) -> None:
    if not (actor is not None and actor.is_authenticated and actor.has_role(Role.MEMBER)):
        raise PermissionDenied("Only members and admins can change the progress rail.")


def _live(pk) -> Item:
    try:
        return Item.objects.live().select_related("phase").get(pk=pk)
    except Item.DoesNotExist:
        raise ValidationError("That step no longer exists. Reload the page.") from None


def _reason(reason: str, message: str) -> str:
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError({"reason": message})
    return reason


def tick(actor, pk, *, request=None) -> Item:
    _require_member(actor)
    with transaction.atomic():
        item = _live(pk)
        now = timezone.now()
        changed = (
            Item.objects.live()
            .filter(pk=pk, checked_at__isnull=True)
            .update(checked_at=now, checked_by=actor)
        )
        if changed:
            item.checked_at, item.checked_by = now, actor
            record(
                actor=actor,
                action=Action.PROGRESS_TICK,
                target=item,
                before={"checked_at": None},
                after={"checked_at": now.isoformat(), "phase": item.phase.key},
                request=request,
            )
        else:
            item.refresh_from_db()
    return item


def untick(actor, pk, reason: str, *, request=None) -> Item:
    _require_member(actor)
    reason = _reason(reason, "Say why this step is not done after all.")
    with transaction.atomic():
        item = _live(pk)
        old = Item.objects.select_for_update().get(pk=pk)
        changed = (
            Item.objects.live()
            .filter(pk=pk, checked_at__isnull=False)
            .update(checked_at=None, checked_by=None)
        )
        if changed:
            record(
                actor=actor,
                action=Action.PROGRESS_UNTICK,
                target=item,
                before={
                    "checked_at": old.checked_at.isoformat(),
                    "checked_by": old.checked_by_id,
                },
                after={"checked_at": None, "phase": item.phase.key},
                reason=reason,
                request=request,
            )
        item.refresh_from_db()
    return item


def clean_text(text: str) -> str:
    text = " ".join(_CONTROL.sub(" ", text or "").split())
    if not text:
        raise ValidationError({"text": "Write the step, e.g. “Bench-test the ESC”."})
    if len(text) > ITEM_TEXT_MAX:
        raise ValidationError({"text": f"Keep the step under {ITEM_TEXT_MAX} characters."})
    return text


def add_item(actor, phase: Phase, text: str, *, request=None) -> Item:
    _require_member(actor)
    text = clean_text(text)
    with transaction.atomic():
        phase = Phase.objects.live().select_for_update().get(pk=phase.pk)
        last = phase.items.aggregate(last=Max("order"))["last"]
        item = Item.objects.create(
            phase=phase,
            text=text,
            origin=Origin.TEAM,
            created_by=actor,
            order=(last or 0) + 1,
        )
        record(
            actor=actor,
            action=Action.PROGRESS_ITEM_ADD,
            target=item,
            after={"phase": phase.key, "text": text},
            request=request,
        )
    return item


def delete_item(actor, pk, reason: str, *, request=None) -> Item:
    """Soft delete a step the team added; the model's own steps come from the file."""
    _require_member(actor)
    reason = _reason(reason, "Say why this step is being deleted.")
    with transaction.atomic():
        item = Item.objects.live().select_for_update().select_related("phase").filter(pk=pk).first()
        if item is None:
            raise ValidationError("That step no longer exists. Reload the page.")
        if item.origin != Origin.TEAM:
            raise ValidationError("Steps from the model are changed in data/model.json.")
        item.deleted_at, item.deleted_by, item.delete_reason = timezone.now(), actor, reason
        item.save(update_fields=["deleted_at", "deleted_by", "delete_reason"])
        record(
            actor=actor,
            action=Action.PROGRESS_ITEM_DELETE,
            target=item,
            before={"phase": item.phase.key, "text": item.text},
            after=None,
            reason=reason,
            request=request,
        )
    return item


# --- the rail as shown --------------------------------------------------------------


@dataclass
class PhaseRow:
    phase: Phase
    items: list[Item] = field(default_factory=list)

    @property
    def done(self) -> int:
        return sum(1 for i in self.items if i.is_checked)

    @property
    def total(self) -> int:
        return len(self.items)

    @property
    def complete(self) -> bool:
        return self.total > 0 and self.done == self.total


@dataclass
class Rail:
    phases: list[PhaseRow]

    @property
    def done(self) -> int:
        return sum(p.done for p in self.phases)

    @property
    def total(self) -> int:
        return sum(p.total for p in self.phases)

    @property
    def percent(self) -> int:
        return round(self.done * 100 / self.total) if self.total else 0

    def phase(self, key: str) -> PhaseRow | None:
        return next((p for p in self.phases if p.phase.key == key), None)


def rail() -> Rail:
    """Live phases with their live steps, in two queries."""
    rows = {p.pk: PhaseRow(p) for p in Phase.objects.live()}
    items = (
        Item.objects.live()
        .filter(phase__in=rows)
        .select_related("checked_by", "node__layer")
        .order_by("phase__order", "order", "pk")
    )
    for item in items:
        rows[item.phase_id].items.append(item)
    return Rail(list(rows.values()))


def progress_csv() -> str:
    """Every step of the rail, for the export (SPEC §10): never who added or ticked it."""
    header = ["Phase", "Phase name", "Step", "Text", "Element", "Added by the team"]
    header += ["Done", "Done on"]
    return to_csv(
        header,
        (
            [row.phase.key, row.phase.name, item.key or f"team-{item.pk}", item.text]
            + [item.node.key if item.node else "", "yes" if item.is_team else "no"]
            + ["yes" if item.is_checked else "no"]
            + [timezone.localdate(item.checked_at).isoformat() if item.is_checked else ""]
            for row in rail().phases
            for item in row.items
        ),
    )
