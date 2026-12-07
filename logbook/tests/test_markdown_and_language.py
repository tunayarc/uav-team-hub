"""Markdown is rendered safely, and the language tag follows the prototype's rule (D56)."""

import time

import pytest

from core.text import detect_language
from logbook.markdown import render, to_html


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Failsafe test passed", "en"),
        ("Uçuş testi başarılı", "tr"),
        ("Kanat çok sağlam", "tr"),
        ("bu ve şu", "tr"),
        ("İHA", "tr"),
        ("velocity and evenly", "en"),  # "ve" inside a word is not the word
        ("", "en"),
        (None, "en"),
    ],
)
def test_language_detection(text, expected):
    assert detect_language(text) == expected


def test_basic_markdown():
    html = to_html("**bold** and *em*\n\n- one\n- two\n\n`code`")

    assert "<strong>bold</strong>" in html and "<em>em</em>" in html
    assert "<li>one</li>" in html and "<code>code</code>" in html


def test_a_table_and_strikethrough_render():
    html = to_html("| a | b |\n|---|---|\n| 1 | 2 |\n\n~~gone~~")

    assert "<table>" in html and "<td>1</td>" in html and "<s>gone</s>" in html


def test_headings_shift_down_and_stop_at_six():
    html = to_html("# One\n\n## Two\n\n###### Six")

    assert "<h4>One</h4>" in html and "<h5>Two</h5>" in html and "<h6>Six</h6>" in html
    assert "<h1" not in html and "<h2" not in html


@pytest.mark.parametrize(
    "source",
    [
        "[x](javascript:alert(1))",
        "[x](JaVaScRiPt:alert(1))",
        "[x](&#106;avascript:alert(1))",
        "[x](data:text/html;base64,PHNjcmlwdD4=)",
        "[x](vbscript:msgbox(1))",
        "<javascript:alert(1)>",
    ],
)
def test_dangerous_links_never_become_links(source):
    html = to_html(source).lower()

    assert "javascript:" not in html.replace("&lt;javascript:", "") or "href" not in html
    assert (
        'href="javascript' not in html
        and 'href="data' not in html
        and "vbscript" not in (html.split("href=")[1] if "href=" in html else "")
    )


def test_a_protocol_relative_link_is_dropped():
    assert "//evil" not in to_html("[x](//evil.example/path)")


def test_good_links_keep_only_href_and_get_rel():
    html = to_html('[ok](https://example.org/a?b=1 "title")')

    assert 'href="https://example.org/a?b=1"' in html
    assert 'rel="noopener noreferrer nofollow"' in html
    assert "title=" not in html and "onclick" not in html and '<a href="https://x"' not in html


def test_mailto_is_allowed():
    assert 'href="mailto:a@b.org"' in to_html("[mail](mailto:a@b.org)")


def test_raw_html_is_escaped_not_run():
    html = to_html('<script>alert(1)</script><img src=x onerror="alert(1)"><b>hi</b>')

    assert "<script" not in html and "<img" not in html and "<b>" not in html
    assert "&lt;script&gt;" in html


def test_images_are_never_rendered():
    html = to_html("![alt](https://example.org/x.png)")

    assert "<img" not in html


def test_bare_domains_are_not_linked():
    assert "<a" not in to_html("see example.org today")


def test_an_empty_value_renders_nothing():
    assert to_html("") == "" and to_html("  \n ") == "" and to_html(None) == ""
    assert str(render(None)) == ""


def test_the_result_is_marked_safe_only_after_cleaning():
    out = render("<b onmouseover=1>x</b>")

    assert "<b" not in str(out) and hasattr(out, "__html__")


def test_turkish_text_survives():
    assert "Uçuş İzni, şğü" in to_html("Uçuş İzni, şğü")


def test_deep_nesting_renders_fast():
    started = time.monotonic()
    for source in (">" * 5000 + " x", "[" * 5000 + "x" + "]" * 5000, "*" * 5000 + "x"):
        to_html(source)

    assert time.monotonic() - started < 2
