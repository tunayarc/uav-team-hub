from django.utils import timezone
from django.utils.functional import SimpleLazyObject

from .models import Deadline
from .timeline import build


def timeline(request):
    """The phase bar and countdowns, for signed-in pages only (one query, when used)."""
    user = getattr(request, "user", None)
    if not (user and user.is_authenticated):
        return {}
    return {
        "timeline": SimpleLazyObject(
            lambda: build(list(Deadline.objects.live()), timezone.localdate())
        )
    }
