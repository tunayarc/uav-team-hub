from .navigation import nav_for


def navigation(request):
    match = getattr(request, "resolver_match", None)
    return {"nav_items": nav_for(match.url_name if match else None)}
