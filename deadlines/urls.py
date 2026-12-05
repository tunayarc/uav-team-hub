from django.urls import path

from . import views

urlpatterns = [
    path("", views.calendar, name="calendar"),
    path("add/", views.add, name="calendar-add"),
    path("<int:pk>/edit/", views.edit, name="calendar-edit"),
    path("<int:pk>/delete/", views.delete, name="calendar-delete"),
]
