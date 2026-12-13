"""Text preparation: rewrite written text into text that sounds right when read aloud.

Each rule is a small pure function from text to text. RULES applies them in order; the order
matters because a later rule must not see syntax an earlier rule exists to remove.
"""

import re
from collections.abc import Callable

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


RULES: list[Rule] = [strip_markdown]


def prepare_text(text: str) -> str:
    """Apply every rule in order and return the text to send for speech."""
    for rule in RULES:
        text = rule(text)
    return text
