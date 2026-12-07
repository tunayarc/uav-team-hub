"""Form errors that show where the form is (SPEC §12 Milestone 4, WCAG 3.3.1; D55).

A small form on a list page (a rail step, an owner, a person on Team) posts, fails,
and redirects back to the page. The message used to land in the banner at the top,
while the redirect scrolled to the form, so the person saw nothing wrong. Now the
view calls `flash_form_error(request, key, errors)` and redirects to the form's anchor;
the page shows the error inside that form (`{% ferr %}` in `core/templatetags/formerrors.py`)
and `site.js` moves focus to the field.

A key names one form: lowercase letters, digits, "-" and ".", for example
"untick-12" or "user-3.role". It always comes from the server, never from the request.
The error text comes only from `form.errors` or our own `ValidationError`s, and is
rendered with autoescape.
"""

import re

from django.contrib import messages

KEY = re.compile(r"^[a-z0-9.-]{1,40}$")
PREFIX = "form:"


def _texts(errors) -> list[str]:
    if isinstance(errors, str):
        return [errors]
    if hasattr(errors, "errors") and hasattr(errors, "is_bound"):  # a Form
        return [str(e) for field_errors in errors.errors.values() for e in field_errors]
    if hasattr(errors, "messages"):  # a ValidationError
        return [str(m) for m in errors.messages]
    return [str(e) for e in errors]


def flash_form_error(request, key: str, errors) -> None:
    """Queue the error text for the form `key` on the next page."""
    if not KEY.match(key):
        raise ValueError(f"Not a form key: {key!r}")
    for text in _texts(errors):
        messages.add_message(request, messages.ERROR, text, extra_tags=f"{PREFIX}{key}")


def split_messages(request) -> tuple[list, dict[str, list[str]]]:
    """(messages for the banner, {form key: error texts})."""
    page, forms = [], {}
    for message in messages.get_messages(request):
        if message.extra_tags and message.extra_tags.startswith(PREFIX):
            forms.setdefault(message.extra_tags[len(PREFIX) :], []).append(message.message)
        else:
            page.append(message)
    return page, forms
