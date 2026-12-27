from django.urls import path, re_path

from . import views

urlpatterns = [
    path("", views.part_list, name="inventory"),
    re_path(r"^documents/(?P<pk>[0-9]{1,18})/\Z", views.document, name="part-document"),
]
