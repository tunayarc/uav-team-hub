from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_not_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from audit.models import AuditEvent
from audit.presentation import event_rows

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
            "rows": event_rows(page.object_list, request.user),
        },
    )


@role_required(Role.ADMIN)
def team(request):
    users = list(get_user_model().objects.select_related("approved_by"))
    groups = [
        ("pending", "Awaiting approval", [u for u in users if u.is_pending]),
        ("active", "Active", [u for u in users if u.is_active and u.is_approved]),
        ("deactivated", "Deactivated", [u for u in users if not u.is_active]),
    ]
    return render(
        request,
        "accounts/team.html",
        {
            "page_title": "Team",
            "groups": groups,
            "approve_form": ApproveForm(),
            "role_form": RoleChangeForm(),
            "reason_form": ReasonForm(),
            "subteam_form": SubteamForm(),
        },
    )


def _run(request, form, action, success: str):
    """Validate `form`, call the service, report the outcome, go back to the Team page."""
    if not form.is_valid():
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
        return redirect("team")
    try:
        target = action(form.cleaned_data)
    except ValidationError as exc:
        for error in exc.messages:
            messages.error(request, error)
    else:
        messages.success(request, success.format(user=target))
    return redirect("team")


@role_required(Role.ADMIN)
@require_POST
def approve(request, user_id):
    return _run(
        request,
        ApproveForm(request.POST),
        lambda data: services.approve_user(request.user, user_id, data["role"], request=request),
        "Approved {user}.",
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
    )


@role_required(Role.ADMIN)
@require_POST
def change_subteam(request, user_id):
    return _run(
        request,
        SubteamForm(request.POST),
        lambda data: services.set_subteam(request.user, user_id, data["subteam"], request=request),
        "Changed the subteam of {user}.",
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
    )
