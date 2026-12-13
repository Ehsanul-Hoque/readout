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
