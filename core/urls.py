from django.urls import path, re_path

from . import views

urlpatterns = [
    path("robots.txt", views.robots_txt, name="robots-txt"),
    path("search/", views.search, name="search"),
    re_path(
        r"^media/(?P<kind>part|log)/(?P<pk>[0-9]{1,18})/(?P<size>full|thumb)/\Z",
        views.photo,
        name="photo",
    ),
]
