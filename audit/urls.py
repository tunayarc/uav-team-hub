from django.urls import path

from . import views

urlpatterns = [
    path("", views.activity, name="activity"),
    path("<int:event_id>/", views.activity, name="activity-event"),
]
