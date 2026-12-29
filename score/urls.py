from django.urls import path

from . import views

urlpatterns = [
    path("", views.score_page, name="score"),
    path("estimates/", views.estimates, name="score-estimates"),
]
