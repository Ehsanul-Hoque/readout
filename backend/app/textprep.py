"""Text preparation: turn a pasted document into chunks of text that sound right read aloud.

- Rules: each is a small pure function from text to text. RULES applies them in order; the order
  matters because a later rule must not see syntax an earlier rule exists to remove.
- Chunking: chunk_document splits a document into paragraph-sized chunks, each with its source
  and spoken text.
- Variants: the "rules" variant runs every rule; the "api" variant only removes Markdown and code
  and leaves the rest to ElevenLabs' own normalization.
- prepare_document is the module's entry point: chunks plus what the TTS call needs to know.
"""

import re
from collections.abc import Callable
from decimal import Decimal
from enum import StrEnum
from pathlib import PurePosixPath
from urllib.parse import urlsplit

from num2words import num2words
from pydantic import BaseModel, ConfigDict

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
# The lookbehind lets a scheme start only at the start of a word, for the same reason as _EMAIL:
# otherwise a long dotted run with no "://" is rescanned from every letter.
_URL = re.compile(r"(?<![a-z0-9+.-])(?:[a-z][a-z0-9+.-]*://|www\.)[^\s<>()\[\]]+", re.IGNORECASE)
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
# The lookbehind lets a match start only where a local part starts; without it, a long run like
# "a.a.a.…" with no valid "@domain" is rescanned from every position (quadratic on crafted input).
_EMAIL = re.compile(
    r"(?:mailto:)?(?<![\w.+-])\b([\w.+-]+)@([a-z0-9-]+(?:\.[a-z0-9-]+)+)\b", re.IGNORECASE
)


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


# Versions first, so "1.2.3" is never read as the decimal "1.2" followed by ".3".
_VERSION = re.compile(r"\bv(\d+(?:\.\d+)*)\b|\b(\d+(?:\.\d+){2,})\b")
_ORDINAL = re.compile(r"\b(\d+)(?:st|nd|rd|th)\b")
# A 4-digit number is read as a year only after a word that introduces one: "in 1999" is
# "nineteen ninety-nine", but "2048 bytes" stays "two thousand and forty-eight".
_YEAR_WORDS = "in|since|by|from|until|of|circa|year"
_YEAR = re.compile(rf"\b({_YEAR_WORDS})( +)(1[1-9]\d\d|20\d\d)\b", re.IGNORECASE)
# Two years joined by a hyphen or an en dash (\u2013), e.g. "2020-2024", are a range.
_YEAR_RANGE = re.compile(r"\b(1[1-9]\d\d|20\d\d) ?[-\u2013] ?(1[1-9]\d\d|20\d\d)\b")
# A hyphen or minus sign (\u2212) only counts as minus at the start of a word: "x-5" and
# "555-1234" keep their hyphen.
_MINUS = re.compile(r"(?<![\w.])[-\u2212](?=\d)")
# \b on both sides keeps digits inside words ("s3", "mp3") untouched.
_NUMBER = re.compile(r"\b\d{1,3}(?:,\d{3})+(?:\.\d+)?\b|\b\d+(?:\.\d+)?\b")


def speak_numbers(text: str) -> str:
    """Spell out numbers: year ranges, versions, minus signs, ordinals, years, then the rest."""
    # Ranges first: the year-word rule would read only the first year of "from 2020-2024".
    text = _YEAR_RANGE.sub(
        lambda m: f"{num2words(int(m[1]), to='year')} to {num2words(int(m[2]), to='year')}", text
    )
    text = _VERSION.sub(_speak_version, text)
    text = _MINUS.sub("minus ", text)
    text = _ORDINAL.sub(_speak_ordinal, text)
    text = _YEAR.sub(_speak_year, text)
    return _NUMBER.sub(lambda m: _words(m.group(0)), text)


def _speak_year(match: re.Match[str]) -> str:
    year_word, space, year = match.groups()
    return f"{year_word}{space}{num2words(int(year), to='year')}"


def _speak_version(match: re.Match[str]) -> str:
    parts = (match.group(1) or match.group(2)).split(".")
    spoken = " point ".join(_words(part) for part in parts)
    return f"version {spoken}" if match.group(1) else spoken


def _speak_ordinal(match: re.Match[str]) -> str:
    try:
        return num2words(int(match.group(1)), to="ordinal")
    except OverflowError:  # past num2words' range (10**306): leave it as written
        return match.group(0)


def _words(number: str) -> str:
    try:
        # num2words writes "one thousand, two hundred"; the comma would make the narrator pause.
        return num2words(Decimal(number.replace(",", ""))).replace(",", "")
    except OverflowError:  # past num2words' range (10**306): leave the digits as written
        return number


class Variant(StrEnum):
    RULES = "rules"  # Readout's own rules; ElevenLabs normalization off
    API = "api"  # only Markdown and code removed; ElevenLabs normalization on


# Code rules run before strip_markdown, whose emphasis rule would turn `__init__` into "init".
RULES: list[Rule] = [
    replace_code_blocks,
    speak_inline_code,
    strip_markdown,
    speak_urls,
    speak_emails,
    speak_math,
    speak_numbers,
]
# The "api" variant only removes what ElevenLabs can't make sense of (Markdown and code) and
# leaves numbers, symbols, URLs and emails to ElevenLabs' own text normalization.
API_RULES: list[Rule] = [replace_code_blocks, speak_inline_code, strip_markdown]
_RULES_BY_VARIANT = {Variant.RULES: RULES, Variant.API: API_RULES}
# Part of every chunk's cache key: bump a version whenever its rules change, so old audio
# is never served for new text.
PREP_VERSIONS = {Variant.RULES: "rules-1", Variant.API: "api-1"}


def prepare_text(text: str, variant: Variant = Variant.RULES) -> str:
    """Apply the variant's rules in order and return the text to send for speech."""
    for rule in _RULES_BY_VARIANT[variant]:
        text = rule(text)
    return text


# --- Chunking ---------------------------------------------------------------------------------

MIN_CHUNK_CHARS = 200
MAX_CHUNK_CHARS = 800
MAX_DOCUMENT_CHARS = 10_000


class DocumentError(ValueError):
    """The document can't be turned into chunks."""


class EmptyDocument(DocumentError):
    pass


class DocumentTooLong(DocumentError):
    pass


class Chunk(BaseModel):
    model_config = ConfigDict(frozen=True)

    index: int
    source_text: str
    spoken_text: str
    previous_text: str | None
    next_text: str | None


_PARAGRAPH_BREAK = re.compile(r"\n[ \t]*\n")
# A sentence ends at . ! or ? followed by space and a capital, digit, quote or bracket, so
# "e.g. this" and "3.14" are never split.
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[A-Z0-9\"'(])")

type Piece = tuple[str, str]  # (source text, spoken text)


def chunk_document(text: str, variant: Variant = Variant.RULES) -> list[Chunk]:
    """Split a document into paragraph-sized chunks, each with its source and spoken text.

    Chunk lengths are measured on the spoken text: that is what costs credits and takes time to
    play. The document cap (MAX_DOCUMENT_CHARS) is checked on the pasted text, before any rule runs.
    """
    if len(text) > MAX_DOCUMENT_CHARS:
        raise DocumentTooLong(f"Documents are limited to {MAX_DOCUMENT_CHARS:,} characters.")
    pieces: list[Piece] = []
    for paragraph in _paragraphs(text):
        spoken = prepare_text(paragraph, variant)
        if not spoken:
            continue  # an image or a rule on its own: nothing to say
        if len(spoken) > MAX_CHUNK_CHARS:
            pieces.extend(_split_at_sentences(paragraph, variant))
        else:
            pieces.append((paragraph, spoken))
    if not pieces:
        raise EmptyDocument("The document has no text to read aloud.")
    pieces = _merge_short(pieces)
    spoken_texts = [spoken for _, spoken in pieces]
    return [
        Chunk(
            index=i,
            source_text=source,
            spoken_text=spoken,
            previous_text=spoken_texts[i - 1] if i > 0 else None,
            next_text=spoken_texts[i + 1] if i + 1 < len(pieces) else None,
        )
        for i, (source, spoken) in enumerate(pieces)
    ]


def _paragraphs(text: str) -> list[str]:
    """Split on blank lines, but keep each fenced code block whole: code has blank lines too."""
    parts: list[str] = []
    position = 0
    for block in _CODE_BLOCK.finditer(text):
        parts += _PARAGRAPH_BREAK.split(text[position : block.start()])
        parts.append(block.group(0))
        position = block.end()
    parts += _PARAGRAPH_BREAK.split(text[position:])
    return [part.strip() for part in parts if part.strip()]


def _split_at_sentences(paragraph: str, variant: Variant) -> list[Piece]:
    """Pack whole sentences into pieces of at most MAX_CHUNK_CHARS spoken characters."""
    groups: list[list[str]] = [[]]
    for sentence in _SENTENCE_END.split(paragraph):
        candidate = [*groups[-1], sentence]
        if groups[-1] and len(prepare_text(" ".join(candidate), variant)) > MAX_CHUNK_CHARS:
            groups.append([sentence])
        else:
            groups[-1] = candidate
    return [(" ".join(group), prepare_text(" ".join(group), variant)) for group in groups]


def _merge_short(pieces: list[Piece]) -> list[Piece]:
    """Merge a piece under MIN_CHUNK_CHARS into the next one (the last into the previous one),
    unless the result would pass MAX_CHUNK_CHARS."""
    merged: list[Piece] = []
    pending: Piece | None = None
    for piece in pieces:
        if pending is not None:
            joined = _join(pending, piece)
            if len(joined[1]) <= MAX_CHUNK_CHARS:
                piece = joined
            else:
                merged.append(pending)
            pending = None
        if len(piece[1]) < MIN_CHUNK_CHARS:
            pending = piece
        else:
            merged.append(piece)
    if pending is not None:
        if merged and len(_join(merged[-1], pending)[1]) <= MAX_CHUNK_CHARS:
            merged[-1] = _join(merged[-1], pending)
        else:
            merged.append(pending)
    return merged


def _join(first: Piece, second: Piece) -> Piece:
    return f"{first[0]}\n\n{second[0]}", f"{first[1]}\n\n{second[1]}"


# --- Variants (the A/B flag) ------------------------------------------------------------------


class PreparedDocument(BaseModel):
    model_config = ConfigDict(frozen=True)

    variant: Variant
    prep_version: str
    upstream_normalization: bool
    chunks: list[Chunk]


def prepare_document(text: str, variant: Variant = Variant.RULES) -> PreparedDocument:
    """The module's entry point: a document's chunks plus what the TTS call needs to know."""
    variant = Variant(variant)  # a plain "api" string would fail the `is` check below
    return PreparedDocument(
        variant=variant,
        prep_version=PREP_VERSIONS[variant],
        upstream_normalization=variant is Variant.API,
        chunks=chunk_document(text, variant),
    )
