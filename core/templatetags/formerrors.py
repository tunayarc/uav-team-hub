"""Template tags for the form errors of `core.formerrors` (DESIGN.md §5, "Form").

    {% ferr "untick-" item.pk %}        the error text, as <p class="ferr" role="alert">
    {% ferr_attrs "untick-" item.pk %}  aria-invalid and aria-describedby for the field
    {% ferr_open "user-" member.pk %}   " open" when the form, or one under it, has an error

The arguments are joined to make the key. A key that does not look like one gives nothing.
"""

from django import template
from django.utils.html import format_html, format_html_join

from core.formerrors import KEY

register = template.Library()


def _key(args) -> str:
    key = "".join(str(a) for a in args)
    return key if KEY.match(key) else ""


def _errors(context, key: str) -> list[str]:
    return context.get("form_errors", {}).get(key, []) if key else []


@register.simple_tag(takes_context=True)
def ferr(context, *args):
    key = _key(args)
    texts = _errors(context, key)
    if not texts:
        return ""
    return format_html(
        '<p class="ferr" id="err-{}" role="alert">{}</p>',
        key,
        format_html_join(" ", "{}", ((t,) for t in texts)),
    )


@register.simple_tag(takes_context=True)
def ferr_attrs(context, *args):
    key = _key(args)
    if not _errors(context, key):
        return ""
    return format_html(' aria-invalid="true" aria-describedby="err-{}"', key)


@register.simple_tag(takes_context=True)
def ferr_open(context, *args):
    key = _key(args)
    if not key:
        return ""
    forms = context.get("form_errors", {})
    has = any(k == key or k.startswith(key + ".") for k in forms)
    return " open" if has else ""
