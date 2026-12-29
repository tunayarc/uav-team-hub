from django.urls import path, re_path

from . import version_views, views

# Ids of at most 18 digits: a longer one is not a number the database can look up.
RULE = r"^(?P<version>[0-9]{1,18})/(?P<code>[a-z0-9-]{1,40})/"
VERSION = r"^versions/(?P<version>[0-9]{1,18})/"

urlpatterns = [
    path("", views.rules_list, name="rules"),
    path("versions/", version_views.version_list, name="rules-versions"),
    re_path(VERSION + r"\Z", version_views.version_page, name="rules-version"),
    re_path(
        r"^versions/(?P<old>[0-9]{1,18})/(?P<new>[0-9]{1,18})/\Z",
        version_views.version_diff,
        name="rules-diff",
    ),
    re_path(VERSION + r"copy/\Z", version_views.version_copy, name="rules-version-copy"),
    re_path(VERSION + r"edit/\Z", version_views.version_edit, name="rules-version-edit"),
    re_path(VERSION + r"discard/\Z", version_views.version_discard, name="rules-version-discard"),
    re_path(
        VERSION + r"activate/\Z", version_views.version_activate, name="rules-version-activate"
    ),
    re_path(VERSION + r"add/\Z", version_views.rule_add, name="rules-rule-add"),
    re_path(RULE + r"edit/\Z", version_views.rule_edit, name="rules-rule-edit"),
    re_path(RULE + r"remove/\Z", version_views.rule_remove, name="rules-rule-remove"),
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
