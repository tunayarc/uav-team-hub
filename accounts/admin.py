from django.contrib import admin

from .models import User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    """Read-only (D5): accounts are managed on the in-app Team page, which asks
    for a reason and writes the audit event."""

    list_display = (
        "email",
        "first_name",
        "last_name",
        "department",
        "subteam",
        "role",
        "is_active",
        "approved_at",
    )
    list_filter = ("role", "department", "subteam", "is_active", "is_superuser")
    search_fields = ("email", "first_name", "last_name")
    exclude = ("password",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
