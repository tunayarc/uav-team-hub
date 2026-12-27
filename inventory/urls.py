from django.urls import re_path

from . import views

urlpatterns = [
    re_path(r"^documents/(?P<pk>[0-9]{1,18})/\Z", views.document, name="part-document"),
]
