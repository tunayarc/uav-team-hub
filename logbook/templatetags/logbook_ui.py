from django import template

from logbook import markdown

register = template.Library()


@register.filter(name="markdown")
def markdown_filter(value):
    """Render Markdown text safely (logbook.markdown)."""
    return markdown.render(value)


@register.filter
def measured(value):
    """A measured value as it was entered: "3.2", not "3.200"."""
    return format(value.normalize(), "f")
