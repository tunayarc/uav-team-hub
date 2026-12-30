from django.urls import path

from . import views

urlpatterns = [
    path("log/", views.log_list, name="log"),
    path("log/new/", views.new_entry, name="log-new"),
    path("log/<int:pk>/", views.entry_address, name="log-entry"),
    path("log/<int:pk>/edit/", views.edit_entry, name="log-edit"),
    path("log/<int:pk>/delete/", views.delete_entry, name="log-delete"),
    path(
        "log/<int:pk>/photos/<int:photo_pk>/delete/",
        views.delete_photo,
        name="log-photo-delete",
    ),
    path("analysis/", views.analysis, name="analysis"),
    path("analysis/results.csv", views.results_csv, name="analysis-csv"),
    path("analysis/rule/", views.change_rule, name="analysis-rule"),
    path("analysis/types/add/", views.add_type, name="analysis-type-add"),
    path("analysis/types/<int:pk>/edit/", views.edit_type, name="analysis-type-edit"),
    path("analysis/types/<int:pk>/retire/", views.retire_type, name="analysis-type-retire"),
    path("analysis/types/<int:pk>/restore/", views.restore_type, name="analysis-type-restore"),
]
