from django.urls import path

from . import views

urlpatterns = [
    path("", views.architecture, name="architecture"),
    path("robots.txt", views.robots_txt, name="robots-txt"),
    path("log/", views.log, name="log"),
    path("log/new/", views.new_log_entry, name="log-new"),
    path("search/", views.search, name="search"),
    path("analysis/", views.analysis, name="analysis"),
    path("inventory/", views.inventory, name="inventory"),
    path("glossary/", views.glossary, name="glossary"),
]
