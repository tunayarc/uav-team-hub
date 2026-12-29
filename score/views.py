"""The Score page (SPEC §10c; docs/plans/milestone-3c.md, "The pages").

Everyone signed in reads it; members and admins type in estimates, and the service checks
the role again.
"""

from django.contrib import messages
from django.http import HttpResponseRedirect
from django.shortcuts import render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from accounts.models import Role
from accounts.permissions import role_required
from rules import services as rules
from rules.models import ScoreFormula

from . import page
from .forms import EstimateForm
from .models import FIELDS, Slot
from .values import own_values

PRESETS = [(name, Slot(name).label.removesuffix(" field")) for name in FIELDS]


def _render(request, preset: str, form=None, status=200):
    context = {
        "page_title": "Score",
        "lead": "How many of the competition points we would get, and what to improve first.",
        "preset": preset,
        "presets": PRESETS,
        "preset_label": Slot(preset).label,
    }
    version = rules.active_version()
    formula = version and ScoreFormula.objects.filter(version=version).first()
    context |= {"version": version, "formula": formula}
    if formula:
        today = timezone.localdate()
        values = form.values if form else own_values(today)
        built = page.build(formula, version, values, preset)
        member = request.user.has_role(Role.MEMBER)
        if member and form is None:
            form = EstimateForm(values)
        context |= {
            "score": built,
            "form": form if member else None,
            "values": [
                {
                    "label": one.label,
                    "value": page.amount(one.quantity, one.value),
                    "origin": one.origin,
                    "sources": one.sources,
                    "note": one.note,
                    "estimate": one.estimate,
                    "estimated": one.estimate and page.amount(one.quantity, one.estimate.value),
                }
                for one in values.values()
            ],
            "open_values": bool(built.missing) or status != 200 or "values" in request.GET,
            "open_questions": page.OPEN_QUESTIONS,
            "sheet_counts": [("Rulebook", str(version)), ("Missing", len(built.missing))],
        }
    return render(request, "score/page.html", context, status=status)


@role_required(Role.VIEWER)
@require_GET
def score_page(request):
    return _render(request, page.preset_of(request.GET.get("field")))


@role_required(Role.MEMBER)
@require_POST
def estimates(request):
    preset = page.preset_of(request.POST.get("field"))
    values = own_values(timezone.localdate())
    form = EstimateForm(values, request.POST)
    if not form.is_valid():
        return _render(request, preset, form=form, status=400)
    saved = form.save(request.user, request=request)
    if saved:
        messages.success(request, f"Saved {saved} estimate{'' if saved == 1 else 's'}.")
    else:
        messages.info(request, "Nothing changed.")
    return HttpResponseRedirect(f"{reverse('score')}?field={preset}&values=1#values")
