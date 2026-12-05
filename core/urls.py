from django.urls import path

from . import views

urlpatterns = [
    path("", views.architecture, name="architecture"),
    path("log/", views.log, name="log"),
    path("analysis/", views.analysis, name="analysis"),
    path("inventory/", views.inventory, name="inventory"),
    path("glossary/", views.glossary, name="glossary"),
    path("activity/", views.activity, name="activity"),
]
