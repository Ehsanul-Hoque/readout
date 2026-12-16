import asyncio

import pytest

from app.eleven import (
    FAKE_SPEECH,
    FakeElevenLabs,
    InvalidKey,
    OutOfCredits,
    UpstreamError,
)
from app.store import ChunkSpec

SPEC = ChunkSpec(
    spoken_text="Hello there.",
    voice_id="nPczCjzI2devNBz1zQrb",
    model_id="eleven_multilingual_v2",
    voice_settings={"stability": 0.5},
    prep_version="rules-1",
    upstream_normalization=False,
)


async def collect(fake: FakeElevenLabs, key: str = "sk_test") -> list[bytes]:
    return [piece async for piece in fake.stream_speech(SPEC, key)]


def test_bundled_speech_is_a_real_mp3() -> None:
    audio = FAKE_SPEECH.read_bytes()

    assert len(audio) > 4096  # long enough to arrive in several pieces
    assert audio[0] == 0xFF and audio[1] & 0xE0 == 0xE0  # starts with an MP3 frame header


async def test_fake_streams_the_bundled_mp3_in_several_pieces() -> None:
    pieces = await collect(FakeElevenLabs())

    assert len(pieces) > 1
    assert b"".join(pieces) == FAKE_SPEECH.read_bytes()


async def test_fake_counts_each_generation() -> None:
    fake = FakeElevenLabs(audio=b"x" * 10)

    await collect(fake)
    await collect(fake)

    assert fake.calls == 2


async def test_fake_can_fail_mid_stream() -> None:
    fake = FakeElevenLabs(audio=b"abcdef", piece_size=2, fail_after=1, error=UpstreamError("gone"))
    received: list[bytes] = []

    with pytest.raises(UpstreamError):
        async for piece in fake.stream_speech(SPEC, "sk_test"):
            received.append(piece)

    assert received == [b"ab"]


async def test_fake_can_fail_before_the_first_byte() -> None:
    fake = FakeElevenLabs(fail_after=0, error=OutOfCredits("no credits"))

    with pytest.raises(OutOfCredits):
        await collect(fake)


async def test_fake_rejects_keys_it_was_told_are_invalid() -> None:
    fake = FakeElevenLabs(invalid_keys=frozenset({"sk_bad"}))

    with pytest.raises(InvalidKey):
        await collect(fake, key="sk_bad")
    with pytest.raises(InvalidKey):
        await fake.subscription("sk_bad")
    assert fake.calls == 0  # a rejected key is not a generation


async def test_fake_subscription_reports_fixed_credits() -> None:
    subscription = await FakeElevenLabs().subscription("sk_test")

    assert subscription.valid is True
    assert subscription.remaining_credits == 10_000
    assert subscription.resets_at is not None


async def test_fake_records_how_many_generations_overlapped() -> None:
    fake = FakeElevenLabs(delay=0.001)

    await asyncio.gather(collect(fake), collect(fake), collect(fake))
    await collect(fake)

    assert fake.peak == 3
    assert fake.active == 0


async def test_fake_reports_a_cost_per_character_rounded_up() -> None:
    speech = FakeElevenLabs(cost_per_char=0.4).stream_speech(SPEC, "sk_test")

    await anext(speech)

    assert speech.cost == 5  # 12 characters at 0.4 is 4.8


async def test_fake_can_report_no_cost() -> None:
    speech = FakeElevenLabs(cost_per_char=None).stream_speech(SPEC, "sk_test")

    await anext(speech)

    assert speech.cost is None
