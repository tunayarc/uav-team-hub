"""The Project log pages (SPEC §6): the list with its filters, New entry, edit, delete.

Reads are for every signed-in person; writes need a member (checked first, then again in
the service, which also decides who may change which entry). A failed form re-renders with
status 400 and keeps what was typed; the small delete form shows its error inside itself
(core.formerrors)."""

from dataclasses import replace
from urllib.parse import urlencode

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Prefetch, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from accounts.models import Role
from accounts.permissions import role_required
from audit.models import AuditEvent
from core.formerrors import flash_form_error

from . import services
from .forms import (
    INFO_ROWS,
    MEASUREMENT_ROWS,
    DeleteEntryForm,
    EntryForm,
    InfoRowForm,
    LogFilterForm,
    MeasurementRowForm,
    RuleForm,
    TypeForm,
    row_formset,
)
from .models import EntryType, LogEntry, LogImage, MeasurementType
from .timeline import entry_days

PAGE_SIZE = 50
FIELD_FOR = {"title", "text", "date", "type", "configuration", "node", "subteam", "lang", "reason"}


# --- the list -------------------------------------------------------------------------------


def _page_of(entry: LogEntry) -> int:
    """The page of the unfiltered log that holds `entry` (newest first)."""
    newer = LogEntry.objects.live().filter(
        Q(date__gt=entry.date) | Q(date=entry.date, pk__gt=entry.pk)
    )
    return newer.count() // PAGE_SIZE + 1


@role_required(Role.VIEWER)
@require_GET
def log_list(request):
    form = LogFilterForm(request.GET)
    form.is_valid()
    data = {k: v for k, v in form.cleaned_data.items() if v}
    if "__all__" in form.errors:  # "From" after "To": ignore both dates
        data.pop("date_from", None)
        data.pop("date_to", None)
    active = sum(1 for key in data if key != "node")
    entries = services.filter_entries(data).prefetch_related(
        "results__capability",
        "measurements__type",
        "info_rows",
        Prefetch("images", queryset=LogImage.objects.live(), to_attr="photos"),
    )
    open_pk = int(request.GET["open"]) if request.GET.get("open", "").isdigit() else None
    page = Paginator(entries, PAGE_SIZE).get_page(request.GET.get("page"))
    for entry in page.object_list:
        entry.can_edit = services.can_edit(request.user, entry)
        entry.open = entry.pk == open_pk
        if entry.open:
            entry.history = list(
                AuditEvent.objects.filter(
                    target_type="logbook.logentry", target_id=str(entry.pk)
                ).select_related("actor")[:20]
            )
    stats = services.capability_stats()
    week = services.this_week()
    total = LogEntry.objects.live().count()
    return render(
        request,
        "logbook/log.html",
        {
            "page_title": "Project log",
            "lead": "What we did, why, and what happened: the raw material of the paper.",
            "form": form,
            "active_filters": active,
            "page": page,
            "days": entry_days(page.object_list),
            "pager_base": reverse("log"),
            "week": week,
            "stats": stats,
            "total": total,
            "node_filter": data.get("node", ""),
            "sheet_counts": [
                ("Entries", total),
                ("Needs translation", LogEntry.objects.live().filter(lang="tr").count()),
                ("Tests this week", week.tests),
            ],
        },
    )


@role_required(Role.VIEWER)
@require_GET
def entry_address(request, pk):
    """/log/<id>/: the list page that holds the entry, with it open and focused."""
    entry = get_object_or_404(LogEntry.objects.live(), pk=pk)
    query = urlencode({"page": _page_of(entry), "open": entry.pk})
    return redirect(f"{reverse('log')}?{query}#entry-{entry.pk}")


# --- the form --------------------------------------------------------------------------------


def _kinds(entry=None):
    """Types a row may choose: live ones, and the retired ones the entry already has."""
    keep = {m.type_id for m in entry.measurements.all()} if entry else set()
    return MeasurementType.objects.filter(Q(retired_at__isnull=True) | Q(pk__in=keep))


def _entry_initial(entry) -> tuple[dict, list, list]:
    results, measurements, info = services._current(entry)
    initial = {
        "type": entry.type,
        "title": entry.title,
        "text": entry.text,
        "date": entry.date,
        "is_flight": entry.is_flight,
        "in_export": entry.in_export,
        "configuration": entry.configuration,
        "node": entry.node_id or "",
        "subteam": entry.subteam,
        "lang": entry.lang if entry.lang_manual else "",
    }
    initial.update({f"result_{key}": result for key, result in results.items()})
    kinds = {k.code: k.pk for k in MeasurementType.objects.all()}
    m_initial = [
        {"type": kinds[code], "value": services._num(value)} for code, value in measurements
    ]
    i_initial = [{"key": k, "value": v, "unit": u} for k, v, u in info]
    return initial, m_initial, i_initial


def _new_initial(request) -> dict:
    defaults = services.entry_defaults(
        request.user,
        type=request.GET.get("type"),
        node=request.GET.get("node"),
        capability=request.GET.get("capability"),
    )
    initial = {
        "type": defaults["type"],
        "date": defaults["date"],
        "subteam": defaults["subteam"],
        "configuration": defaults["configuration"],
        "node": defaults["node"].pk if defaults["node"] else "",
    }
    if defaults["capability"]:
        # Listed and marked, but unset: every result is an explicit choice.
        initial["focus_capability"] = defaults["capability"].key
    return initial


def _render_form(request, form, mforms, iforms, *, entry=None, photo_errors=(), status=200):
    return render(
        request,
        "logbook/entry_form.html",
        {
            "page_title": "Edit entry" if entry else "New entry",
            "lead": (
                "Change what was recorded. Every change shows on Activity."
                if entry
                else "What happened, in a few words. Only the title is needed."
            ),
            "form": form,
            "measurements": mforms,
            "info": iforms,
            "entry": entry,
            "photo_errors": photo_errors,
            "photo_count": entry.images.live().count() if entry else 0,
            "max_photos": services.MAX_IMAGES_PER_ENTRY,
            # A browser never keeps a chosen file over a reload of the form.
            "photos_dropped": status == 400 and bool(request.FILES),
            "focus_capability": form.initial.get("focus_capability", ""),
            "test_open": (
                form["type"].value() == EntryType.TEST
                or bool(entry and entry.type == EntryType.TEST)
            ),
        },
        status=status,
    )


def _spread_errors(form, exc: ValidationError) -> None:
    """Show a service's ValidationError next to the field it names, else on the form."""
    if hasattr(exc, "error_dict"):
        for field, errors in exc.error_dict.items():
            for error in errors:
                form.add_error(field if field in form.fields else None, error)
    else:
        for message in exc.messages:
            form.add_error(None, message)


def _rows(mforms, iforms):
    measurements = [
        (f.cleaned_data["type"], f.cleaned_data["number"])
        for f in mforms
        if f.cleaned_data.get("type") and "number" in f.cleaned_data
    ]
    info = [
        (
            f.cleaned_data.get("key", ""),
            f.cleaned_data.get("value", ""),
            f.cleaned_data.get("unit", ""),
        )
        for f in iforms
    ]
    return measurements, info


def _bound(request, entry=None):
    needs_reason = bool(entry) and not services.is_author(request.user, entry)
    form = EntryForm(request.POST, needs_reason=needs_reason)
    kinds = _kinds(entry)
    mforms = row_formset(
        MeasurementRowForm,
        extra=MEASUREMENT_ROWS,
        prefix="m",
        data=request.POST,
        form_kwargs={"kinds": kinds},
    )
    iforms = row_formset(InfoRowForm, extra=INFO_ROWS, prefix="i", data=request.POST)
    return form, mforms, iforms


def _save(request, entry=None):
    form, mforms, iforms = _bound(request, entry)
    valid = form.is_valid()
    valid = mforms.is_valid() and valid
    valid = iforms.is_valid() and valid
    if not valid:
        for formset in (mforms, iforms):
            for error in formset.non_form_errors():
                form.add_error(None, error)
        return _render_form(request, form, mforms, iforms, entry=entry, status=400)
    measurements, info = _rows(mforms, iforms)
    photos = request.FILES.getlist("photos")
    try:
        if entry is None:
            saved = services.create_entry(
                request.user,
                form.entry_data(),
                form.results(),
                measurements,
                info,
                photos=photos,
                request=request,
            )
        else:
            saved = services.update_entry(
                request.user,
                entry.pk,
                form.entry_data(),
                form.results(),
                measurements,
                info,
                form.cleaned_data.get("reason", ""),
                photos=photos,
                request=request,
            )
    except ValidationError as exc:
        photo_errors = []
        if hasattr(exc, "error_dict") and "photos" in exc.error_dict:
            photo_errors = ValidationError(exc.error_dict["photos"]).messages
        else:
            _spread_errors(form, exc)
        return _render_form(
            request,
            form,
            mforms,
            iforms,
            entry=entry,
            photo_errors=photo_errors,
            status=400,
        )
    messages.success(request, f"Saved {saved.title}.")
    return redirect("log-entry", pk=saved.pk)


@role_required(Role.MEMBER)
def new_entry(request):
    if request.method == "POST":
        return _save(request)
    form = EntryForm(initial=_new_initial(request))
    mforms = row_formset(
        MeasurementRowForm, extra=MEASUREMENT_ROWS, prefix="m", form_kwargs={"kinds": _kinds()}
    )
    iforms = row_formset(InfoRowForm, extra=INFO_ROWS, prefix="i")
    return _render_form(request, form, mforms, iforms)


@role_required(Role.MEMBER)
def edit_entry(request, pk):
    entry = get_object_or_404(LogEntry.objects.live(), pk=pk)
    if not services.can_edit(request.user, entry):
        raise PermissionDenied
    if request.method == "POST":
        return _save(request, entry)
    initial, m_initial, i_initial = _entry_initial(entry)
    needs_reason = not services.is_author(request.user, entry)
    form = EntryForm(initial=initial, needs_reason=needs_reason)
    mforms = row_formset(
        MeasurementRowForm,
        extra=1,
        prefix="m",
        initial=m_initial,
        form_kwargs={"kinds": _kinds(entry)},
    )
    iforms = row_formset(InfoRowForm, extra=1, prefix="i", initial=i_initial)
    return _render_form(request, form, mforms, iforms, entry=entry)


@role_required(Role.MEMBER)
@require_POST
def delete_entry(request, pk):
    entry = get_object_or_404(LogEntry.objects.live(), pk=pk)
    if not services.can_edit(request.user, entry):
        raise PermissionDenied
    key = f"delete-entry-{entry.pk}"
    form = DeleteEntryForm(request.POST)
    if not form.is_valid():
        flash_form_error(request, key, "Say why this entry is being deleted.")
        return redirect("log-entry", pk=entry.pk)
    try:
        services.delete_entry(request.user, entry.pk, form.cleaned_data["reason"], request=request)
    except ValidationError as exc:
        flash_form_error(request, key, exc)
        return redirect("log-entry", pk=entry.pk)
    messages.success(request, f"Deleted {entry.title}. It stays in the Activity history.")
    return redirect("log")


@role_required(Role.MEMBER)
@require_POST
def delete_photo(request, pk, photo_pk):
    entry = get_object_or_404(LogEntry.objects.live(), pk=pk)
    if not services.can_edit(request.user, entry):
        raise PermissionDenied
    photo = get_object_or_404(LogImage.objects.live(), pk=photo_pk, entry_id=entry.pk)
    try:
        services.delete_image(
            request.user, entry.pk, photo.pk, request.POST.get("reason", ""), request=request
        )
    except ValidationError as exc:
        flash_form_error(request, f"log-photo-{photo.pk}-del", exc)
    else:
        messages.success(request, "Deleted the photo.")
    return redirect("log-entry", pk=entry.pk)


# --- Test analysis ---------------------------------------------------------------------------


@role_required(Role.VIEWER)
@require_GET
def analysis(request):
    stats = services.capability_stats()
    rules = services.get_rules()
    tried = [s for s in stats if s.tried]
    attempts = sum(s.attempts for s in stats)
    successes = sum(s.successes for s in stats)
    most = max((s.attempts for s in stats), default=0)
    stats = [replace(s, scale=round(100 * s.attempts / most) if most else 0) for s in stats]
    types = MeasurementType.objects.order_by("retired_at", "order", "label")
    verified = sum(1 for s in stats if s.verified)
    return render(
        request,
        "logbook/analysis.html",
        {
            "page_title": "Test analysis",
            "lead": "What the test entries of the log say about each capability.",
            "stats": stats,
            "rules": rules,
            "types": types,
            "tests": LogEntry.objects.live().filter(type=EntryType.TEST).count(),
            "attempts": attempts,
            "rate": round(100 * successes / attempts) if attempts else None,
            "last_ok": sum(1 for s in tried if s.last_result == "success"),
            "verified": verified,
            "capability_total": len(stats),
            "is_admin": request.user.has_role(Role.ADMIN),
            "sheet_counts": [
                ("Test entries", LogEntry.objects.live().filter(type=EntryType.TEST).count()),
                ("Verified", f"{verified} of {len(stats)}"),
            ],
        },
    )


@role_required(Role.VIEWER)
@require_GET
def results_csv(request):
    body = services.results_csv()
    response = HttpResponse(body, content_type="text/csv; charset=utf-8")
    name = f"test-results-{timezone.localdate():%Y-%m-%d}.csv"
    response["Content-Disposition"] = f'attachment; filename="{name}"'
    return response


def _admin_post(request, key, form, action):
    """Run `action(form.cleaned_data)` for a valid form, else carry the error to its form."""
    if not form.is_valid():
        flash_form_error(request, key, form)
        return redirect(f"{reverse('analysis')}#{key}")
    try:
        action(form.cleaned_data)
    except ValidationError as exc:
        flash_form_error(request, key, exc)
    return redirect(f"{reverse('analysis')}#{key}")


@role_required(Role.ADMIN)
@require_POST
def change_rule(request):
    form = RuleForm(request.POST)
    return _admin_post(
        request,
        "rule",
        form,
        lambda d: services.set_verified_streak(
            request.user, d["streak"], d["reason"], request=request
        ),
    )


@role_required(Role.ADMIN)
@require_POST
def add_type(request):
    form = TypeForm(request.POST)
    return _admin_post(
        request,
        "type-add",
        form,
        lambda d: services.add_measurement_type(
            request.user, d["code"], d["label"], d["unit"], d["order"], request=request
        ),
    )


@role_required(Role.ADMIN)
@require_POST
def edit_type(request, pk):
    kind = get_object_or_404(MeasurementType, pk=pk)
    form = TypeForm(request.POST, adding=False)
    return _admin_post(
        request,
        f"type-{kind.pk}",
        form,
        lambda d: services.edit_measurement_type(
            request.user, kind.pk, d["label"], d["unit"], d["order"], request=request
        ),
    )


def _retire(request, pk, fn):
    kind = get_object_or_404(MeasurementType, pk=pk)
    try:
        fn(request.user, kind.pk, request=request)
    except ValidationError as exc:
        flash_form_error(request, f"type-{kind.pk}", exc)
    return redirect(f"{reverse('analysis')}#type-{kind.pk}")


@role_required(Role.ADMIN)
@require_POST
def retire_type(request, pk):
    return _retire(request, pk, services.retire_measurement_type)


@role_required(Role.ADMIN)
@require_POST
def restore_type(request, pk):
    return _retire(request, pk, services.restore_measurement_type)
