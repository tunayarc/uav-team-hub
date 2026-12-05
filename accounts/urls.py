from django.urls import path

from . import views

# Mounted at accounts/, before allauth's URLs, so these win.
account_urlpatterns = [
    path("awaiting-approval/", views.awaiting_approval, name="awaiting-approval"),
    path("email/", views.email_management_disabled),
    path("theme/", views.set_theme, name="set-theme"),
]

# Mounted at people/.
people_urlpatterns = [
    path("<int:user_id>/", views.person, name="person"),
]

# Mounted at team/.
team_urlpatterns = [
    path("", views.team, name="team"),
    path("<int:user_id>/approve/", views.approve, name="team-approve"),
    path("<int:user_id>/role/", views.change_role, name="team-role"),
    path("<int:user_id>/subteam/", views.change_subteam, name="team-subteam"),
    path("<int:user_id>/deactivate/", views.deactivate, name="team-deactivate"),
    path("<int:user_id>/reactivate/", views.reactivate, name="team-reactivate"),
]
