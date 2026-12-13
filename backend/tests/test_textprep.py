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
        pytest.param("2 * 3 is six", id="lone-asterisk"),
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
        pytest.param("Check `x == 1` later", "Check x == 1 later", id="expression-unquoted"),
        pytest.param(
            "Set `timeout = 2.5` seconds",
            "Set timeout = 2.5 seconds",
            id="expression-keeps-decimal",
        ),
        pytest.param(
            "Use `MAX_SIZE` and `obj.method()`", "Use MAX SIZE and obj dot method", id="two-spans"
        ),
    ],
)
def test_inline_code_reads_naturally_without_backticks(written: str, spoken: str) -> None:
    assert prepare_text(written) == spoken
