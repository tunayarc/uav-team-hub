from django.utils.functional import SimpleLazyObject

from accounts.models import Role

from .banner import load


def rule_status(request):
    """The banner and status light, for approved users only (two queries, when used)."""
    user = getattr(request, "user", None)
    if not (user and user.is_authenticated and user.has_role(Role.VIEWER)):
        return {}
    return {"rule_status": SimpleLazyObject(load)}
