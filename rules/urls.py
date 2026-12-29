from django.urls import path, re_path

from . import views

# Ids of at most 18 digits: a longer one is not a number the database can look up.
RULE = r"^(?P<version>[0-9]{1,18})/(?P<code>[a-z0-9-]{1,40})/"

urlpatterns = [
    path("", views.rules_list, name="rules"),
    re_path(RULE + r"\Z", views.rule_page, name="rules-rule"),
    re_path(RULE + r"confirm/\Z", views.confirm, name="rules-confirm"),
    re_path(
        RULE + r"confirmations/(?P<confirmation>[0-9]{1,18})/withdraw/\Z",
        views.withdraw,
        name="rules-withdraw",
    ),
    re_path(
        RULE + r"alerts/(?P<alert>[0-9]{1,18})/correct/\Z", views.correct, name="rules-correct"
    ),
]
