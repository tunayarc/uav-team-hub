from django.urls import path

from . import views

urlpatterns = [
    path("", views.score_page, name="score"),
    path("estimates/", views.estimates, name="score-estimates"),
    path("field/", views.field_page, name="score-field"),
    path("field/<slug:quantity>/<slug:slot>/", views.field_edit, name="score-field-edit"),
    path("compare/", views.compare_page, name="score-compare"),
    path("scenarios/new/", views.scenario_new, name="score-scenario-new"),
    path("scenarios/<int:pk>/", views.scenario_page, name="score-scenario"),
    path("scenarios/<int:pk>/delete/", views.scenario_delete, name="score-scenario-delete"),
]
