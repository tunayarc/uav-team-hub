"""Read-only: entries and types are changed in the app, where every change is audited."""

from django.contrib import admin

from core.admin_readonly import ReadOnlyAdmin

from . import models


@admin.register(models.LogEntry)
class LogEntryAdmin(ReadOnlyAdmin):
    list_display = ("date", "type", "title", "author", "author_label", "lang", "deleted_at")
    list_filter = ("type", "lang")
    search_fields = ("search_text",)


@admin.register(models.MeasurementType)
class MeasurementTypeAdmin(ReadOnlyAdmin):
    list_display = ("code", "label", "unit", "order", "retired_at")


@admin.register(models.TestRules)
class TestRulesAdmin(ReadOnlyAdmin):
    list_display = ("verified_streak", "updated_at", "updated_by")
