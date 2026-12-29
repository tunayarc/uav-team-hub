"""Changing the score's base values (admins) and our estimates (members), audited (SPEC §10c).

Neither takes `RuleGuard`: rules writes take it first, so nothing here can wait for one while
holding a row that it needs. A quantity's numbers must stay in order across several rows, which
no constraint can check, so every write locks all rows of the quantity first.
"""

from decimal import Decimal, InvalidOperation

from django.contrib.auth import get_user_model
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction

from accounts.models import Role
from audit.actions import Action
from audit.services import record
from core.text import clean_line

from .models import (
    DIVISORS,
    FIELDS,
    HIGHER_IS_BETTER,
    NOTE_LENGTH,
    OWN_QUANTITIES,
    SOURCE_LENGTH,
    BaseValue,
    Basis,
    Estimate,
    Quantity,
)

VIDEO_MAX = 10


def _actor(actor, role: str, message: str):
    """The role as the database has it now, not as the request remembers it."""
    user = get_user_model().objects.filter(pk=getattr(actor, "pk", None)).first()
    if user is None or not user.has_role(role):
        raise PermissionDenied(message)
    return user


def _number(value) -> Decimal:
    try:
        number = Decimal(str(value).strip().replace(",", "."))
    except InvalidOperation:
        number = None
    if number is None or not number.is_finite():
        raise ValidationError({"value": "Enter a number."})
    if not 0 <= number < 10**9:
        raise ValidationError({"value": "Enter a number from 0 to 999 999 999."})
    if number != round(number, 3):
        raise ValidationError({"value": "Use at most 3 decimals."})
    return number


def _text(value: Decimal | None) -> str | None:
    return None if value is None else f"{value.normalize():f}"


# --- base values ------------------------------------------------------------------------------


def base_target(quantity: str) -> tuple[str, str]:
    """The numbers of a quantity are read and audited together."""
    return ("score.basevalue", quantity)


def base_data(row: BaseValue) -> dict:
    return {"value": _text(row.value), "status": row.status, "source": row.source}


def order_problem(quantity: str, values: dict[str, Decimal]) -> str:
    """What is wrong with the numbers of a quantity taken together, or ""."""
    if quantity == Quantity.VIDEO:
        return "" if values["step"] <= VIDEO_MAX else "The video has 10 points."
    weak, typical, strong = (values[name] for name in FIELDS)
    if quantity in HIGHER_IS_BETTER:
        if not weak <= typical <= strong:
            return "More is better here: weak, typical and strong must go up."
    elif not weak >= typical >= strong:
        return "Less is better here: weak, typical and strong must go down."
    low = values.get("low")
    if low is not None and low > strong:
        return "The lowest realistic value cannot be more than the strong field's."
    return ""


def set_base_value(
    actor, quantity: str, slot: str, *, value, status: str, source: str, request=None
) -> BaseValue:
    number, source = _number(value), clean_line(source)
    if number == 0:
        raise ValidationError({"value": "Enter a number above 0."})
    if status not in Basis.values:
        raise ValidationError({"status": "Choose assumption or calibrated."})
    if not source:
        raise ValidationError({"source": "Say where the number comes from."})
    if len(source) > SOURCE_LENGTH:
        raise ValidationError({"source": f"Keep the source to {SOURCE_LENGTH} characters."})
    with transaction.atomic():
        actor = _actor(actor, Role.ADMIN, "Only admins can change the base values.")
        rows = BaseValue.objects.select_for_update().filter(quantity=quantity).order_by("pk")
        found = {row.slot: row for row in rows}
        row = found.get(slot)
        if row is None:
            raise ValidationError("There is no such base value. Reload the page.")
        before = base_data(row)
        row.value, row.status, row.source = number, status, source
        if problem := order_problem(quantity, {name: one.value for name, one in found.items()}):
            raise ValidationError({"value": problem})
        after = base_data(row)
        if after == before:
            return row
        row.updated_by = actor
        row.save(update_fields=["value", "status", "source", "updated_by", "updated_at"])
        record(
            actor=actor,
            action=Action.SCORE_BASE_VALUE,
            target=base_target(quantity),
            before={slot: before},
            after={slot: after},
            request=request,
        )
    return row


# --- our estimates ------------------------------------------------------------------------------


def clean_estimate(quantity: str, value) -> Decimal | None:
    """The number to store; None for an empty field."""
    if value is None or str(value).strip() == "":
        return None
    number = _number(value)
    if number == 0 and quantity in DIVISORS:
        raise ValidationError({"value": "Enter a number above 0: the formula divides by it."})
    if quantity == Quantity.VIDEO and number > VIDEO_MAX:
        raise ValidationError({"value": "The video gives 0 to 10 points."})
    if quantity == Quantity.AUTONOMOUS and number not in (0, 1):
        raise ValidationError({"value": "Choose yes or no."})
    return number


def set_estimate(actor, quantity: str, value, note: str = "", *, request=None) -> Estimate | None:
    """An empty value takes the estimate back. None: there was nothing to take back."""
    if quantity not in OWN_QUANTITIES:
        raise ValidationError("There is no such value. Reload the page.")
    number, note = clean_estimate(quantity, value), clean_line(note)
    if len(note) > NOTE_LENGTH:
        raise ValidationError({"note": f"Keep the note to {NOTE_LENGTH} characters."})
    with transaction.atomic():
        actor = _actor(actor, Role.MEMBER, "Only members and admins can enter estimates.")
        if number is None and not Estimate.objects.filter(quantity=quantity).exists():
            return None
        # Made first and then locked, so that two people cannot both add the row.
        Estimate.objects.get_or_create(quantity=quantity, defaults={"updated_by": actor})
        row = Estimate.objects.select_for_update().get(quantity=quantity)
        before = row.value
        if number is None:
            note = ""
        if (before, row.note) == (number, note):
            return row
        row.value, row.note, row.updated_by = number, note, actor
        row.save(update_fields=["value", "note", "updated_by", "updated_at"])
        # The note stays out of the trail: audit events can never be corrected.
        record(
            actor=actor,
            action=Action.SCORE_ESTIMATE,
            target=row,
            before={"value": _text(before)},
            after={"value": _text(number)},
            request=request,
        )
    return row
