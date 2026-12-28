import pytest

from hiremotion_api.templates.escape import (
    LatexText,
    finalize,
    href,
    latex_escape,
    url_filter,
)


def test_escapes_every_special_character_at_once() -> None:
    assert latex_escape(r"\ { } $ & # % _ ~ ^") == (
        r"\textbackslash{} \{ \} \$ \& \# \% \_ \textasciitilde{} \textasciicircum{}"
    )


def test_backslash_braces_are_not_escaped_twice() -> None:
    assert latex_escape("\\{}") == r"\textbackslash{}\{\}"
    assert latex_escape(r"\input{/etc/passwd}") == r"\textbackslash{}input\{/etc/passwd\}"


def test_plain_text_is_unchanged() -> None:
    text = "Café \u2013 100 <ok>"
    assert latex_escape(text) == text


def test_finalize() -> None:
    assert finalize(None) == ""
    assert finalize(3) == "3"
    assert finalize("50%") == r"50\%"
    assert finalize(LatexText(r"\textbf{x}")) == r"\textbf{x}"


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("https://example.com/a?x=50%25#top", r"https://example.com/a?x=50\%25\#top"),
        ("http://example.com", "http://example.com"),
        ("HTTPS://example.com", "HTTPS://example.com"),
        ("mailto:ada@example.com", "mailto:ada@example.com"),
        ("  https://example.com  ", "https://example.com"),
        ("https://example.com/a b{c}\\", r"https://example.com/a\%20b\%7Bc\%7D\%5C"),
    ],
)
def test_url_allows_http_https_mailto(url: str, expected: str) -> None:
    assert url_filter(url) == expected


@pytest.mark.parametrize(
    ("url", "expected"),
    [
        ("javascript:alert(1)", "javascript:alert(1)"),
        ("JavaScript:alert(1)", "JavaScript:alert(1)"),
        ("java\tscript:alert(1)", "java\tscript:alert(1)"),
        ("file:///etc/passwd", "file:///etc/passwd"),
        ("data:text/html,x", "data:text/html,x"),
        ("example.com/a_b#c", r"example.com/a\_b\#c"),
        (r"\href{x}", r"\textbackslash{}href\{x\}"),
    ],
)
def test_url_renders_anything_else_as_escaped_text(url: str, expected: str) -> None:
    assert url_filter(url) == expected


def test_href_links_only_allowed_urls() -> None:
    assert href("https://ex.com/#a", "Site_1") == r"\href{https://ex.com/\#a}{Site\_1}"
    assert href("https://ex.com") == r"\href{https://ex.com}{https://ex.com}"
    assert href("javascript:alert(1)", "Click") == "Click"
    assert href("javascript:alert(1)") == "javascript:alert(1)"
