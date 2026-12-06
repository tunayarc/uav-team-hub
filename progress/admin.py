"""Read-only: ticks and steps change only on the Architecture page, audited."""

from django.contrib import admin

from core.admin_readonly import ReadOnlyAdmin

from .models import Item, Phase


@admin.register(Item)
class ItemAdmin(ReadOnlyAdmin):
    list_display = ("text", "phase", "origin", "checked_at", "checked_by", "deleted_at")
    list_filter = ("phase", "origin")


admin.site.register(Phase, ReadOnlyAdmin)
