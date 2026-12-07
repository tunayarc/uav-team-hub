from django.urls import path

from . import views

urlpatterns = [
    path("log/", views.log_list, name="log"),
    path("log/new/", views.new_entry, name="log-new"),
    path("log/<int:pk>/", views.entry_address, name="log-entry"),
    path("log/<int:pk>/edit/", views.edit_entry, name="log-edit"),
    path("log/<int:pk>/delete/", views.delete_entry, name="log-delete"),
]
