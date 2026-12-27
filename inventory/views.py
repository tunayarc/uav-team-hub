"""Inventory pages and downloads (SPEC §8)."""

from django.http import Http404
from django.views.decorators.http import require_safe

from accounts.models import Role
from accounts.permissions import role_required
from core.media import document_response

from .media import live_document


@role_required(Role.VIEWER)
@require_safe
def document(request, pk: int):
    found = live_document(pk)
    if found is None:
        raise Http404
    return document_response(found.file, found.original_name)
