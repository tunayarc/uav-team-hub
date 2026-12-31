"""ASGI entry point: `config.asgi:application`. Refuses to serve an unsafe setup (config/web.py)."""

import os

from django.core.asgi import get_asgi_application

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

application = get_asgi_application()

from config.web import check_web_process  # noqa: E402 (needs the settings and the apps)

check_web_process()
