"""Rulebook versions: the list, a version, the diff of two, and what an admin does with them
(docs/plans/milestone-3b.md, "The 2027 rulebook").

Everyone reads active and archived versions and their differences. A draft is not found for
anyone but an admin, and only admins write; the services check that again.
"""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_http_methods, require_POST

from accounts.models import Role
from accounts.permissions import role_required
from core.formerrors import flash_form_error

from . import diff, services, status, versions
from .importer import rule_snapshot
from .models import Outcome, RulebookVersion, Section, VersionStatus
from .version_forms import RuleForm, VersionForm, check_forms, rule_row

DRAFT, ACTIVE = VersionStatus.DRAFT, VersionStatus.ACTIVE


def _version(request, pk) -> RulebookVersion:
    """The version as this person may see it, or 404."""
    version = RulebookVersion.objects.live().filter(pk=pk).first()
    if version is None or (version.status == DRAFT and not request.user.is_app_admin):
        raise Http404
    return version


def _spread(form, error: ValidationError) -> None:
    """Show a service's error next to the field it names, else on top of the form."""
    named = error.error_dict if hasattr(error, "error_dict") else {None: error.messages}
    for field, errors in named.items():
        for one in errors:
            form.add_error(field if field in form.fields else None, one)


# --- reading -----------------------------------------------------------------------------


@role_required(Role.VIEWER)
@require_GET
def version_list(request):
    found = RulebookVersion.objects.live().select_related("activated_by")
    if not request.user.is_app_admin:
        found = found.exclude(status=DRAFT)
    found = sorted(found, key=lambda v: (v.status != ACTIVE, v.status != DRAFT))
    return render(
        request,
        "rules/versions.html",
        {
            "page_title": "Rulebook versions",
            "lead": "Each rulebook the team has worked with, and what changed between them.",
            "versions": found,
            "active": next((v for v in found if v.status == ACTIVE), None),
            "is_admin": request.user.is_app_admin,
            "sheet": "Versions",
            "sheet_counts": [("Count", len(found))],
        },
    )


@role_required(Role.VIEWER)
@require_GET
def version_page(request, version: int):
    found = _version(request, version)
    views = status.rule_views(found, timezone.now())
    order = Outcome.values
    groups = []
    for section in Section:
        rows = [v for v in views if v.rule.section == section]
        rows.sort(key=lambda v: (order.index(v.rule.outcome), v.rule.order))
        if rows:
            groups.append({"title": section.label, "rows": rows, "outcome": True})
    return render(
        request,
        "rules/version.html",
        {
            "page_title": str(found),
            "lead": f"{found.get_status_display()} rulebook, read from {found.source_name}.",
            "version": found,
            "groups": groups,
            "active": services.active_version(),
            "is_admin": request.user.is_app_admin,
            "is_draft": found.status == DRAFT,
            "sheet": "Version",
            "sheet_counts": [
                ("Rulebook", str(found)),
                ("Rules", len(views)),
                ("Status", found.get_status_display()),
            ],
        },
    )


@role_required(Role.VIEWER)
@require_GET
def version_diff(request, old: int, new: int):
    old, new = _version(request, old), _version(request, new)
    return render(
        request,
        "rules/diff.html",
        {
            "page_title": f"{old} to {new}",
            "lead": f"What {new} says differently from {old}, rule by rule.",
            "diff": diff.compare(old, new),
            "sheet": "Differences",
            "sheet_counts": [("Before", str(old)), ("After", str(new))],
        },
    )


# --- a version ------------------------------------------------------------------------------


def _header_form(request, form, title, lead, back, button, extra=None, code=200):
    context = {"page_title": title, "lead": lead, "form": form, "back": back, "button": button}
    context["sheet"] = "Version"
    return render(request, "rules/version_form.html", {**context, **(extra or {})}, status=code)


@role_required(Role.ADMIN)
@require_http_methods(["GET", "POST"])
def version_copy(request, version: int):
    source = _version(request, version)
    if source.status == DRAFT:
        raise Http404
    form = VersionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            made = versions.copy_version(
                request.user, source.pk, form.cleaned_data, request=request
            )
        except ValidationError as error:
            _spread(form, error)
        else:
            messages.success(request, f"Made the draft {made} from {source}.")
            return redirect("rules-version", made.pk)
    return _header_form(
        request,
        form,
        f"New version from {source}",
        f"Copies every rule and check of {source} into a draft. Nothing is checked against a "
        "draft, and only admins see it.",
        source,
        "Make the draft",
        {"source": source},
        400 if form.is_bound else 200,
    )


@role_required(Role.ADMIN)
@require_http_methods(["GET", "POST"])
def version_edit(request, version: int):
    found = _version(request, version)
    if found.status != DRAFT:
        messages.error(request, f"{found} is not a draft, so it cannot change.")
        return redirect("rules-version", found.pk)
    initial = {**diff.header(found), "seen": diff.version_seen(found)}
    form = VersionForm(request.POST or None, initial=initial)
    if request.method == "POST" and form.is_valid():
        try:
            saved = versions.update_version(
                request.user,
                found.pk,
                form.cleaned_data,
                seen=form.cleaned_data["seen"],
                request=request,
            )
        except ValidationError as error:
            _spread(form, error)
        else:
            messages.success(request, f"Saved {saved}.")
            return redirect("rules-version", saved.pk)
    return _header_form(
        request,
        form,
        f"Edit {found}",
        "The draft's year, revision and PDF.",
        found,
        "Save",
        code=400 if form.is_bound else 200,
    )


@role_required(Role.ADMIN)
@require_POST
def version_discard(request, version: int):
    found = _version(request, version)
    try:
        versions.discard_version(
            request.user, found.pk, request.POST.get("reason", ""), request=request
        )
    except ValidationError as error:
        if hasattr(error, "error_dict"):
            flash_form_error(request, "discard", error)
        else:
            messages.error(request, " ".join(error.messages))
        return redirect("rules-version", found.pk)
    messages.success(request, f"Discarded the draft {found}.")
    return redirect("rules-versions")


@role_required(Role.ADMIN)
@require_http_methods(["GET", "POST"])
def version_activate(request, version: int):
    found = _version(request, version)
    if found.status == ACTIVE:  # a double click, or another admin was first
        messages.info(request, f"{found} is the active version.")
        return redirect("rules")
    errors, code = {}, 200
    if request.method == "POST":
        try:
            versions.activate(
                request.user,
                found.pk,
                request.POST.get("reason", ""),
                seen=request.POST.get("seen", ""),
                read=request.POST.get("read") == "yes",
                request=request,
            )
        except ValidationError as error:
            named = hasattr(error, "error_dict")
            errors = error.message_dict if named else {"page": error.messages}
            code = 400
            found.refresh_from_db()
            if found.status == ACTIVE or found.deleted_at is not None:
                messages.info(request, " ".join(error.messages))
                return redirect("rules" if found.status == ACTIVE else "rules-versions")
        else:
            messages.success(request, f"{found} is now the active rulebook.")
            return redirect("rules")
    plan = diff.activation(found)
    return render(
        request,
        "rules/activate.html",
        {
            "page_title": f"Activate {found}",
            "lead": "Read what changes for the team before the site is checked against it.",
            "plan": plan,
            "sheet": "Activation",
            "version": found,
            "errors": errors,
            "reason": request.POST.get("reason", ""),
            "sheet_counts": [
                ("Active now", str(plan.old) if plan.old else "None"),
                ("After", str(found)),
            ],
        },
        status=code,
    )


# --- a rule ---------------------------------------------------------------------------------


def _live_rule(version, code):
    rule = (
        version.rules.live()
        .filter(code=code)
        .prefetch_related(
            "requirements", "capabilities", "checks__measurement_type", "checks__capability"
        )
        .first()
    )
    if rule is None:
        raise Http404
    return rule


@role_required(Role.ADMIN)
@require_http_methods(["GET", "POST"])
def rule_add(request, version: int):
    found = _version(request, version)
    if found.status != DRAFT:
        messages.error(request, f"{found} is not a draft: a new rule needs a new version.")
        return redirect("rules-version", found.pk)
    form = RuleForm(request.POST or None, adding=True, correcting=False)
    checks = check_forms(request.POST or None, [], locked=False)
    if request.method == "POST" and form.is_valid() & checks.is_valid():
        try:
            rule = versions.add_rule(
                request.user, found.pk, rule_row(form, checks), request=request
            )
        except ValidationError as error:
            _spread(form, error)
        else:
            messages.success(request, f"Added {status.title_of(rule.code)}.")
            return redirect("rules-rule", found.pk, rule.code)
    return _rule_form(request, form, checks, found, None)


@role_required(Role.ADMIN)
@require_http_methods(["GET", "POST"])
def rule_edit(request, version: int, code: str):
    found = _version(request, version)
    rule = _live_rule(found, code)
    if found.status not in (DRAFT, ACTIVE):
        messages.error(request, f"{found} is archived: its rules cannot change.")
        return redirect("rules-rule", found.pk, code)
    correcting = found.status == ACTIVE
    now = rule_snapshot(rule)
    # A failed form keeps the fingerprint it came with: a stale one stays refused until the
    # page is opened again, so a second click cannot overwrite what the other admin saved.
    form = RuleForm(
        request.POST or None,
        initial={**now, "seen": diff.rule_seen(found, now)},
        adding=False,
        correcting=correcting,
    )
    checks = check_forms(request.POST or None, now["checks"], locked=correcting)
    if request.method == "POST" and form.is_valid() & checks.is_valid():
        try:
            changed = versions.save_rule(
                request.user,
                found.pk,
                code,
                rule_row(form, checks),
                seen=form.cleaned_data["seen"],
                reason=form.cleaned_data.get("reason", ""),
                request=request,
            )
        except ValidationError as error:
            _spread(form, error)
        else:
            title = status.title_of(code)
            if not changed:
                messages.info(request, f"Nothing changed in {title}.")
            else:
                verb = "Corrected" if correcting else "Saved"
                messages.success(request, f"{verb} {title}.")
            return redirect("rules-rule", found.pk, code)
    return _rule_form(request, form, checks, found, rule)


def _rule_form(request, form, checks, version, rule):
    title = status.title_of(rule.code) if rule else ""
    correcting = version.status == ACTIVE
    if rule is None:
        heading, lead = "Add a rule", f"To the draft {version}."
    elif correcting:
        heading = f"Correct {title}"
        lead = (
            f"{version} is the active rulebook. The correction counts at once, and everyone "
            "sees it on the rule's page."
        )
    else:
        heading, lead = f"Edit {title}", f"In the draft {version}."
    return render(
        request,
        "rules/rule_form.html",
        {
            "page_title": heading,
            "lead": lead,
            "form": form,
            "checks": checks,
            "version": version,
            "rule": rule,
            "correcting": correcting,
            "sheet": "Rule",
            "sheet_counts": [("Rulebook", str(version))],
        },
        status=400 if form.is_bound else 200,
    )


@role_required(Role.ADMIN)
@require_POST
def rule_remove(request, version: int, code: str):
    found = _version(request, version)
    _live_rule(found, code)
    try:
        versions.remove_rule(
            request.user,
            found.pk,
            code,
            request.POST.get("reason", ""),
            seen=request.POST.get("seen", ""),
            request=request,
        )
    except ValidationError as error:
        if hasattr(error, "error_dict"):
            flash_form_error(request, "remove", error)
        else:
            messages.error(request, " ".join(error.messages))
        return redirect("rules-rule", found.pk, code)
    messages.success(request, f"Removed {status.title_of(code)} from {found}.")
    return redirect("rules-version", found.pk)
