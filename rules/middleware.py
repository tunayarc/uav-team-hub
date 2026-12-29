"""Says, in the message after a save, that it broke a rule or that a rule is met again.

The checks run inside the services; what they raised or cleared is in the audit trail, with
the person whose change caused it. This reads it after a POST that redirects, so no view or
service has to pass it on.
"""

import logging

from django.contrib import messages
from django.db.models import Max

from audit.actions import Action
from audit.models import AuditEvent

from .audit_display import finding
from .checks import Reason
from .models import Alert, ClearReason, VersionStatus
from .status import lower_first

logger = logging.getLogger(__name__)


def _raised(after: dict) -> str:
    text = lower_first(finding(after))
    if after.get("value") is None and after.get("reason"):
        text += f": {lower_first(Reason(after['reason']).label)}"
    return f"This breaks a rule: {text}."


def _say(request, last: int) -> None:
    events = list(
        AuditEvent.objects.filter(
            pk__gt=last,
            action__in=[Action.ALERT_RAISE, Action.ALERT_CLEAR],
            after__cause_actor=request.user.pk,
        ).order_by("pk")
    )
    if not events:
        return
    for event in events:
        if event.action == Action.ALERT_RAISE:
            messages.error(request, _raised(event.after))
    met = {
        event.after["rule"]: event.after["check"]
        for event in events
        if event.action == Action.ALERT_CLEAR
        and event.after.get("clear_reason") in (ClearReason.COMPLIANT, ClearReason.RULE_CHANGED)
    }
    if not met:
        return
    # A rule with several checks is met only when none of its alerts is open.
    still = set(
        Alert.objects.filter(
            cleared_at__isnull=True,
            check_row__rule__version__status=VersionStatus.ACTIVE,
            check_row__rule__code__in=met,
        ).values_list("check_row__rule__code", flat=True)
    )
    for code, subject in met.items():
        if code not in still:
            messages.success(request, f"Rule no longer broken: {lower_first(subject)}.")


class RuleChangeMessages:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.method != "POST" or not request.user.is_authenticated:
            return self.get_response(request)
        last = AuditEvent.objects.aggregate(last=Max("pk"))["last"] or 0
        response = self.get_response(request)
        if 300 <= response.status_code < 400:  # a save that went through
            try:
                _say(request, last)
            except Exception:  # the save is done: a missing sentence must not look like a failure
                logger.exception("Could not say what the rule checks found")
        return response
