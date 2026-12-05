from django import template
from django.utils.text import capfirst

register = template.Library()


@register.filter
def sentence_case_placeholder(field):
    """Render a form field with its placeholder in sentence case.

    allauth's forms use title case ("Current Password"); the UI uses sentence
    case ("Current password"). The form itself is left unchanged.
    """
    placeholder = field.field.widget.attrs.get("placeholder")
    if not placeholder:
        return field
    return field.as_widget(attrs={"placeholder": capfirst(placeholder.lower())})


@register.filter
def initials(person) -> str:
    """Two-letter monogram for a person: first letters of first and last name."""
    first = (getattr(person, "first_name", "") or "")[:1]
    last = (getattr(person, "last_name", "") or "")[:1]
    return (first + last).upper() or "?"


@register.filter
def human(moment) -> str:
    """'5 Dec, 20:33' in local time (core.dates)."""
    from core.dates import human_datetime

    return human_datetime(moment) if moment else ""


@register.filter
def full_time(moment) -> str:
    """'Saturday 5 December 2026, 20:33 (UTC+2)' in local time."""
    from core.dates import full_datetime

    return full_datetime(moment) if moment else ""
