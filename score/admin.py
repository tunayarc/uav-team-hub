"""Read-only: these values are changed in the app, where every change is audited."""

from django.contrib import admin

from core.admin_readonly import ReadOnlyAdmin

from . import models


@admin.register(models.BaseValue)
class BaseValueAdmin(ReadOnlyAdmin):
    list_display = ("quantity", "slot", "value", "status", "source", "updated_by")
    list_filter = ("quantity", "status")
    list_select_related = ("updated_by",)


@admin.register(models.Estimate)
class EstimateAdmin(ReadOnlyAdmin):
    list_display = ("quantity", "value", "note", "updated_at", "updated_by")
    list_select_related = ("updated_by",)


class ScenarioValueInline(admin.TabularInline):
    model = models.ScenarioValue
    fields = readonly_fields = ("side", "quantity", "value", "origin", "source")
    can_delete = False
    extra = 0

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(models.Scenario)
class ScenarioAdmin(ReadOnlyAdmin):
    list_display = ("name", "version", "created_by", "created_at", "deleted_at")
    list_select_related = ("version", "created_by")
    inlines = (ScenarioValueInline,)
