from django.urls import path

from . import views

urlpatterns = [
    path("", views.architecture, name="architecture"),
    path("architecture/nodes/<slug:key>/owner/", views.node_owner, name="architecture-node-owner"),
    path(
        "architecture/interfaces/<int:pk>/owner/", views.edge_owner, name="architecture-edge-owner"
    ),
    path("glossary/", views.glossary, name="glossary"),
]
