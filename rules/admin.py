"""Read-only: rules are changed in the app, where every change is audited."""

from django.contrib import admin

from core.admin_readonly import ReadOnlyAdmin

from . import models


@admin.register(models.RulebookVersion)
class RulebookVersionAdmin(ReadOnlyAdmin):
    list_display = ("year", "revision", "status", "activated_at", "deleted_at")


@admin.register(models.Rule)
class RuleAdmin(ReadOnlyAdmin):
    list_display = ("code", "version", "section", "outcome", "page", "deleted_at")
    list_filter = ("version", "outcome", "section")
    list_select_related = ("version",)
    search_fields = ("code", "summary_en", "quote_tr")


@admin.register(models.RuleCheck)
class RuleCheckAdmin(ReadOnlyAdmin):
    list_display = ("rule", "type", "limit", "unit", "category", "units", "deleted_at")
    list_select_related = ("rule",)


@admin.register(models.ScoreFormula)
class ScoreFormulaAdmin(ReadOnlyAdmin):
    list_display = ("version", "structure", "page")
    list_select_related = ("version",)


@admin.register(models.Confirmation)
class ConfirmationAdmin(ReadOnlyAdmin):
    list_display = ("rule", "confirmed_by", "confirmed_at", "withdrawn_at")
    list_select_related = ("rule", "confirmed_by")


@admin.register(models.Alert)
class AlertAdmin(ReadOnlyAdmin):
    list_display = ("check_row", "raised_at", "raised_value", "cleared_at", "clear_reason")


admin.site.register(models.CheckState, ReadOnlyAdmin)
