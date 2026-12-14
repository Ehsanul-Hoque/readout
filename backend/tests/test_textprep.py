import time

import pytest

from app.textprep import prepare_text


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        pytest.param("# Big title", "Big title", id="h1"),
        pytest.param("### Small heading", "Small heading", id="h3"),
        pytest.param("**bold** and *italic*", "bold and italic", id="star-emphasis"),
        pytest.param("__bold__ and _italic_", "bold and italic", id="underscore-emphasis"),
        pytest.param("~~gone~~ text", "gone text", id="strikethrough"),
        pytest.param("- one\n- two\n* three", "one\ntwo\nthree", id="bullets"),
        pytest.param("1. first\n2. second", "first\nsecond", id="numbered-list"),
        pytest.param("> quoted words", "quoted words", id="blockquote"),
        pytest.param("Read [the docs](https://example.com/a) now", "Read the docs now", id="link"),
        pytest.param("See ![a diagram](img/d.png) below", "See below", id="image"),
        pytest.param("Before\n\n---\n\nAfter", "Before\n\nAfter", id="horizontal-rule"),
    ],
)
def test_markdown_syntax_is_not_spoken(written: str, spoken: str) -> None:
    assert prepare_text(written) == spoken


@pytest.mark.parametrize(
    "plain",
    [
        pytest.param("Just a plain sentence.", id="sentence"),
        pytest.param("First paragraph.\n\nSecond paragraph.", id="paragraphs-kept"),
        pytest.param("a snake_case_name in prose", id="underscores-inside-words"),
        pytest.param("a * b * c", id="lone-asterisk"),
    ],
)
def test_plain_text_is_unchanged(plain: str) -> None:
    assert prepare_text(plain) == plain


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        pytest.param(
            "Intro:\n\n```python\nfor i in range(3):\n    print(i)\n```\n\nAfter.",
            "Intro:\n\nCode sample skipped.\n\nAfter.",
            id="fenced-with-language",
        ),
        pytest.param("```\nx = 1\n```", "Code sample skipped.", id="fenced-no-language"),
        pytest.param("~~~\nx = 1\n~~~", "Code sample skipped.", id="tilde-fence"),
        pytest.param(
            "```\n# not a heading\n- not a list\n```",
            "Code sample skipped.",
            id="markdown-inside-fence-ignored",
        ),
        pytest.param("Start\n\n```js\nunclosed()", "Start\n\nCode sample skipped.", id="unclosed"),
    ],
)
def test_code_blocks_become_a_spoken_placeholder(written: str, spoken: str) -> None:
    assert prepare_text(written) == spoken


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        pytest.param("Set `max_size` first", "Set max size first", id="snake-case"),
        pytest.param("Call `client.stream` now", "Call client dot stream now", id="dotted"),
        pytest.param("Then `run()` it", "Then run it", id="call-parens-dropped"),
        pytest.param("Python calls `__init__`", "Python calls dunder init", id="dunder"),
        pytest.param("Check `x == 1` later", "Check x equals one later", id="expression-spoken"),
        pytest.param(
            "Set `timeout = 2.5` seconds",
            "Set timeout = two point five seconds",
            id="expression-keeps-decimal",
        ),
        pytest.param(
            "Use `MAX_SIZE` and `obj.method()`", "Use MAX SIZE and obj dot method", id="two-spans"
        ),
    ],
)
def test_inline_code_reads_naturally_without_backticks(written: str, spoken: str) -> None:
    assert prepare_text(written) == spoken


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        pytest.param("Code at https://github.com/user/repo", "Code at github dot com", id="path"),
        pytest.param("Visit www.example.org/page today", "Visit example dot org today", id="www"),
        pytest.param(
            "Docs: https://docs.python.org/3/library/re.html.",
            "Docs: docs dot python dot org.",
            id="sentence-end-period",
        ),
        pytest.param("(see http://localhost:8000/x)", "(see localhost)", id="port-and-parens"),
        pytest.param("https://a.io?x=1, then more", "a dot io, then more", id="query-then-comma"),
        pytest.param("Read [the guide](https://x.dev/g) first", "Read the guide first", id="link"),
        pytest.param(
            "Get ftp://files.example.com/pub/a.zip", "Get files dot example dot com", id="ftp"
        ),
        pytest.param(
            "Use wss://stream.example.io/v1 here", "Use stream dot example dot io here", id="wss"
        ),
        pytest.param(
            "Clone ssh://git@github.com:22/r.git", "Clone github dot com", id="user-and-port"
        ),
        pytest.param("Open FILE:///Users/me/notes.txt", "Open notes dot txt", id="no-host-file"),
        pytest.param("Use e.g. dotted.names here", "Use e.g. dotted.names here", id="not-a-url"),
    ],
)
def test_bare_urls_are_read_as_their_domain(written: str, spoken: str) -> None:
    assert prepare_text(written) == spoken


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        pytest.param(
            "Write to me@example.com today", "Write to me at example dot com today", id="simple"
        ),
        pytest.param("first.last@mail.co.uk", "first dot last at mail dot co dot uk", id="dots"),
        pytest.param("Ask a_b-c+d@x.io.", "Ask a b-c+d at x dot io.", id="symbols-and-period"),
        pytest.param("mailto:hi@team.dev", "hi at team dot dev", id="mailto"),
        pytest.param("Ping @dev.team now", "Ping @dev.team now", id="handle-not-email"),
    ],
)
def test_emails_are_spoken(written: str, spoken: str) -> None:
    assert prepare_text(written) == spoken


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        pytest.param("It runs in O(n) time", "It runs in O of n time", id="big-o"),
        pytest.param("Sorting is O(n log n)", "Sorting is O of n log n", id="big-o-n-log-n"),
        pytest.param("Lookup is O(1)", "Lookup is O of one", id="big-o-constant"),
        pytest.param("Naive is O(n^2)", "Naive is O of n squared", id="big-o-squared"),
        pytest.param("n^2 and n^3", "n squared and n cubed", id="square-cube"),
        pytest.param("2^10 bytes", "two to the power of ten bytes", id="power"),
        pytest.param("if a == b", "if a equals b", id="equals"),
        pytest.param(
            "a != b and c ≠ d", "a is not equal to b and c is not equal to d", id="not-equal"
        ),
        pytest.param(
            "x <= y, x ≤ y",
            "x is less than or equal to y, x is less than or equal to y",
            id="less-equal",
        ),
        pytest.param(
            "x >= y, x ≥ y",
            "x is greater than or equal to y, x is greater than or equal to y",
            id="greater-equal",
        ),
        pytest.param("input -> output → result", "input to output to result", id="arrows"),
        pytest.param("Save 50% now", "Save fifty percent now", id="percent"),
        pytest.param("Tom & Jerry", "Tom and Jerry", id="ampersand"),
        pytest.param("Call FOO(n) or Option(n)", "Call FOO(n) or Option(n)", id="not-big-o"),
    ],
)
def test_math_and_symbols_are_read_as_words(written: str, spoken: str) -> None:
    assert prepare_text(written) == spoken


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        pytest.param("It took 42 tries", "It took forty-two tries", id="cardinal"),
        pytest.param(
            "We sold 1,234 copies",
            "We sold one thousand two hundred and thirty-four copies",
            id="thousands-separator",
        ),
        pytest.param("Pi is 3.14", "Pi is three point one four", id="decimal"),
        pytest.param(
            "Born in 1999, since 2026",
            "Born in nineteen ninety-nine, since twenty twenty-six",
            id="years-after-year-words",
        ),
        pytest.param("Only 2048 bytes", "Only two thousand and forty-eight bytes", id="not-a-year"),
        pytest.param("The 1st, 2nd and 21st", "The first, second and twenty-first", id="ordinals"),
        pytest.param(
            "Upgrade to v2.5 today", "Upgrade to version two point five today", id="v-version"
        ),
        pytest.param(
            "Release 1.2.3 is out", "Release one point two point three is out", id="dotted-version"
        ),
        pytest.param("Store it in s3 as mp3", "Store it in s3 as mp3", id="digits-inside-words"),
    ],
)
def test_numbers_are_spoken_as_words(written: str, spoken: str) -> None:
    assert prepare_text(written) == spoken


@pytest.mark.parametrize(
    "written",
    [
        pytest.param("Its digits: " + "9" * 400, id="cardinal"),
        pytest.param("The " + "9" * 400 + "th try", id="ordinal"),
    ],
)
def test_number_too_long_for_words_is_left_as_written(written: str) -> None:
    assert prepare_text(written) == written


def test_url_and_email_rules_stay_fast_on_a_crafted_paste() -> None:
    # "a.a.a. ... @" with no domain: a match attempt from every position would rescan the whole run.
    crafted = ("a." * 5000 + "@")[:10_000]

    started = time.perf_counter()
    prepare_text(crafted)

    assert time.perf_counter() - started < 0.1  # ~0.005 s when linear; 0.3-1.2 s when not


@pytest.mark.parametrize(
    ("written", "spoken"),
    [
        pytest.param(
            "from 2020-2024", "from twenty twenty to twenty twenty-four", id="year-range-after-word"
        ),
        pytest.param(
            "The 2020\u20132024 plan",
            "The twenty twenty to twenty twenty-four plan",
            id="en-dash-range",
        ),
        pytest.param(
            "1999 - 2005", "nineteen ninety-nine to two thousand and five", id="spaced-range"
        ),
        pytest.param("It fell to -5 degrees", "It fell to minus five degrees", id="minus"),
        pytest.param(
            "-3.5 and (\u22122)", "minus three point five and (minus two)", id="minus-decimal"
        ),
        pytest.param("a well-known x-5 key", "a well-known x-five key", id="hyphen-in-word"),
    ],
)
def test_year_ranges_and_minus_signs(written: str, spoken: str) -> None:
    assert prepare_text(written) == spoken


def test_phone_like_number_is_neither_a_range_nor_negative() -> None:
    spoken = prepare_text("call 555-1234 today")

    assert " to " not in spoken
    assert "minus" not in spoken
