import pytest

from app.textprep import (
    MAX_CHUNK_CHARS,
    MAX_DOCUMENT_CHARS,
    MIN_CHUNK_CHARS,
    DocumentTooLong,
    EmptyDocument,
    chunk_document,
)


def paragraph(topic: str, sentences: int) -> str:
    """A plain paragraph of about 45 characters per sentence, with no text-prep changes."""
    return " ".join(f"This sentence talks about {topic} again." for _ in range(sentences))


def test_each_paragraph_becomes_a_chunk() -> None:
    first, second = paragraph("apples", 6), paragraph("rivers", 6)

    chunks = chunk_document(f"{first}\n\n{second}")

    assert [c.source_text for c in chunks] == [first, second]
    assert [c.index for c in chunks] == [0, 1]


def test_chunk_keeps_source_and_spoken_text() -> None:
    source = "## Setup\n\n" + paragraph("setup", 5) + " It costs 50% less."

    (chunk,) = chunk_document(source)

    assert chunk.source_text == source
    assert (
        chunk.spoken_text == "Setup\n\n" + paragraph("setup", 5) + " It costs fifty percent less."
    )


def test_short_paragraph_merges_into_the_next() -> None:
    title, body = "A short title.", paragraph("bodies", 8)

    chunks = chunk_document(f"{title}\n\n{body}")

    assert len(chunks) == 1
    assert chunks[0].source_text == f"{title}\n\n{body}"


def test_short_last_paragraph_merges_into_the_previous() -> None:
    body, ending = paragraph("bodies", 8), "The end."

    chunks = chunk_document(f"{body}\n\n{ending}")

    assert [c.source_text for c in chunks] == [f"{body}\n\n{ending}"]


def test_long_paragraph_splits_at_sentence_ends() -> None:
    long = paragraph("oceans", 40)  # ~1,800 characters

    chunks = chunk_document(long)

    assert len(chunks) > 1
    assert all(len(c.spoken_text) <= MAX_CHUNK_CHARS for c in chunks)
    assert all(c.spoken_text.endswith("again.") for c in chunks)
    assert " ".join(c.source_text for c in chunks) == long


def test_no_chunk_is_shorter_than_the_minimum_when_it_could_merge() -> None:
    text = "\n\n".join(["Tiny.", paragraph("a", 6), "Small.", paragraph("b", 6), "Last."])

    chunks = chunk_document(text)

    assert all(len(c.spoken_text) >= MIN_CHUNK_CHARS for c in chunks)


def test_neighbours_spoken_text_is_attached() -> None:
    texts = [paragraph(t, 6) for t in ("one", "two", "three")]

    chunks = chunk_document("\n\n".join(texts))

    assert [c.previous_text for c in chunks] == [None, chunks[0].spoken_text, chunks[1].spoken_text]
    assert [c.next_text for c in chunks] == [chunks[1].spoken_text, chunks[2].spoken_text, None]


def test_editing_one_paragraph_leaves_the_others_unchanged() -> None:
    before = [paragraph(t, 6) for t in ("red", "green", "blue")]
    after = [before[0], paragraph("purple", 7), before[2]]

    old, new = chunk_document("\n\n".join(before)), chunk_document("\n\n".join(after))

    assert new[0].spoken_text == old[0].spoken_text
    assert new[1].spoken_text != old[1].spoken_text
    assert new[2].spoken_text == old[2].spoken_text


def test_code_block_with_blank_lines_stays_one_piece() -> None:
    code = "```python\ndef a():\n    pass\n\n\ndef b():\n    pass\n```"
    text = f"{paragraph('code', 6)}\n\n{code}\n\n{paragraph('after', 6)}"

    spoken = " ".join(c.spoken_text for c in chunk_document(text))

    assert spoken.count("Code sample skipped.") == 1
    assert "def" not in spoken


def test_paragraph_with_nothing_to_say_is_dropped() -> None:
    text = f"{paragraph('x', 6)}\n\n![diagram](d.png)\n\n---\n\n{paragraph('y', 6)}"

    chunks = chunk_document(text)

    assert len(chunks) == 2
    assert all(c.spoken_text for c in chunks)


@pytest.mark.parametrize("text", ["", "   \n\n  ", "![only an image](i.png)"])
def test_document_with_nothing_to_say_is_rejected(text: str) -> None:
    with pytest.raises(EmptyDocument):
        chunk_document(text)


def test_document_over_the_cap_is_rejected() -> None:
    with pytest.raises(DocumentTooLong):
        chunk_document("a" * (MAX_DOCUMENT_CHARS + 1))


def test_document_at_the_cap_is_accepted() -> None:
    sentences = paragraph("cap", MAX_DOCUMENT_CHARS // 30)  # comfortably longer than the cap
    text = sentences[:MAX_DOCUMENT_CHARS]
    assert len(text) == MAX_DOCUMENT_CHARS

    assert chunk_document(text)


def test_merging_never_makes_a_chunk_longer_than_the_maximum() -> None:
    body = paragraph("limits", 1)
    while len(body) + len(" " + paragraph("limits", 1)) <= MAX_CHUNK_CHARS:
        body += " " + paragraph("limits", 1)
    title = "A short title"
    while len(title) + len("\n\n") + len(body) <= MAX_CHUNK_CHARS:
        title += " more"  # just long enough that title + body would pass the maximum
    assert len(title) < MIN_CHUNK_CHARS

    chunks = chunk_document(f"{title}.\n\n{body}")

    assert [c.source_text for c in chunks] == [f"{title}.", body]
