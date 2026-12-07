from django.conf import settings
from django.utils import timezone

from accounts.models import Role

from .formerrors import split_messages
from .navigation import nav_for


def form_messages(request):
    """The banner's messages, and the form errors for the forms they belong to (D55)."""
    page, forms = split_messages(request)
    return {"page_messages": page, "form_errors": forms}


def navigation(request):
    """Main navigation, for signed-in users only (the sign-in pages show none), plus
    what every page header needs: the project name and today's date (Istanbul)."""
    context = {"project_name": settings.TEAM_PROJECT_NAME, "today": timezone.localdate()}
    user = getattr(request, "user", None)
    if not (user and user.is_authenticated):
        return {**context, "nav_items": []}
    match = getattr(request, "resolver_match", None)
    return {
        **context,
        "nav_items": nav_for(match.url_name if match else None),
        "can_add_entry": user.has_role(Role.MEMBER),
    }
