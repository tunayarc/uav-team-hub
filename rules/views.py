"""The Rules page and the rule page (SPEC §10b; docs/plans/milestone-3b.md, "Pages").

Everyone signed in reads them; members confirm; only admins close an alert as "Record
corrected". Every rule is looked up through its version in the address, and a draft is
not found for anyone but an admin.
"""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from accounts.models import Role
from accounts.permissions import role_required
from audit.actions import Action
from audit.models import AuditEvent
from audit.timeline import timeline
from core.dates import short_date
from core.formerrors import flash_form_error
from core.text import fold
from logbook.models import EntryType

from . import confirmations, diff, services, status
from .forms import RuleFilterForm
from .importer import rule_snapshot
from .models import Alert, CheckType, Confirmation, Outcome, Rule, Section, VersionStatus

HISTORY_PAGE = 20

# R4: what only the report and video guides say. Listed without status or alert (D69).
GUIDE_ONLY = [
    ("At most 15 % of the design changes after the report.", "Video guide, p. 9"),
    ("The video shows the mechanism that competes.", "Video guide, p. 6"),
    ("The video shows two laps of the figure-eight.", "Video guide, p. 4"),
]


def _worst_first(views):
    """By outcome, the automatic ones first, then in the rulebook's order."""
    order = list(Outcome.values)
    return sorted(views, key=lambda v: (order.index(v.rule.outcome), not v.checks, v.rule.order))


def _groups(views) -> list[dict]:
    """Elimination risks first; what needs no reading now stays closed."""
    broken = [v for v in views if v.status == status.BROKEN]
    unconfirmed = [v for v in views if v.status == status.UNCONFIRMED]
    rest = [v for v in views if v not in broken and v not in unconfirmed]
    compliant = [v for v in rest if v.status == status.COMPLIANT]
    unchecked = [v for v in rest if v.status == status.NOT_CHECKED]
    groups = []
    if broken:
        groups.append(
            {"key": "broken", "title": "Broken", "rows": _worst_first(broken), "outcome": True}
        )
    if unconfirmed:
        groups.append(
            {
                "key": "unconfirmed",
                "title": "Not confirmed fixed",
                "rows": _worst_first(unconfirmed),
                "outcome": True,
            }
        )
    for outcome in status.SERIOUS:
        rows = _worst_first(v for v in unchecked if v.rule.outcome == outcome)
        if rows:
            groups.append(
                {
                    "key": outcome.value,
                    "title": f"{outcome.label}, not checked",
                    "tr": status.OUTCOME_TR[outcome],
                    "rows": rows,
                    "sections": _by_section(rows),
                }
            )
    for outcome in Outcome:
        rows = _worst_first(v for v in unchecked if v.rule.outcome == outcome)
        if rows and outcome not in status.SERIOUS:
            groups.append(
                {
                    "key": outcome.value,
                    "title": outcome.label,
                    "tr": status.OUTCOME_TR[outcome],
                    "rows": rows,
                    "closed": True,
                }
            )
    if compliant:
        groups.append(
            {
                "key": "compliant",
                "title": "Compliant",
                "rows": _worst_first(compliant),
                "outcome": True,
                "closed": True,
            }
        )
    return groups


def _by_section(rows) -> list[dict]:
    """One line per section, in the rulebook's order, so that the open groups stay short."""
    found = ((one.label, [v for v in rows if v.rule.section == one]) for one in Section)
    return [{"title": title, "rows": part} for title, part in found if part]


@role_required(Role.VIEWER)
@require_GET
def rules_list(request):
    form = RuleFilterForm(request.GET)
    filters = form.filters()
    version = services.active_version()
    context = {
        "page_title": "Rules",
        "lead": "What the rulebook asks of us, and whether our data shows we meet it.",
        "version": version,
    }
    if version is None:
        return render(request, "rules/list.html", context)
    views = status.rule_views(version, timezone.now())
    counts = {key: sum(1 for v in views if v.status == key) for key, _ in status.STATUS_CHOICES}
    if filters:
        words = fold(filters.get("q", "")).split()
        found = [
            v
            for v in views
            if filters.get("status", v.status) == v.status
            and filters.get("outcome", v.rule.outcome) == v.rule.outcome
            and filters.get("section", v.rule.section) == v.rule.section
            and v.matches(words)
        ]
        groups = [{"key": "found", "title": "Found", "rows": _worst_first(found), "outcome": True}]
        shown = len(found)
    else:
        groups, shown = _groups(views), len(views)
    context |= {
        "form": form,
        "active_filters": len(filters),
        "groups": groups if shown else [],
        "shown": shown,
        "counts": counts,
        "guide_only": GUIDE_ONLY,
        "sheet_counts": [("Rulebook", str(version)), ("Rules", len(views))],
    }
    return render(request, "rules/list.html", context)


# --- one rule -------------------------------------------------------------------------------


def _view_of(request, version_pk, code):
    """The rule as this person may see it, or 404."""
    rule = (
        Rule.objects.live()
        .filter(version_id=version_pk, code=code, version__deleted_at__isnull=True)
        .select_related("version")
        .first()
    )
    if rule is None:
        raise Http404
    if rule.version.status == VersionStatus.DRAFT and not request.user.is_app_admin:
        raise Http404
    return status.rule_views(rule.version, timezone.now(), pk=rule.pk)[0]


def _history(request, view):
    """What happened to this rule: its confirmations, and its checks' alerts."""
    alerts = Alert.objects.filter(check_row__rule=view.rule).values_list("pk", flat=True)
    events = AuditEvent.objects.select_related("actor").filter(
        Q(target_type="rules.rule", target_id=str(view.rule.pk))
        | Q(target_type="rules.alert", target_id__in=[str(pk) for pk in alerts])
    )
    return Paginator(events, HISTORY_PAGE).get_page(request.GET.get("page"))


def _corrections(rule) -> list[dict]:
    """What an admin put right while the version was active, newest first. Only such an edit
    has a reason (D77)."""
    events = AuditEvent.objects.select_related("actor").filter(
        action=Action.RULE_UPDATE, target_type="rules.rule", target_id=str(rule.pk)
    )
    events = list(events.exclude(reason=""))
    types = diff.type_labels() if events else {}
    return [{"event": one, "changes": diff.changes(one.before, one.after, types)} for one in events]


def _confirmed_before(rule) -> dict | None:
    """The last confirmation of the same rule under another version. It does not count."""
    last = (
        Confirmation.objects.filter(rule__code=rule.code, withdrawn_at__isnull=True)
        .exclude(rule__version=rule.version_id)
        .select_related("rule__version", "confirmed_by")
        .first()
    )
    if last is None:
        return None
    return {
        "version": last.rule.version,
        "by": last.confirmed_by.full_name,
        "on": short_date(timezone.localdate(last.confirmed_at)),
        "same": last.rule.quote_tr == rule.quote_tr,
    }


@role_required(Role.VIEWER)
@require_GET
def rule_page(request, version: int, code: str):
    view = _view_of(request, version, code)
    rule = view.rule
    active = rule.version.status == VersionStatus.ACTIVE
    draft = rule.version.status == VersionStatus.DRAFT
    page = _history(request, view)
    earlier = Confirmation.objects.filter(rule=rule).select_related("confirmed_by", "withdrawn_by")
    if view.confirmation:
        earlier = earlier.exclude(pk=view.confirmation.pk)
    return render(
        request,
        "rules/rule.html",
        {
            "page_title": view.title,
            "lead": rule.summary_en,
            "sheet": "Rule",
            "sheet_counts": [("Rulebook", str(rule.version)), ("Page", view.page_label)],
            "view": view,
            "rule": rule,
            "active": active,
            "inferred_from": status.pages_of(rule)[-1] if rule.outcome_inferred else "",
            "checks": [
                {
                    "v": one,
                    "sources": status.sources(
                        one.evidence, masses=one.check.type == CheckType.MASS_MAX
                    ),
                    "test": _test_for(one),
                }
                for one in view.checks
            ],
            "earlier": list(earlier),
            "confirmed_ago": _ago(view.confirmation.confirmed_at) if view.confirmation else "",
            "requirements": list(rule.requirements.live()),
            "capabilities": list(rule.capabilities.all()),
            "can_confirm": active and not view.checks and request.user.has_role(Role.MEMBER),
            "can_close": active and request.user.is_app_admin,
            "draft": draft,
            "can_edit": (active or draft) and request.user.is_app_admin,
            "seen": diff.rule_seen(rule.version, rule_snapshot(rule)) if draft else "",
            "corrections": _corrections(rule),
            "before": _confirmed_before(rule)
            if active and not view.checks and view.confirmation is None
            else None,
            "privacy": confirmations.PRIVACY,
            "page": page,
            "days": timeline(page.object_list, request.user),
            "can_see_ip": request.user.is_app_admin,
            "pager_base": request.path,
        },
    )


def _ago(moment) -> str:
    """How old a confirmation is, in local days."""
    days = (timezone.localdate() - timezone.localdate(moment)).days
    return "today" if days == 0 else "yesterday" if days == 1 else f"{days} days ago"


def _test_for(one) -> str:
    """The New entry address that records what an unchecked or failed check needs."""
    if one.check.capability_id:
        return f"?type={EntryType.TEST}&capability={one.check.capability.key}"
    if one.check.measurement_type_id:
        return f"?type={EntryType.TEST}"
    return ""


def _back(view, anchor: str = ""):
    response = redirect("rules-rule", view.rule.version_id, view.rule.code)
    if anchor:
        response["Location"] += f"#{anchor}"
    return response


def _failed(request, view, key: str, anchor: str, still_there: bool, exc: ValidationError):
    """Show the error in its form, or in the banner when the page no longer has that form."""
    if still_there:
        flash_form_error(request, key, exc)
        return _back(view, anchor)
    messages.error(request, " ".join(exc.messages))
    return _back(view)


@role_required(Role.MEMBER)
@require_POST
def confirm(request, version: int, code: str):
    view = _view_of(request, version, code)
    try:
        confirmations.confirm(
            request.user, view.rule.pk, request.POST.get("note", ""), request=request
        )
    except ValidationError as exc:
        after = _view_of(request, version, code)
        open_form = not after.checks and after.confirmation is None
        open_form = open_form and after.rule.version.status == VersionStatus.ACTIVE
        return _failed(request, view, f"confirm-{view.rule.pk}", "confirm", open_form, exc)
    messages.success(request, f"Confirmed {view.title}.")
    return _back(view, "confirm")


@role_required(Role.MEMBER)
@require_POST
def withdraw(request, version: int, code: str, confirmation: int):
    view = _view_of(request, version, code)
    if not Confirmation.objects.filter(pk=confirmation, rule=view.rule).exists():
        raise Http404
    try:
        confirmations.withdraw(
            request.user,
            view.rule.pk,
            confirmation,
            request.POST.get("reason", ""),
            request=request,
        )
    except ValidationError as exc:
        current = _view_of(request, version, code).confirmation
        there = current is not None and current.pk == confirmation
        return _failed(request, view, f"withdraw-{confirmation}", "confirm", there, exc)
    messages.success(request, f"Withdrew the confirmation of {view.title}.")
    return _back(view, "confirm")


@role_required(Role.ADMIN)
@require_POST
def correct(request, version: int, code: str, alert: int):
    view = _view_of(request, version, code)
    if not Alert.objects.filter(pk=alert, check_row__rule=view.rule).exists():
        raise Http404
    try:
        services.close_as_corrected(
            request.user, alert, request.POST.get("reason", ""), request=request
        )
    except ValidationError as exc:
        after = _view_of(request, version, code)
        there = any(one.can_correct and one.alert.pk == alert for one in after.checks)
        return _failed(request, view, f"correct-{alert}", f"alert-{alert}", there, exc)
    messages.success(request, "Closed the alert as “Record corrected”.")
    return _back(view)
