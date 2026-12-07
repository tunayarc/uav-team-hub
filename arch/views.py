"""The Architecture and Glossary pages, and the owner forms (SPEC §4, §4.1).

Writes are POST only, for members and admins (checked first, then again in the
service), and return to the page state the person was in, rebuilt from checked
values. A request from the page's script (X-Requested-With: fetch) gets the page
itself instead of a redirect, so the script can swap the changed parts.
"""

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.cache import add_never_cache_headers, patch_vary_headers
from django.views.decorators.http import require_GET, require_POST

from accounts.models import Role
from accounts.permissions import role_required
from core.formerrors import flash_form_error

from . import page, services
from .forms import OwnerForm, ReturnForm
from .models import INTERFACE_LAYER, OWNED_LAYERS, Edge, GlossaryTerm, Layer, Node


def from_script(request) -> bool:
    return request.headers.get("X-Requested-With") == "fetch"


def private(response):
    """Pages that change with every tick: never cached, and the script's copy is separate."""
    patch_vary_headers(response, ["X-Requested-With"])
    add_never_cache_headers(response)
    return response


def render_page(request, layer: str, node: str = "", owner: str = "", *, status=200):
    try:
        context = page.build(request.user, layer, node, owner)
    except (Layer.DoesNotExist, Node.DoesNotExist, StopIteration):
        raise Http404 from None
    return private(render(request, "arch/architecture.html", context, status=status))


@role_required(Role.VIEWER)
@require_GET
def architecture(request):
    layer = request.GET.get("layer") or page.DEFAULT_LAYER
    node = request.GET.get("node", "")
    owner = request.GET.get("owner", "")
    if owner not in dict(services.filter_choices()):
        owner = ""
    if not Layer.objects.live().exists():
        return render(request, "arch/empty.html", {"page_title": "Architecture"})
    if node and not Node.objects.live().filter(key=node, layer__key=layer).exists():
        found = Node.objects.live().filter(key=node).select_related("layer").first()
        if found:  # a link to an element on another layer: go to that layer
            return redirect(page.page_url(found.layer.key, node, owner, "details"))
    return render_page(request, layer, node, owner)


def back(request, *, layer="", node="", anchor=""):
    """Return to the page state in the POST's return fields (each one checked)."""
    state = ReturnForm(request.POST)
    data = state.cleaned_data if state.is_valid() else {}
    layer = layer or data.get("layer") or page.DEFAULT_LAYER
    node = node if node else data.get("node", "")
    if node and not Node.objects.live().filter(key=node, layer__key=layer).exists():
        node = ""
    owner = data.get("owner", "")
    if from_script(request):
        return render_page(request, layer, node, owner)
    return private(redirect(page.page_url(layer, node, owner, anchor)))


def _owner_write(request, obj, setter, *, layer, node="", anchor, form_key):
    form = OwnerForm(request.POST)
    if form.is_valid():
        try:
            setter(
                request.user,
                obj,
                form.cleaned_data["subteam"],
                form.cleaned_data["person"],
                request=request,
            )
        except ValidationError as exc:
            flash_form_error(request, form_key, exc)
        else:
            if not from_script(request):
                messages.success(request, "Saved the owner.")
    else:
        flash_form_error(request, form_key, "Choose a subteam and a person from the lists.")
    return back(request, layer=layer, node=node, anchor=anchor)


@role_required(Role.MEMBER)
@require_POST
def node_owner(request, key):
    node = get_object_or_404(
        Node.objects.live().select_related("layer"), key=key, layer__key__in=OWNED_LAYERS
    )
    return _owner_write(
        request,
        node,
        services.set_node_owner,
        layer=node.layer.key,
        node=node.key,
        anchor="details",
        form_key="owner-node",
    )


@role_required(Role.MEMBER)
@require_POST
def edge_owner(request, pk):
    edge = get_object_or_404(Edge.objects.live(), pk=pk, layer__key=INTERFACE_LAYER)
    return _owner_write(
        request,
        edge,
        services.set_edge_owner,
        layer=INTERFACE_LAYER,
        anchor=f"if-{edge.pk}",
        form_key=f"owner-edge-{edge.pk}",
    )


@role_required(Role.VIEWER)
@require_GET
def glossary(request):
    terms = GlossaryTerm.objects.live()
    return render(
        request,
        "arch/glossary.html",
        {
            "page_title": "Glossary",
            "lead": "The systems-engineering words the model uses, in plain English.",
            "terms": terms,
            "sheet_counts": [("Terms", len(terms))],
        },
    )
