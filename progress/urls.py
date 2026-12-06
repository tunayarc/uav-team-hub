from django.urls import path

from . import views

urlpatterns = [
    path("items/", views.add, name="progress-add"),
    path("items/<int:pk>/tick/", views.tick, name="progress-tick"),
    path("items/<int:pk>/untick/", views.untick, name="progress-untick"),
    path("items/<int:pk>/delete/", views.delete, name="progress-delete"),
]
