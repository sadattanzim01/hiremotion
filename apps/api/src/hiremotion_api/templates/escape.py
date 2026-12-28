"""LaTeX escaping for values printed by templates."""

import re
from urllib.parse import urlsplit

ALLOWED_URL_SCHEMES = frozenset({"http", "https", "mailto"})

# Applied in one pass, so the braces in \textbackslash{} are never escaped again.
SPECIAL_CHARS = {
    "\\": r"\textbackslash{}",
    "{": r"\{",
    "}": r"\}",
    "$": r"\$",
    "&": r"\&",
    "#": r"\#",
    "%": r"\%",
    "_": r"\_",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}
SPECIAL_PATTERN = re.compile("|".join(re.escape(char) for char in SPECIAL_CHARS))

# Characters that are never valid unencoded in a URL and would break \href's argument.
URL_UNSAFE = re.compile(r"[\\{}\s\x00-\x1f\x7f]")


class LatexText(str):
    """Text that is already LaTeX and is printed as is."""

    __slots__ = ()


def latex_escape(value: object) -> str:
    return SPECIAL_PATTERN.sub(lambda match: SPECIAL_CHARS[match.group()], str(value))


def is_allowed_url(url: str) -> bool:
    try:
        scheme = urlsplit(url).scheme
    except ValueError:
        return False
    return scheme.lower() in ALLOWED_URL_SCHEMES


def href_escape(url: str) -> str:
    """Escape an allowed URL for \\href's first argument."""
    encoded = URL_UNSAFE.sub(lambda match: f"%{ord(match.group()):02X}", url)
    return encoded.replace("%", r"\%").replace("#", r"\#")


def url_filter(value: object) -> LatexText:
    """An http, https or mailto URL for \\href; anything else as plain escaped text."""
    url = str(value).strip()
    if is_allowed_url(url):
        return LatexText(href_escape(url))
    return LatexText(latex_escape(url))


def href(url: object, text: object = None) -> LatexText:
    """\\href{url}{text} for an allowed URL; otherwise only the escaped text."""
    label = latex_escape(url if text is None else text)
    target = str(url).strip()
    if is_allowed_url(target):
        return LatexText(f"\\href{{{href_escape(target)}}}{{{label}}}")
    return LatexText(label)


def raw_filter(value: object) -> LatexText:
    return LatexText(str(value))


def finalize(value: object) -> object:
    """Every << value >> goes through here: None prints nothing, text is escaped."""
    if value is None:
        return ""
    if isinstance(value, LatexText):
        return value
    return latex_escape(value)
