"""Audit action codes: the single list of everything the audit trail records.

Codes are language-neutral (`user.approve`); labels are the English text shown
on the Activity page. Each milestone adds the codes for its own changes.
"""

from django.db import models


class Action(models.TextChoices):
    USER_SIGNUP = "user.signup", "Signed up"
    USER_CREATE_SUPERUSER = "user.create_superuser", "Created superuser"
    USER_APPROVE = "user.approve", "Approved account"
    USER_ROLE_CHANGE = "user.role_change", "Changed role"
    USER_DEACTIVATE = "user.deactivate", "Deactivated account"
    USER_REACTIVATE = "user.reactivate", "Reactivated account"
    USER_SUBTEAM_CHANGE = "user.subteam_change", "Changed subteam"
    USER_PROMOTE_SUPERUSER = "user.promote_superuser", "Made superuser admin"
    DEADLINE_CREATE = "deadline.create", "Added calendar date"
    DEADLINE_UPDATE = "deadline.update", "Edited calendar date"
    DEADLINE_DELETE = "deadline.delete", "Deleted calendar date"
    MODEL_IMPORT = "model.import", "Imported the model"
    NODE_OWNER_CHANGE = "node.owner_change", "Changed element owner"
    EDGE_OWNER_CHANGE = "edge.owner_change", "Changed interface owner"
    PROGRESS_TICK = "progress.tick", "Ticked a step"
    PROGRESS_UNTICK = "progress.untick", "Unticked a step"
    PROGRESS_ITEM_ADD = "progress.item_add", "Added a step"
    PROGRESS_ITEM_DELETE = "progress.item_delete", "Deleted a step"


# Changes that must say why (SPEC 3). `audit.services.record` refuses them
# without a reason, so a new feature cannot forget it.
REASON_REQUIRED = frozenset(
    {
        Action.USER_ROLE_CHANGE,
        Action.USER_DEACTIVATE,
        Action.USER_REACTIVATE,
        Action.USER_PROMOTE_SUPERUSER,
        Action.DEADLINE_DELETE,
        Action.PROGRESS_UNTICK,
        Action.PROGRESS_ITEM_DELETE,
    }
)
