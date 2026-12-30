"""Root URL configuration."""

from allauth.account.decorators import secure_admin_login
from django.conf import settings
from django.contrib import admin
from django.urls import include, path

from accounts.urls import account_urlpatterns, people_urlpatterns, team_urlpatterns

# Django admin signs in through allauth (same rate limits and approval check),
# not through its own login form.
admin.site.login = secure_admin_login(admin.site.login)
admin.site.site_header = "UAV Team Hub administration"

# The error pages (core/errors.py). allauth looks up handler429 here, too.
handler400 = "core.errors.bad_request"
handler403 = "core.errors.forbidden"
handler404 = "core.errors.not_found"
handler429 = "core.errors.too_many"
handler500 = "core.errors.server_error"

urlpatterns = [
    path(settings.ADMIN_URL, admin.site.urls),
    path("accounts/", include(account_urlpatterns)),
    path("accounts/", include("allauth.urls")),
    path("team/", include(team_urlpatterns)),
    path("people/", include(people_urlpatterns)),
    path("activity/", include("audit.urls")),
    path("calendar/", include("deadlines.urls")),
    path("progress/", include("progress.urls")),
    path("", include("arch.urls")),
    path("", include("logbook.urls")),
    path("inventory/", include("inventory.urls")),
    path("rules/", include("rules.urls")),
    path("score/", include("score.urls")),
    path("", include("core.urls")),
]
