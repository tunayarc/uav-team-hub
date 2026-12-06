"""Account changes. Each one checks who may do it, locks the target row,
changes it and writes its audit event in a single transaction (CLAUDE.md
rules 3, 5, 10). Views only translate HTTP to these calls.

Errors: PermissionDenied when the actor may not do this at all;
ValidationError when the request is not valid for the target's current state.
"""

from django.conf import settings
from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.utils import timezone

from audit.actions import Action
from audit.services import record

from .models import Role
from .validation import clean_person_name, validate_team_email

# The user fields an audit snapshot may contain. Never the password hash,
# tokens or session data: audit rows can never be removed.
SNAPSHOT_FIELDS = (
    "email",
    "first_name",
    "last_name",
    "department",
    "subteam",
    "role",
    "is_active",
    "approved_at",
    "approved_by_id",
    "is_superuser",
)


def snapshot(user) -> dict:
    return {field: getattr(user, field) for field in SNAPSHOT_FIELDS}


def _require_admin(actor) -> None:
    if not (actor is not None and actor.is_authenticated and actor.is_app_admin):
        raise PermissionDenied("Only admins can manage accounts.")


def _locked_target(actor, user_id, *, protect_superuser=True):
    User = get_user_model()
    try:
        target = User.objects.select_for_update().get(pk=user_id)
    except User.DoesNotExist:
        raise ValidationError("No such user.") from None
    if protect_superuser and target.is_superuser and not actor.is_superuser:
        raise PermissionDenied("Only a superuser can change a superuser's account.")
    return target


def _require_not_self(actor, target, what: str) -> None:
    if target.pk == actor.pk:
        raise ValidationError(f"You cannot {what} your own account. Ask another admin.")


def _require_another_admin_remains(target) -> None:
    """Refuse a change that would leave no active, approved admin."""
    User = get_user_model()
    others = (
        User.objects.select_for_update()
        .filter(role=Role.ADMIN, is_active=True, approved_at__isnull=False)
        .exclude(pk=target.pk)
    )
    if not others.exists():
        raise ValidationError("At least one active admin must remain.")


def _validate_role(role: str) -> Role:
    try:
        return Role(role)
    except ValueError:
        raise ValidationError({"role": "Unknown role."}) from None


def _require_reason(reason: str) -> str:
    reason = (reason or "").strip()
    if not reason:
        raise ValidationError({"reason": "A reason is required for this change."})
    return reason


@transaction.atomic
def approve_user(actor, user_id, role, *, subteam=None, request=None):
    """Approve a pending account and give it its role, and optionally its subteam.

    The subteam is set through set_subteam, so it is its own audit event (the
    timeline shows the two as one approval); None leaves the subteam as it is.
    """
    _require_admin(actor)
    role = _validate_role(role)
    target = _locked_target(actor, user_id)
    if target.approved_at is not None:
        raise ValidationError("This account is already approved.")
    if not target.is_active:
        raise ValidationError("This account is deactivated. Reactivate it first.")
    before = snapshot(target)
    target.approved_at = timezone.now()
    target.approved_by = actor
    target.role = role
    target.save(update_fields=["approved_at", "approved_by", "role"])
    record(
        actor=actor,
        action=Action.USER_APPROVE,
        target=target,
        before=before,
        after=snapshot(target),
        request=request,
    )
    if subteam is not None and subteam != target.subteam:
        target = set_subteam(actor, target.pk, subteam, request=request)
    return target


@transaction.atomic
def change_role(actor, user_id, new_role, reason, *, request=None):
    _require_admin(actor)
    new_role = _validate_role(new_role)
    reason = _require_reason(reason)
    target = _locked_target(actor, user_id)
    _require_not_self(actor, target, "change the role of")
    if target.approved_at is None:
        raise ValidationError("Approve this account first; the role is chosen on approval.")
    if target.role == new_role:
        raise ValidationError("The account already has this role.")
    if target.is_superuser and new_role != Role.ADMIN:
        raise ValidationError("A superuser always has the admin role.")
    if target.role == Role.ADMIN:
        _require_another_admin_remains(target)
    before = snapshot(target)
    target.role = new_role
    target.save(update_fields=["role"])
    record(
        actor=actor,
        action=Action.USER_ROLE_CHANGE,
        target=target,
        before=before,
        after=snapshot(target),
        reason=reason,
        request=request,
    )
    return target


@transaction.atomic
def deactivate_user(actor, user_id, reason, *, request=None):
    """Stop an account from signing in (pending or approved). History stays."""
    _require_admin(actor)
    reason = _require_reason(reason)
    target = _locked_target(actor, user_id)
    _require_not_self(actor, target, "deactivate")
    if not target.is_active:
        raise ValidationError("This account is already deactivated.")
    if target.role == Role.ADMIN and target.approved_at is not None:
        _require_another_admin_remains(target)
    before = snapshot(target)
    target.is_active = False
    target.save(update_fields=["is_active"])
    record(
        actor=actor,
        action=Action.USER_DEACTIVATE,
        target=target,
        before=before,
        after=snapshot(target),
        reason=reason,
        request=request,
    )
    return target


@transaction.atomic
def reactivate_user(actor, user_id, reason, *, request=None):
    _require_admin(actor)
    reason = _require_reason(reason)
    target = _locked_target(actor, user_id)
    if target.is_active:
        raise ValidationError("This account is already active.")
    before = snapshot(target)
    target.is_active = True
    target.save(update_fields=["is_active"])
    record(
        actor=actor,
        action=Action.USER_REACTIVATE,
        target=target,
        before=before,
        after=snapshot(target),
        reason=reason,
        request=request,
    )
    return target


@transaction.atomic
def set_subteam(actor, user_id, subteam, *, request=None):
    """Set or clear (empty string) a user's subteam. Admins only; no reason needed.

    Not an access change, so admins may set it for anyone, superusers and themselves included.
    """
    _require_admin(actor)
    subteam = subteam or ""
    if subteam and subteam not in dict(settings.TEAM_SUBTEAMS):
        raise ValidationError({"subteam": "Unknown subteam."})
    target = _locked_target(actor, user_id, protect_superuser=False)
    if target.subteam == subteam:
        raise ValidationError("The account already has this subteam.")
    before = snapshot(target)
    target.subteam = subteam
    target.save(update_fields=["subteam"])
    record(
        actor=actor,
        action=Action.USER_SUBTEAM_CHANGE,
        target=target,
        before=before,
        after=snapshot(target),
        request=request,
    )
    return target


@transaction.atomic
def create_superuser(
    *, email, password, first_name="", last_name="", department="", **extra_fields
):
    """The first admin(s), from `createsuperuser`: approved, role admin, email verified.

    Only @metu.edu.tr addresses, like password sign-up, so the first admin can
    sign in before Google is configured. Audited with the system as actor (D7).
    """
    from allauth.account.models import EmailAddress

    User = get_user_model()
    email = validate_team_email(email)
    first_name = clean_person_name(first_name)
    last_name = clean_person_name(last_name)
    if department not in dict(settings.TEAM_DEPARTMENTS):
        raise ValidationError({"department": "Choose a department from the list."})
    for field in ("role", "is_staff", "is_superuser", "approved_at", "approved_by"):
        if field in extra_fields:
            raise ValueError(f"create_superuser sets {field} itself.")
    if password:
        password_validation.validate_password(
            password,
            User(email=email, first_name=first_name, last_name=last_name, department=department),
        )
    user = User.objects.create_user(
        email,
        password,
        first_name=first_name,
        last_name=last_name,
        department=department,
        role=Role.ADMIN,
        is_staff=True,
        is_superuser=True,
        approved_at=timezone.now(),
        **extra_fields,
    )
    # Typed in by whoever runs the server, so the address counts as verified.
    EmailAddress.objects.create(user=user, email=user.email, verified=True, primary=True)
    record(
        actor=None,
        action=Action.USER_CREATE_SUPERUSER,
        target=user,
        after=snapshot(user),
    )
    return user


@transaction.atomic
def promote_to_superuser(email, *, reason, actor=None):
    """Make an existing account a superuser admin, from the command line (promote_admin).

    Approves the account if it is pending, sets role admin, Django admin
    access and superuser, and marks its email verified. One audit event,
    with the system as actor unless an existing superuser is named.
    Like createsuperuser, only @metu.edu.tr accounts (D23).
    """
    from allauth.account.models import EmailAddress

    User = get_user_model()
    reason = _require_reason(reason)
    if actor is not None and not (actor.is_superuser and actor.has_role(Role.ADMIN)):
        raise PermissionDenied("Only an active superuser can be named as the actor.")
    email = validate_team_email(email)
    try:
        target = User.objects.select_for_update().get(email=email)
    except User.DoesNotExist:
        raise ValidationError(f"No account with the email {email}.") from None
    if not target.is_active:
        raise ValidationError("This account is deactivated. Reactivate it first.")
    address = EmailAddress.objects.filter(user=target, email=target.email).first()
    already_verified = bool(address and address.verified)
    if target.is_superuser and target.is_approved and target.is_staff and already_verified:
        raise ValidationError("This account is already a superuser admin.")

    before = {**snapshot(target), "email_verified": already_verified}
    if target.approved_at is None:
        target.approved_at = timezone.now()
        target.approved_by = actor
    target.role = Role.ADMIN
    target.is_staff = True
    target.is_superuser = True
    target.save(update_fields=["approved_at", "approved_by", "role", "is_staff", "is_superuser"])
    if address is None:
        EmailAddress.objects.create(user=target, email=target.email, verified=True, primary=True)
    elif not address.verified:
        address.verified = True
        address.save(update_fields=["verified"])
    record(
        actor=actor,
        action=Action.USER_PROMOTE_SUPERUSER,
        target=target,
        before=before,
        after={**snapshot(target), "email_verified": True},
        reason=reason,
    )
    return target


def set_theme(user, theme: str) -> None:
    """Save the user's light/dark preference.

    A personal display setting that changes nothing anyone else sees, so it writes
    no audit event: the one exception to CLAUDE.md rule 3 (D31).
    """
    from .models import Theme

    if theme not in Theme.values:
        raise ValidationError("Choose Device, Light or Dark.")
    if not (user is not None and user.is_authenticated):
        raise PermissionDenied("Sign in to save a display preference.")
    get_user_model().objects.filter(pk=user.pk).update(theme=theme)
    user.theme = theme
