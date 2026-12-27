"""Read-only: parts, units and files are changed in the app, where every change is audited."""

from django.contrib import admin

from core.admin_readonly import ReadOnlyAdmin

from . import models


@admin.register(models.PartType)
class PartTypeAdmin(ReadOnlyAdmin):
    list_display = ("name", "category", "manufacturer", "mass_g", "in_use", "deleted_at")
    list_filter = ("category", "in_use")
    search_fields = ("search_text",)


@admin.register(models.Unit)
class UnitAdmin(ReadOnlyAdmin):
    list_display = ("part_type", "label", "status", "serial", "deleted_at")
    list_filter = ("status",)
    list_select_related = ("part_type",)


@admin.register(models.PartImage)
class PartImageAdmin(ReadOnlyAdmin):
    list_display = ("part_type", "order", "uploaded_by", "uploaded_at", "deleted_at")
    list_select_related = ("part_type", "uploaded_by")


@admin.register(models.PartDocument)
class PartDocumentAdmin(ReadOnlyAdmin):
    list_display = ("part_type", "title", "source", "uploaded_by", "uploaded_at", "deleted_at")
    list_filter = ("source",)
    list_select_related = ("part_type", "uploaded_by")
