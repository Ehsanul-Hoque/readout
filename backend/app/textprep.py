"""Text preparation: rewrite written text into text that sounds right when read aloud.

Each rule is a small pure function from text to text. RULES applies them in order; the order
matters because a later rule must not see syntax an earlier rule exists to remove.
"""

import re
from collections.abc import Callable
from pathlib import PurePosixPath
from urllib.parse import urlsplit

type Rule = Callable[[str], str]

# Markdown patterns, applied in this order. Line-based ones use re.MULTILINE.
_IMAGE = re.compile(r"!\[[^\]]*\]\([^)]*\)")
_LINK = re.compile(r"\[([^\]]+)\]\([^)]*\)")
_HORIZONTAL_RULE = re.compile(r"^ {0,3}([-*_])( *\1){2,} *$\n?", re.MULTILINE)
_HEADING = re.compile(r"^ {0,3}#{1,6} +", re.MULTILINE)
_BLOCKQUOTE = re.compile(r"^ {0,3}> ?", re.MULTILINE)
_LIST_MARKER = re.compile(r"^ *(?:[-*+]|\d+[.)]) +", re.MULTILINE)
_BOLD = re.compile(r"(\*\*|__)(?=\S)(.+?)(?<=\S)\1")
_STRIKETHROUGH = re.compile(r"~~(?=\S)(.+?)(?<=\S)~~")
# Single * or _ only counts as emphasis at word edges, so `2 * 3` and snake_case survive.
_ITALIC = re.compile(r"(?<![\w*])\*(?=\S)(.+?)(?<=\S)\*(?![\w*])|(?<!\w)_(?=\S)(.+?)(?<=\S)_(?!\w)")
_SPACE_RUN = re.compile(r"[ \t]{2,}")
_TRAILING_SPACE = re.compile(r"[ \t]+$", re.MULTILINE)
_EXTRA_BLANK_LINES = re.compile(r"\n{3,}")


def strip_markdown(text: str) -> str:
    """Remove Markdown syntax: links keep their text, images are dropped."""
    text = _IMAGE.sub("", text)
    text = _LINK.sub(r"\1", text)
    text = _HORIZONTAL_RULE.sub("", text)
    text = _HEADING.sub("", text)
    text = _BLOCKQUOTE.sub("", text)
    text = _LIST_MARKER.sub("", text)
    text = _BOLD.sub(r"\2", text)
    text = _STRIKETHROUGH.sub(r"\1", text)
    text = _ITALIC.sub(lambda m: m.group(1) or m.group(2), text)
    return _tidy_whitespace(text)


def _tidy_whitespace(text: str) -> str:
    """Collapse the gaps removed syntax leaves behind, keeping paragraph breaks."""
    text = _SPACE_RUN.sub(" ", text)
    text = _TRAILING_SPACE.sub("", text)
    text = _EXTRA_BLANK_LINES.sub("\n\n", text)
    return text.strip()


# A fence of 3+ backticks or tildes, up to a matching closing fence or the end of the text.
_CODE_BLOCK = re.compile(
    r"^ {0,3}(`{3,}|~{3,})[^\n]*\n.*?(?:^ {0,3}\1[ \t]*$|\Z)", re.MULTILINE | re.DOTALL
)
CODE_BLOCK_PLACEHOLDER = "Code sample skipped."


def replace_code_blocks(text: str) -> str:
    """Replace fenced code blocks with a short spoken placeholder; code read aloud is noise."""
    return _CODE_BLOCK.sub(CODE_BLOCK_PLACEHOLDER, text)


_INLINE_CODE = re.compile(r"`([^`\n]+)`")
_IDENTIFIER = re.compile(r"[A-Za-z_][\w.]*(?:\(\))?")
_DUNDER = re.compile(r"__(\w+?)__")


def speak_inline_code(text: str) -> str:
    """Drop backticks; read identifiers the way a person says them aloud."""
    return _INLINE_CODE.sub(lambda m: _speak_identifier(m.group(1)), text)


def _speak_identifier(code: str) -> str:
    # Anything that isn't a plain identifier (e.g. `x == 1`) is left for later rules.
    if not _IDENTIFIER.fullmatch(code):
        return code
    code = code.removesuffix("()")
    if dunder := _DUNDER.fullmatch(code):
        return f"dunder {dunder.group(1)}"
    words = code.replace(".", " dot ").replace("_", " ")
    return " ".join(words.split())


# Only text that is unmistakably a URL: any scheme followed by "://" (http, ftp, wss, ssh, file...)
# or a www. prefix. Bare "example.com" is left alone, so "e.g." and dotted names in prose survive.
_URL = re.compile(r"\b(?:[a-z][a-z0-9+.-]*://|www\.)[^\s<>()\[\]]+", re.IGNORECASE)
_TRAILING_PUNCTUATION = ".,;:!?'\""


def speak_urls(text: str) -> str:
    """Read a URL as its domain: nobody wants to hear a path or a query string aloud."""
    return _URL.sub(_speak_url, text)


def _speak_url(match: re.Match[str]) -> str:
    url = match.group(0)
    # Punctuation that ends the sentence is not part of the URL.
    trailing = url[len(url.rstrip(_TRAILING_PUNCTUATION)) :]
    url = url.rstrip(_TRAILING_PUNCTUATION)
    parts = urlsplit(url if "://" in url else f"http://{url}")
    # A URL without a host (file:///...) is named by its last path segment instead.
    name = parts.hostname or PurePosixPath(parts.path).name or "a link"
    name = name.removeprefix("www.")
    return name.replace(".", " dot ") + trailing


# local-part@domain.tld, optionally after "mailto:". A lone "@handle" has no local part: kept.
_EMAIL = re.compile(r"(?:mailto:)?\b([\w.+-]+)@([a-z0-9-]+(?:\.[a-z0-9-]+)+)\b", re.IGNORECASE)


def speak_emails(text: str) -> str:
    """Read an email address the way people say it: "me at example dot com"."""
    return _EMAIL.sub(_speak_email, text)


def _speak_email(match: re.Match[str]) -> str:
    local = match.group(1).replace(".", " dot ").replace("_", " ")
    domain = match.group(2).replace(".", " dot ")
    return f"{local} at {domain}"


_BIG_O = re.compile(r"\bO\(([^()]+)\)")
_SQUARED = re.compile(r"(\w)\^2\b")
_CUBED = re.compile(r"(\w)\^3\b")
_POWER = re.compile(r"(\w)\^(\w+)")
_PERCENT = re.compile(r"(\d) ?%")
# Each operator is replaced with spaces around its words, then the spacing is tidied.
_SYMBOLS = [
    ("==", "equals"),
    ("!=", "is not equal to"),
    ("≠", "is not equal to"),
    ("<=", "is less than or equal to"),
    ("≤", "is less than or equal to"),
    (">=", "is greater than or equal to"),
    ("≥", "is greater than or equal to"),
    ("->", "to"),
    ("→", "to"),
    ("&", "and"),
]


def speak_math(text: str) -> str:
    """Read Big-O, powers, comparison operators and common symbols as words."""
    text = _BIG_O.sub(r"O of \1", text)
    text = _SQUARED.sub(r"\1 squared", text)
    text = _CUBED.sub(r"\1 cubed", text)
    text = _POWER.sub(r"\1 to the power of \2", text)
    text = _PERCENT.sub(r"\1 percent", text)
    for symbol, words in _SYMBOLS:
        text = text.replace(symbol, f" {words} ")
    return _tidy_whitespace(text)


# Code rules run before strip_markdown, whose emphasis rule would turn `__init__` into "init".
RULES: list[Rule] = [
    replace_code_blocks,
    speak_inline_code,
    strip_markdown,
    speak_urls,
    speak_emails,
    speak_math,
]


def prepare_text(text: str) -> str:
    """Apply every rule in order and return the text to send for speech."""
    for rule in RULES:
        text = rule(text)
    return text
