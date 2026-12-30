from django.urls import path, re_path

from . import views

# Ids of at most 18 digits: a longer one is not a number the database can look up.
PART = r"^(?P<pk>[0-9]{1,18})/"


def child(name: str, group: str, action: str) -> str:
    return PART + rf"{name}/(?P<{group}>[0-9]{{1,18}})/{action}/\Z"


urlpatterns = [
    path("", views.part_list, name="inventory"),
    path("new/", views.new_part, name="inventory-new"),
    path("components/", views.components, name="inventory-components"),
    path("components.csv", views.components_csv, name="inventory-components-csv"),
    re_path(PART + r"\Z", views.part_page, name="inventory-part"),
    re_path(PART + r"edit/\Z", views.edit_part, name="inventory-edit"),
    re_path(PART + r"delete/\Z", views.delete_part, name="inventory-delete"),
    re_path(PART + r"mass/\Z", views.set_mass, name="inventory-mass"),
    re_path(PART + r"units/add/\Z", views.add_unit, name="inventory-unit-add"),
    re_path(child("units", "unit_pk", "move"), views.move_unit, name="inventory-unit-move"),
    re_path(child("units", "unit_pk", "edit"), views.edit_unit, name="inventory-unit-edit"),
    re_path(child("units", "unit_pk", "delete"), views.delete_unit, name="inventory-unit-delete"),
    re_path(PART + r"photos/add/\Z", views.add_photos, name="inventory-photo-add"),
    re_path(
        child("photos", "photo_pk", "delete"), views.delete_photo, name="inventory-photo-delete"
    ),
    re_path(PART + r"documents/add/\Z", views.add_document, name="inventory-document-add"),
    re_path(
        child("documents", "document_pk", "delete"),
        views.delete_document,
        name="inventory-document-delete",
    ),
    re_path(r"^documents/(?P<pk>[0-9]{1,18})/\Z", views.document, name="part-document"),
]
