from app.textprep import Variant, chunk_document, prepare_document

TEXT = (
    "## Results\n\n"
    "In 2026 the `max_size` check costs 50% less: see https://example.com/report for "
    "O(n) details, or write to team@example.com. This sentence pads the paragraph out a bit."
)


def spoken(text: str, variant: Variant) -> str:
    return "\n\n".join(c.spoken_text for c in prepare_document(text, variant).chunks)


def test_rules_variant_applies_every_rule() -> None:
    text = spoken(TEXT, Variant.RULES)

    assert "twenty twenty-six" in text
    assert "max size" in text
    assert "fifty percent" in text
    assert "example dot com" in text
    assert "O of n" in text
    assert "team at example dot com" in text


def test_api_variant_leaves_normalization_to_elevenlabs() -> None:
    text = spoken(TEXT, Variant.API)

    assert text.startswith("Results\n\n")  # Markdown still removed
    assert "`" not in text  # code still removed
    assert "2026" in text
    assert "50%" in text
    assert "https://example.com/report" in text
    assert "O(n)" in text
    assert "team@example.com" in text


def test_each_variant_has_its_own_prep_version() -> None:
    rules, api = prepare_document(TEXT, Variant.RULES), prepare_document(TEXT, Variant.API)

    assert rules.prep_version == "rules-1"
    assert api.prep_version == "api-1"


def test_only_the_api_variant_asks_elevenlabs_to_normalize() -> None:
    assert prepare_document(TEXT, Variant.RULES).upstream_normalization is False
    assert prepare_document(TEXT, Variant.API).upstream_normalization is True


def test_rules_is_the_default_variant() -> None:
    document = prepare_document(TEXT)

    assert document.variant is Variant.RULES
    assert document.chunks == chunk_document(TEXT)


def test_variant_reaches_sentence_splitting_of_long_paragraphs() -> None:
    long = " ".join(f"Step {n} of the guide costs 50% more." for n in range(1, 40))

    chunks = prepare_document(long, Variant.API).chunks

    assert len(chunks) > 1
    assert all("50%" in c.spoken_text for c in chunks)


def test_variant_can_be_given_as_a_string() -> None:
    document = prepare_document(TEXT, "api")

    assert document.variant is Variant.API
    assert document.prep_version == "api-1"
    assert document.upstream_normalization is True
