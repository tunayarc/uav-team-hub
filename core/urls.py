from django.urls import path

from . import views

urlpatterns = [
    path("robots.txt", views.robots_txt, name="robots-txt"),
    path("search/", views.search, name="search"),
    path("analysis/", views.analysis, name="analysis"),
    path("inventory/", views.inventory, name="inventory"),
]
