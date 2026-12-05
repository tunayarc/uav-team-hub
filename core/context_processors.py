from .navigation import nav_for


def navigation(request):
    """Main navigation, for signed-in users only (the sign-in pages show none)."""
    user = getattr(request, "user", None)
    if not (user and user.is_authenticated):
        return {"nav_items": []}
    match = getattr(request, "resolver_match", None)
    return {"nav_items": nav_for(match.url_name if match else None)}
