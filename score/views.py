"""The Score pages (SPEC §10c; docs/plans/milestone-3c.md, "The pages").

Everyone signed in reads them and may try values; members and admins type in estimates and
save scenarios. The services check the role again.
"""

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import Http404, HttpResponseRedirect
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from accounts.models import Role
from accounts.permissions import role_required
from core.formerrors import flash_form_error
from rules import services as rules
from rules.models import RulebookVersion, ScoreFormula, VersionStatus

from . import compare, flights, page, scenarios, services
from .formats import number, points
from .forms import CONTROL, YES_NO_FIELDS, EstimateForm, ScenarioForm
from .models import (
    FIELD_QUANTITIES,
    FIELDS,
    BaseValue,
    Basis,
    Quantity,
    Scenario,
    Slot,
    slots_of,
)
from .values import own_values

PRESETS = [(name, Slot(name).label.removesuffix(" field")) for name in FIELDS]


def _versions() -> list[RulebookVersion]:
    """The versions with a formula to choose from; a draft can still change, so it is none."""
    rows = RulebookVersion.objects.live().filter(score_formula__isnull=False)
    return list(rows.exclude(status=VersionStatus.DRAFT).select_related("score_formula"))


def _render(request, preset: str, form=None, status=200):
    context = {
        "page_title": "Score",
        "lead": "How many of the competition points we would get, and what to improve first.",
        "preset": preset,
        "presets": PRESETS,
        "preset_label": Slot(preset).label,
    }
    versions = _versions()
    asked = _id((request.POST if form else request.GET).get("version", ""))
    version = next((one for one in versions if one.pk == asked), None) or rules.active_version()
    formula = next((one.score_formula for one in versions if one == version), None)
    current = not version or version.status == VersionStatus.ACTIVE
    context |= {"version": version, "formula": formula, "versions": versions, "current": current}
    context["version_query"] = "" if current else f"&version={version.pk}"
    if formula:
        today = timezone.localdate()
        values = form.values if form else own_values(today)
        built = page.build(formula, version, values, preset)
        member = request.user.has_role(Role.MEMBER)
        if member and form is None:
            form = EstimateForm(values)
        context |= {
            "score": built,
            "form": form if member else None,
            "values": [
                {
                    "label": one.label,
                    "value": page.amount(one.quantity, one.value),
                    "origin": one.origin,
                    "sources": one.sources,
                    "note": one.note,
                    "estimate": one.estimate,
                    "estimated": one.estimate and page.amount(one.quantity, one.estimate.value),
                }
                for one in values.values()
            ],
            "open_values": bool(built.missing) or status != 200 or "values" in request.GET,
            "open_questions": page.OPEN_QUESTIONS,
            "sheet_counts": [("Rulebook", str(version)), ("Missing", len(built.missing))],
        }
    return render(request, "score/page.html", context, status=status)


@role_required(Role.VIEWER)
@require_GET
def score_page(request):
    return _render(request, page.preset_of(request.GET.get("field")))


@role_required(Role.MEMBER)
@require_POST
def estimates(request):
    preset = page.preset_of(request.POST.get("field"))
    values = own_values(timezone.localdate())
    form = EstimateForm(values, request.POST)
    if not form.is_valid():
        return _render(request, preset, form=form, status=400)
    saved = form.save(request.user, request=request)
    if saved:
        messages.success(request, f"Saved {saved} estimate{'' if saved == 1 else 's'}.")
    else:
        messages.info(request, "Nothing changed.")
    chosen = _id(request.POST.get("version", ""))
    version = f"&version={chosen}" if chosen else ""
    return HttpResponseRedirect(f"{reverse('score')}?field={preset}{version}&values=1#values")


# --- scenarios and flights ------------------------------------------------------------------


def _formula():
    version = rules.active_version()
    return version, version and ScoreFormula.objects.filter(version=version).first()


def _id(text: str) -> int | None:
    return int(text) if text.isascii() and text.isdigit() and len(text) < 10 else None


def _scenarios():
    return Scenario.objects.live().select_related("version", "created_by")


def _start(request, today, preset):
    """What the form shows before anything is typed: (ours, field, what it was taken from)."""
    if pk := _id(request.GET.get("from", "")):
        source = get_object_or_404(_scenarios().prefetch_related("values"), pk=pk)
        ours, field, _ = scenarios.stored(source)
        return ours, field, f"A copy of {source.name}."
    current = scenarios.from_current(own_values(today))
    field = scenarios.from_preset(page.base_values(), preset)
    if pk := _id(request.GET.get("flight", "")):
        entry = get_object_or_404(flights.flight_entries(today), pk=pk)
        flight = flights.read(entry, current)
        words = f"From the flight {flight.name}, against the {Slot(preset).label.lower()}."
        return flight.ours, field, words
    return current, field, f"Our values of today, against the {Slot(preset).label.lower()}."


def _judged_context(formula, ours, field, limits) -> dict:
    judged = scenarios.judge(formula, ours, field, limits)
    others = {name: (given.value, given.origin) for name, given in field.items()}
    video = ours.get("video")
    return {
        "judged": judged,
        "video": video and {"points": points(video.value), "origin": video.origin},
        "video_max": number(formula.video_max),
        "conduct": points(judged.total.conduct) if judged.total.conduct else "",
        "tasks": [
            {
                "name": name,
                "points": points(task.points),
                "maximum": number(task.maximum),
                "why": flights.WHY.get(task.why, ""),
                "factor": number(task.factor) if task.factor != 1 else "",
                "penalty": number(task.penalty) if task.penalty else "",
                "rows": page.rows(task, ours, others),
            }
            for name, task in (("Task 1", judged.total.task1), ("Task 2", judged.total.task2))
        ],
    }


@role_required(Role.VIEWER)
@require_http_methods(["GET", "HEAD", "POST"])
def scenario_new(request):
    version, formula = _formula()
    context = {"page_title": "New scenario", "version": version, "formula": formula}
    if not formula:
        return render(request, "score/scenario_form.html", context)
    today = timezone.localdate()
    preset = page.preset_of(request.GET.get("field"))
    ours, field, started = _start(request, today, preset)
    data = request.POST if request.method == "POST" else None
    form = ScenarioForm(ours, field, formula.conduct_penalty_max, data)
    member = request.user.has_role(Role.MEMBER)
    status = 200
    context |= {
        "lead": "Try other values, ours or the field’s. Nothing changes until you save.",
        "form": form,
        "member": member,
        "started": started,
        "sheet_counts": [("Rulebook", str(version))],
    }
    if data is not None:
        if form.is_valid():
            limits = scenarios.limits_for(version)
            over = scenarios.judge(formula, form.ours, form.field, limits).over
            if over:
                form.add_error(None, over)
            elif request.POST.get("do") == "save":
                if not member:
                    raise PermissionDenied
                try:
                    saved = services.save_scenario(
                        request.user,
                        form.cleaned_data["name"],
                        form.cleaned_data["note"],
                        version.pk,
                        form.ours,
                        form.field,
                        request=request,
                    )
                except ValidationError as error:
                    for name, texts in getattr(
                        error, "message_dict", {None: error.messages}
                    ).items():
                        form.add_error(name if name in form.fields else None, texts)
                        if name in form.fields:
                            form.fields[name].widget.attrs |= {
                                "aria-invalid": "true",
                                "aria-describedby": f"s-{name}-e",
                            }
                else:
                    messages.success(request, f"Saved scenario {saved.name}.")
                    return redirect("score-scenario", pk=saved.pk)
            else:
                context |= _judged_context(formula, form.ours, form.field, limits)
        status = 400 if form.errors else 200
    return render(request, "score/scenario_form.html", context, status=status)


LIMIT_LABELS = {
    "mass_g": "Take-off mass limit",
    "setup_s": "Setup time limit",
    "time1_s": "Task 1 time limit",
    "time2_s": "Task 2 time limit",
    "drop_m": "Drop distance limit",
}


def _shown(code: str, given) -> tuple[str, str]:
    """(label, value in words) of one of our stored values."""
    if code in YES_NO_FIELDS:
        label, choices = YES_NO_FIELDS[code]
        words = dict(CONTROL if code.startswith("autonomous") else choices)
        return label, words[f"{given.value:.0f}"]
    if code == "conduct":
        return "Conduct penalty", f"{number(given.value)} points"
    return Quantity(code).label, page.amount(code, given.value)


@role_required(Role.VIEWER)
@require_GET
def scenario_page(request, pk):
    row = get_object_or_404(_scenarios().prefetch_related("values"), pk=pk)
    formula = get_object_or_404(ScoreFormula, version=row.version)
    ours, field, limits = scenarios.stored(row)
    member = request.user.has_role(Role.MEMBER)
    own = row.created_by_id == request.user.pk
    context = {
        "page_title": row.name,
        "lead": row.note,
        "scenario": row,
        "member": member,
        "may_delete": member and (own or request.user.has_role(Role.ADMIN)),
        "values": [(*_shown(code, given), given) for code, given in ours.items()],
        "limits": [
            (LIMIT_LABELS[code], f"{number(given.value)} {code.rsplit('_', 1)[1]}", given.source)
            for code, given in limits.items()
        ],
        "sheet_counts": [("Rulebook", str(row.version))],
    }
    context |= _judged_context(formula, ours, field, limits)
    return render(request, "score/scenario.html", context)


@role_required(Role.MEMBER)
@require_POST
def scenario_delete(request, pk):
    row = get_object_or_404(Scenario.objects.live(), pk=pk)
    try:
        services.delete_scenario(request.user, pk, request.POST.get("reason", ""), request=request)
    except ValidationError as error:
        flash_form_error(request, f"scenario-{pk}.delete", error)
        return redirect("score-scenario", pk=pk)
    messages.success(request, f"Deleted scenario {row.name}.")
    return redirect("score-compare")


@role_required(Role.VIEWER)
@require_GET
def compare_page(request):
    version, formula = _formula()
    context = {"page_title": "Compare", "version": version, "formula": formula}
    if not formula:
        return render(request, "score/compare.html", context)
    today = timezone.localdate()
    current = scenarios.from_current(own_values(today))
    base = page.base_values()
    limits = scenarios.limits_for(version)
    saved = list(_scenarios().prefetch_related("values"))
    by_id = {row.pk: row for row in saved}
    formulas_by_version = {
        one.version_id: one
        for one in ScoreFormula.objects.filter(version__in={row.version_id for row in saved})
    }
    flown = [flights.read(entry, current) for entry in flights.flight_entries(today)]

    against = request.GET.get("against", "")
    chosen = by_id.get(_id(against[1:])) if against.startswith("s") else None
    if chosen:
        field, words = scenarios.stored(chosen)[1], f"the field saved in {chosen.name}"
    else:
        against = page.preset_of(against)
        field, words = scenarios.from_preset(base, against), f"the {Slot(against).label.lower()}"

    flight_rows = {flight.entry.pk: flight for flight in flown}
    columns, asked = [], list(dict.fromkeys(request.GET.getlist("show")))
    for key in asked:
        pk = _id(key[1:])
        if key.startswith("f") and pk in flight_rows:
            flight = flight_rows[pk]
            url = f"{reverse('log')}?open={pk}#entry-{pk}"
            columns.append(
                compare.Column(
                    flight.name, "Flight", url, str(version), formula, limits, flight.ours, flight
                )
            )
        elif key.startswith("s") and pk in by_id:
            row = by_id[pk]
            ours, _, its_limits = scenarios.stored(row)
            columns.append(
                compare.Column(
                    row.name,
                    "Scenario",
                    reverse("score-scenario", args=[pk]),
                    str(row.version),
                    formulas_by_version[row.version_id],
                    its_limits,
                    ours,
                )
            )
    too_many = len(columns) > compare.COLUMNS
    columns = columns[: compare.COLUMNS]
    context |= {
        "lead": "What each logged flight would have scored, and saved scenarios side by side.",
        "columns": columns,
        "table": compare.table(columns, field) if columns else None,
        "too_many": too_many,
        "most": compare.COLUMNS,
        "asked": asked,
        "against": against,
        "against_words": words,
        "presets": PRESETS,
        "member": request.user.has_role(Role.MEMBER),
        "flights": [
            (flight, f"f{flight.entry.pk}", flights.score(formula, flight, field, limits))
            for flight in flown
        ],
        "scenarios": [(row, f"s{row.pk}") for row in saved],
        "sheet_counts": [("Rulebook", str(version)), ("Flights", len(flown))],
    }
    return render(request, "score/compare.html", context)


# --- the field: the base values ----------------------------------------------------------------


def _key_of(quantity: str) -> str:
    """For a form key (`core.formerrors`), which takes no underscore."""
    return quantity.replace("_", "-")


def _field_groups() -> list[dict]:
    """By quantity, in the order of the formula, each number with its source and status."""
    rows = BaseValue.objects.select_related("updated_by")
    found = {(row.quantity, row.slot): row for row in rows}
    groups = []
    for quantity in FIELD_QUANTITIES:
        numbers = [
            {
                "slot": slot,
                "label": Slot(slot).label,
                "row": row,
                "shown": page.amount(quantity, row.value),
                "plain": f"{row.value.normalize():f}",
            }
            for slot in slots_of(quantity)
            if (row := found.get((quantity, slot)))
        ]
        label = Quantity(quantity).label
        key = _key_of(quantity)
        used = [one["row"].status for one in numbers]
        by_slot = {one["slot"]: one["shown"] for one in numbers}
        groups.append(
            {
                "quantity": quantity,
                "key": key,
                "label": label,
                "numbers": numbers,
                "cells": [(Slot(slot).label, slot, by_slot.get(slot, "")) for slot in Slot.values],
                "statuses": [(code, used.count(code)) for code in Basis.values if code in used],
            }
        )
    return groups


@role_required(Role.VIEWER)
@require_GET
def field_page(request):
    context = {
        "page_title": "The field",
        "lead": "What we take the other teams to have. These are not measurements of theirs.",
        "groups": _field_groups(),
        "bases": Basis.choices,
        "open": request.GET.get("open", ""),
        "admin": request.user.has_role(Role.ADMIN),
    }
    return render(request, "score/field.html", context)


@role_required(Role.ADMIN)
@require_POST
def field_edit(request, quantity, slot):
    if quantity not in FIELD_QUANTITIES or slot not in slots_of(quantity):
        raise Http404
    try:
        services.set_base_value(
            request.user,
            quantity,
            slot,
            value=request.POST.get("value", ""),
            status=request.POST.get("status", ""),
            source=request.POST.get("source", ""),
            request=request,
        )
    except ValidationError as error:
        flash_form_error(request, f"base-{_key_of(quantity)}.{slot}", error)
    else:
        label = Quantity(quantity).label
        messages.success(request, f"Saved {label}, {Slot(slot).label.lower()}.")
    return redirect(f"{reverse('score-field')}?open={quantity}#q-{quantity}")
