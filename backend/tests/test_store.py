import inspect
import re

import pytest

from app.store import chunk_key

BASE = {
    "spoken_text": "Hello there.",
    "voice_id": "nPczCjzI2devNBz1zQrb",
    "model_id": "eleven_multilingual_v2",
    "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "use_speaker_boost": True},
    "prep_version": "rules-1",
}


def test_key_is_16_lowercase_hex_characters() -> None:
    assert re.fullmatch(r"[0-9a-f]{16}", chunk_key(**BASE))


def test_same_inputs_give_the_same_key() -> None:
    assert chunk_key(**BASE) == chunk_key(**dict(BASE))


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("spoken_text", "Hello there!"),
        ("voice_id", "cjVigY5qzO86Huf0OWal"),
        ("model_id", "eleven_flash_v2_5"),
        ("voice_settings", {**BASE["voice_settings"], "stability": 0.6}),
        ("prep_version", "rules-2"),
    ],
)
def test_changing_any_input_changes_the_key(field: str, value: object) -> None:
    assert chunk_key(**{**BASE, field: value}) != chunk_key(**BASE)


def test_voice_settings_order_does_not_matter() -> None:
    reordered = dict(reversed(list(BASE["voice_settings"].items())))

    assert chunk_key(**{**BASE, "voice_settings": reordered}) == chunk_key(**BASE)


def test_inputs_are_split_unambiguously() -> None:
    # Joining fields with a separator would let these two collide; a structured encoding can't.
    a = chunk_key(**{**BASE, "spoken_text": "a|b", "voice_id": "c"})
    b = chunk_key(**{**BASE, "spoken_text": "a", "voice_id": "b|c"})

    assert a != b


def test_neighbour_text_and_playback_speed_are_not_inputs() -> None:
    # Editing a paragraph must not invalidate its neighbours' audio, and speed is applied on
    # the phone, so neither may be part of the key.
    assert set(inspect.signature(chunk_key).parameters) == set(BASE)


def test_key_format_is_pinned() -> None:
    # Changing the encoding orphans every cached chunk: a failure here means a cache-busting change.
    assert chunk_key(**BASE) == KNOWN_KEY


KNOWN_KEY = "0894611e30a46317"  # pinned 2026-12-14; it may only change on purpose
