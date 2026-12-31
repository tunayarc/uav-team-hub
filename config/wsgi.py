"""WSGI entry point: `config.wsgi:application`. Refuses to serve an unsafe setup (config/web.py)."""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

application = get_wsgi_application()

from config.web import check_web_process  # noqa: E402 (needs the settings and the apps)

check_web_process()
