from django import template

from logbook import markdown

register = template.Library()


@register.filter(name="markdown")
def markdown_filter(value):
    """Render Markdown text safely (logbook.markdown)."""
    return markdown.render(value)
