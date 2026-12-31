"""The Content-Security-Policy of every answer: only our own scripts, styles, fonts and images.

It is sent by the app, so it holds behind any web server. Django 6 has this built in; until
then these few lines do it.
"""

import base64
import hashlib

from django.conf import settings

HEADER = "Content-Security-Policy"
# The one inline script, in templates/base.html: it sets two classes before the first paint.
# core/tests/test_csp.py compares it with the page.
EARLY_SCRIPT = (
    '(function(d){d.classList.add("js");try{var s=localStorage;'
    'if(s.getItem("rail")==="collapsed")d.dataset.rail="collapsed";'
    'if(s.getItem("phases")==="open")d.dataset.phases="open"}catch(e){}})'
    "(document.documentElement)"
)


def source_hash(script: str) -> str:
    return f"'sha256-{base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()}'"


POLICY = "; ".join(
    (
        "default-src 'none'",
        f"script-src 'self' {source_hash(EARLY_SCRIPT)}",
        "style-src 'self'",
        "style-src-attr 'unsafe-inline'",  # bars and dots get their size from style="--w:40%"
        "img-src 'self' data:",
        "font-src 'self'",
        "connect-src 'self'",
        # "Sign in with Google" is a form that ends at Google.
        "form-action 'self' https://accounts.google.com",
        "base-uri 'none'",
        "frame-ancestors 'none'",
    )
)


class ContentSecurityPolicy:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        # Django's own error page of a developer's machine is drawn with inline styles.
        if not (settings.DEBUG and response.status_code in (404, 500)):
            response.headers.setdefault(HEADER, POLICY)  # a stricter one, as on PDFs, stays
        return response
