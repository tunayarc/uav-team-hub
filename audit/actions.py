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
    LOG_CREATE = "log.create", "Added a log entry"
    LOG_EDIT = "log.edit", "Edited a log entry"
    LOG_DELETE = "log.delete", "Deleted a log entry"
    MEASUREMENT_TYPE_CREATE = "measurement_type.create", "Added a measurement type"
    MEASUREMENT_TYPE_EDIT = "measurement_type.edit", "Edited a measurement type"
    MEASUREMENT_TYPE_RETIRE = "measurement_type.retire", "Retired a measurement type"
    MEASUREMENT_TYPE_RESTORE = "measurement_type.restore", "Restored a measurement type"
    ANALYSIS_RULE_CHANGE = "analysis.rule_change", "Changed the verified rule"
    PART_TYPE_CREATE = "part_type.create", "Added a part"
    PART_TYPE_EDIT = "part_type.edit", "Edited a part"
    PART_TYPE_DELETE = "part_type.delete", "Deleted a part"
    UNIT_CREATE = "unit.create", "Added a unit"
    UNIT_EDIT = "unit.edit", "Edited a unit"
    UNIT_MOVE = "unit.move", "Moved a unit"
    UNIT_DELETE = "unit.delete", "Deleted a unit"
    IMAGE_ADD = "image.add", "Added a photo"
    IMAGE_DELETE = "image.delete", "Deleted a photo"
    DOCUMENT_ADD = "document.add", "Added a document"
    DOCUMENT_DELETE = "document.delete", "Deleted a document"
    RULEBOOK_CREATE = "rulebook.create", "Added a rulebook version"
    RULEBOOK_UPDATE = "rulebook.update", "Edited a rulebook version"
    RULEBOOK_ACTIVATE = "rulebook.activate", "Activated a rulebook version"
    RULEBOOK_ARCHIVE = "rulebook.archive", "Archived a rulebook version"
    RULEBOOK_DELETE = "rulebook.delete", "Discarded a rulebook draft"
    RULE_CREATE = "rule.create", "Added a rule"
    RULE_UPDATE = "rule.update", "Edited a rule"
    RULE_DELETE = "rule.delete", "Removed a rule"
    RULE_CONFIRM = "rule.confirm", "Confirmed a rule"
    RULE_WITHDRAW = "rule.withdraw", "Withdrew a confirmation"
    ALERT_RAISE = "alert.raise", "Raised a rule alert"
    ALERT_CLEAR = "alert.clear", "Cleared a rule alert"
    CHECK_ERROR = "check.error", "A rule check could not run"
    SCORE_ESTIMATE = "score.estimate", "Estimated a score value"
    SCORE_BASE_VALUE = "score.base_value", "Set a base value of the score"
    SCENARIO_CREATE = "scenario.create", "Saved a scenario"
    SCENARIO_DELETE = "scenario.delete", "Deleted a scenario"
    MEDIA_SWEEP = "media.sweep", "Removed orphan files"
    EXPORT_RUN = "export.run", "Ran the export"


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
        Action.LOG_DELETE,
        Action.ANALYSIS_RULE_CHANGE,
        Action.PART_TYPE_DELETE,
        Action.UNIT_DELETE,
        Action.IMAGE_DELETE,
        Action.DOCUMENT_DELETE,
        Action.RULEBOOK_ACTIVATE,
        Action.RULEBOOK_DELETE,
        Action.RULE_DELETE,
        Action.RULE_WITHDRAW,
        Action.SCENARIO_DELETE,
    }
)
