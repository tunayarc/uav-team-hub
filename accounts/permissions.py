"""Role checks for views. Every view that changes data uses one (CLAUDE.md rule 5);
the services check again, so the rule holds even without HTTP."""

from functools import wraps

from django.core.exceptions import PermissionDenied

from .models import Role


def role_required(role: Role):
    """403 unless the user is signed in, approved, active and has at least `role`.

    Apply it outermost, so the role is checked before anything else (method,
    object lookup): a non-admin gets the same 403 whether or not an id exists.
    """

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            user = request.user
            if not (user.is_authenticated and user.has_role(role)):
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapper

    return decorator
