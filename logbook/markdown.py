"""Markdown for log entries, rendered safely on display (SPEC §6, D56).

The source is stored as typed; HTML is made when the page is drawn and never stored.
Two guards: markdown-it-py in CommonMark mode with raw HTML, images and bare-domain
links switched off, then nh3 with a short allowlist. Links keep only http, https and
mailto, get rel="noopener noreferrer nofollow", and relative links are refused.
Pictures arrive with the image pipeline (Milestone 5), never as a remote request.
Headings shift down three levels, so an entry never outranks the page ("#" is h4).
"""

import nh3
from django.utils.safestring import mark_safe
from markdown_it import MarkdownIt

TAGS = {
    "p", "br", "strong", "em", "s", "del", "code", "pre", "blockquote", "ul", "ol", "li", "hr",
    "table", "thead", "tbody", "tr", "th", "td", "a", "h4", "h5", "h6",
}  # fmt: skip
HEADING_SHIFT = 3

_md = (
    MarkdownIt("commonmark", {"html": False, "linkify": False, "typographer": False})
    .enable(["table", "strikethrough"])
    .disable(["image", "html_block", "html_inline"])
)


def to_html(source: str | None) -> str:
    """Sanitised HTML for Markdown `source`; empty for None or blank."""
    if not source or not source.strip():
        return ""
    tokens = _md.parse(source)
    for token in tokens:
        if token.type in ("heading_open", "heading_close"):
            token.tag = f"h{min(int(token.tag[1]) + HEADING_SHIFT, 6)}"
    html = _md.renderer.render(tokens, _md.options, {})
    return nh3.clean(
        html,
        tags=TAGS,
        attributes={"a": {"href"}, "*": set()},
        url_schemes={"http", "https", "mailto"},
        url_relative="deny",
        link_rel="noopener noreferrer nofollow",
        strip_comments=True,
    )


def render(source: str | None):
    """`to_html` marked safe for a template: only nh3's output is ever marked."""
    return mark_safe(to_html(source))  # noqa: S308
