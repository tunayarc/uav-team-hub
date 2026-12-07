from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_not_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from audit.models import AuditEvent
from audit.timeline import timeline
from core.formerrors import flash_form_error

from . import services
from .forms import ApproveForm, ReasonForm, RoleChangeForm, SubteamForm
from .models import Role
from .permissions import role_required


@login_not_required
def awaiting_approval(request):
    """Shown after sign-in to accounts an admin has not approved yet. Static text only."""
    return render(request, "accounts/awaiting_approval.html", {"page_title": "Awaiting approval"})


def email_management_disabled(request):
    """Email changes are off in Milestone 2 (D19); replaces allauth's email page."""
    raise Http404


@role_required(Role.VIEWER)
def person(request, user_id):
    """One person: credit, role and state, and their history (changes by them and to them)."""
    User = get_user_model()
    member = get_object_or_404(User.objects.select_related("approved_by"), pk=user_id)
    events = AuditEvent.objects.select_related("actor").filter(
        Q(actor=member) | Q(target_type=User._meta.label_lower, target_id=str(member.pk))
    )
    page = Paginator(events, 50).get_page(request.GET.get("page"))
    return render(
        request,
        "accounts/person.html",
        {
            "page_title": member.full_name,
            "member": member,
            "page": page,
            "days": timeline(page.object_list, request.user),
            "can_see_ip": request.user.is_app_admin,
            "pager_base": request.path,
            "sheet": "Person",
            "sheet_counts": [("Events", page.paginator.count)],
        },
    )


@role_required(Role.VIEWER)
def team(request):
    """The roster for everyone; admins also see pending and deactivated accounts and
    the controls to manage them (D34). The write views below stay admin-only."""
    users = list(get_user_model().objects.select_related("approved_by"))
    active = [u for u in users if u.is_active and u.is_approved]
    groups = [("active", "Active", active)]
    if request.user.is_app_admin:
        groups = [
            ("pending", "Awaiting approval", [u for u in users if u.is_pending]),
            *groups,
            ("deactivated", "Deactivated", [u for u in users if not u.is_active]),
        ]
    pending_count = sum(1 for u in users if u.is_pending)
    return render(
        request,
        "accounts/team.html",
        {
            "page_title": "Team",
            "groups": groups,
            "can_manage": request.user.is_app_admin,
            "sheet_counts": [
                ("People", len(active)),
                *([("Pending", pending_count)] if request.user.is_app_admin else []),
                ("Subteams", len({u.subteam for u in active if u.subteam})),
            ],
            "approve_form": ApproveForm(),
            "role_form": RoleChangeForm(),
            "reason_form": ReasonForm(),
            "subteam_form": SubteamForm(),
        },
    )


def _run(request, form, action, success: str, *, user_id, form_name):
    """Validate `form`, call the service, report the outcome, go back to the person's card.

    A failure is shown inside the form that failed (`user-<id>.<form_name>`, D55)."""
    key = f"user-{user_id}.{form_name}"
    back = f"{reverse('team')}#user-{user_id}"
    if not form.is_valid():
        flash_form_error(request, key, form)
        return redirect(back)
    try:
        target = action(form.cleaned_data)
    except ValidationError as exc:
        flash_form_error(request, key, exc)
        return redirect(back)
    messages.success(request, success.format(user=target))
    return redirect(f"{reverse('team')}#user-{target.pk}")


@role_required(Role.ADMIN)
@require_POST
def approve(request, user_id):
    return _run(
        request,
        ApproveForm(request.POST),
        lambda data: services.approve_user(
            request.user,
            user_id,
            data["role"],
            # Only a form that shows the subteam may change it.
            subteam=data["subteam"] if "subteam" in request.POST else None,
            request=request,
        ),
        "Approved {user}.",
        user_id=user_id,
        form_name="approve",
    )


@role_required(Role.ADMIN)
@require_POST
def change_role(request, user_id):
    return _run(
        request,
        RoleChangeForm(request.POST),
        lambda data: services.change_role(
            request.user, user_id, data["role"], data["reason"], request=request
        ),
        "Changed the role of {user}.",
        user_id=user_id,
        form_name="role",
    )


@role_required(Role.ADMIN)
@require_POST
def change_subteam(request, user_id):
    return _run(
        request,
        SubteamForm(request.POST),
        lambda data: services.set_subteam(request.user, user_id, data["subteam"], request=request),
        "Changed the subteam of {user}.",
        user_id=user_id,
        form_name="subteam",
    )


@role_required(Role.ADMIN)
@require_POST
def deactivate(request, user_id):
    return _run(
        request,
        ReasonForm(request.POST),
        lambda data: services.deactivate_user(
            request.user, user_id, data["reason"], request=request
        ),
        "Deactivated {user}.",
        user_id=user_id,
        form_name="deactivate",
    )


@role_required(Role.ADMIN)
@require_POST
def reactivate(request, user_id):
    return _run(
        request,
        ReasonForm(request.POST),
        lambda data: services.reactivate_user(
            request.user, user_id, data["reason"], request=request
        ),
        "Reactivated {user}.",
        user_id=user_id,
        form_name="reactivate",
    )


@role_required(Role.VIEWER)
@require_POST
def set_theme(request):
    """Save the light/dark choice on the account, then go back to the page it came from."""
    try:
        services.set_theme(request.user, request.POST.get("theme", ""))
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    target = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(
        target, allowed_hosts={request.get_host()}, require_https=request.is_secure()
    ):
        target = "architecture"
    return redirect(target)
