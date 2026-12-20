import asyncio
import inspect
import re
from collections.abc import AsyncIterator, Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

import boto3
import pytest
from botocore.exceptions import ClientError
from botocore.stub import Stubber
from freezegun import freeze_time
from moto import mock_aws

from app.store import AudioStore, ChunkSpec, DiskStore, R2Store, chunk_key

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


# --- ChunkSpec, and the stores (every test runs on DiskStore and R2Store) -------------------

SPEC = ChunkSpec(
    spoken_text="Hello there.",
    voice_id="nPczCjzI2devNBz1zQrb",
    model_id="eleven_multilingual_v2",
    voice_settings={"stability": 0.5, "similarity_boost": 0.75, "use_speaker_boost": True},
    prep_version="rules-1",
    upstream_normalization=False,
    previous_text="Before.",
    next_text="After.",
)
AUDIO = bytes(range(256)) * 40  # 10,240 bytes of fake MP3


async def pieces(*parts: bytes, fail_after: int | None = None) -> AsyncIterator[bytes]:
    for n, part in enumerate(parts):
        if fail_after is not None and n == fail_after:
            raise ConnectionError("upstream dropped")
        yield part


BUCKET = "readout-test"


@pytest.fixture
def s3() -> Iterator[object]:
    """An S3 client on moto's in-memory stand-in for R2, with an empty bucket."""
    with mock_aws():
        client = boto3.client("s3", region_name="us-east-1")
        client.create_bucket(Bucket=BUCKET)
        yield client


@pytest.fixture(params=["disk", "r2"])
def store(request: pytest.FixtureRequest, tmp_path: Path) -> AudioStore:
    # Every store test runs against both stores, so R2 can't behave differently from the disk.
    if request.param == "disk":
        return DiskStore(tmp_path)
    return R2Store(request.getfixturevalue("s3"), BUCKET)


def leftovers(store: AudioStore, tmp_path: Path) -> list[str]:
    """Everything the store holds: files under the disk store's folder, or objects in the bucket."""
    if isinstance(store, DiskStore):
        return [str(p) for p in tmp_path.rglob("*") if p.is_file()]
    listing = store.client.list_objects_v2(Bucket=BUCKET)
    return [item["Key"] for item in listing.get("Contents", [])]


def test_spec_key_is_the_chunk_key_of_its_sound_inputs() -> None:
    expected = chunk_key(**BASE)

    assert SPEC.key == expected
    assert SPEC.model_copy(update={"previous_text": "Other."}).key == expected


async def test_spec_round_trips(store: AudioStore) -> None:
    await store.put_spec(SPEC)

    assert await store.get_spec(SPEC.key) == SPEC


async def test_unknown_key_has_no_spec_and_no_audio(store: AudioStore) -> None:
    assert await store.get_spec("0123456789abcdef") is None
    assert await store.audio_size("0123456789abcdef") is None


async def test_putting_a_spec_twice_is_harmless(store: AudioStore) -> None:
    await store.put_spec(SPEC)
    await store.put_spec(SPEC)

    assert await store.get_spec(SPEC.key) == SPEC


async def test_written_audio_reads_back_whole_and_in_ranges(store: AudioStore) -> None:
    await store.write_audio(SPEC.key, pieces(AUDIO[:4000], AUDIO[4000:]))

    assert await store.audio_size(SPEC.key) == len(AUDIO)
    assert await store.read_audio(SPEC.key) == AUDIO
    assert await store.read_audio(SPEC.key, 100, 200) == AUDIO[100:200]
    assert await store.read_audio(SPEC.key, 10_000) == AUDIO[10_000:]
    assert await store.read_audio(SPEC.key, 100, 100) == b""


async def test_aborted_write_leaves_nothing_behind(store: AudioStore, tmp_path: Path) -> None:
    with pytest.raises(ConnectionError):
        await store.write_audio(SPEC.key, pieces(AUDIO[:4000], AUDIO[4000:], fail_after=1))

    assert await store.audio_size(SPEC.key) is None
    assert await asyncio.to_thread(leftovers, store, tmp_path) == []


@pytest.mark.parametrize(
    "bad_key", ["../../etc/passwd", "0123456789ABCDEF", "abc", "0123456789abcdef0"]
)
async def test_keys_that_are_not_16_lowercase_hex_are_refused(
    store: AudioStore, bad_key: str
) -> None:
    with pytest.raises(ValueError):
        await store.get_spec(bad_key)
    with pytest.raises(ValueError):
        await store.audio_size(bad_key)
    with pytest.raises(ValueError):
        await store.read_audio(bad_key)
    with pytest.raises(ValueError):
        await store.write_audio(bad_key, pieces(AUDIO))


async def test_audio_is_invisible_until_the_last_piece_arrives(store: AudioStore) -> None:
    seen_mid_stream: list[int | None] = []

    async def watched() -> AsyncIterator[bytes]:
        yield AUDIO[:4000]
        seen_mid_stream.append(await store.audio_size(SPEC.key))  # a reader arriving mid-write
        yield AUDIO[4000:]

    await store.write_audio(SPEC.key, watched())

    assert seen_mid_stream == [None]
    assert await store.audio_size(SPEC.key) == len(AUDIO)


def test_integer_and_float_settings_give_the_same_key() -> None:
    as_int = {**BASE, "voice_settings": {"stability": 1, "similarity_boost": 0}}
    as_float = {**BASE, "voice_settings": {"stability": 1.0, "similarity_boost": 0.0}}

    assert chunk_key(**as_int) == chunk_key(**as_float)


def test_spec_key_matches_chunk_key_for_integer_settings() -> None:
    raw = {"stability": 1, "use_speaker_boost": True}
    spec = ChunkSpec.model_validate({**SPEC.model_dump(), "voice_settings": raw})

    assert spec.key == chunk_key(
        spoken_text=SPEC.spoken_text,
        voice_id=SPEC.voice_id,
        model_id=SPEC.model_id,
        voice_settings=raw,
        prep_version=SPEC.prep_version,
    )


def test_booleans_are_not_treated_as_numbers() -> None:
    as_bool = {**BASE, "voice_settings": {"use_speaker_boost": True}}
    as_number = {**BASE, "voice_settings": {"use_speaker_boost": 1}}

    assert chunk_key(**as_bool) != chunk_key(**as_number)


# --- R2 only: audio is never older than its spec ---------------------------------------------


def last_modified(s3: Any, name: str) -> datetime:
    return s3.head_object(Bucket=BUCKET, Key=name)["LastModified"]


async def test_writing_a_spec_refreshes_the_age_of_its_existing_audio(s3: Any) -> None:
    # R2 expires objects by their last write. Without this, audio could expire while a spec
    # written later lives on, and the next play would generate (and charge) a chunk the app
    # shows as cached.
    store = R2Store(s3, BUCKET)
    with freeze_time("2026-01-01") as clock:
        await store.write_audio(SPEC.key, pieces(AUDIO))
        clock.move_to("2026-03-01")
        await store.put_spec(SPEC)

    audio = last_modified(s3, f"audio/{SPEC.key}.mp3")
    assert audio >= last_modified(s3, f"specs/{SPEC.key}.json")
    assert await store.read_audio(SPEC.key) == AUDIO


async def test_writing_a_spec_without_audio_creates_no_audio(s3: Any) -> None:
    store = R2Store(s3, BUCKET)

    await store.put_spec(SPEC)

    assert await store.audio_size(SPEC.key) is None


async def test_s3_errors_other_than_not_found_are_not_read_as_missing(s3: Any) -> None:
    # Missing audio with a spec present means "generate": reading a refused or failed request
    # as missing would charge again for a chunk that is already cached.
    store = R2Store(s3, BUCKET)
    with Stubber(s3) as stub:
        stub.add_client_error("head_object", "403", http_status_code=403)
        stub.add_client_error("get_object", "InternalError", http_status_code=500)

        with pytest.raises(ClientError):
            await store.audio_size(SPEC.key)
        with pytest.raises(ClientError):
            await store.get_spec(SPEC.key)


async def test_reading_audio_that_is_not_there_raises(store: AudioStore) -> None:
    # The server sends Content-Length from audio_size before it reads; if the audio vanishes in
    # between (an expiry), empty bytes would break that promise silently, so the read must fail.
    with pytest.raises(FileNotFoundError):
        await store.read_audio(SPEC.key)


async def test_a_failed_audio_refresh_writes_no_spec(
    s3: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The refresh runs before the spec is written: if it fails, no spec newer than its audio
    # can exist, so the audio can never expire while the spec still says "generate me".
    store = R2Store(s3, BUCKET)
    await store.write_audio(SPEC.key, pieces(AUDIO))

    def refused(**_: object) -> None:
        raise ClientError({"Error": {"Code": "InternalError"}}, "CopyObject")

    monkeypatch.setattr(s3, "copy_object", refused)
    with pytest.raises(ClientError):
        await store.put_spec(SPEC)

    assert await store.get_spec(SPEC.key) is None


async def test_objects_carry_their_content_type_through_a_refresh(s3: Any) -> None:
    # A copy with MetadataDirective=REPLACE drops anything it isn't given, the type included.
    store = R2Store(s3, BUCKET)
    await store.write_audio(SPEC.key, pieces(AUDIO))
    written = s3.head_object(Bucket=BUCKET, Key=f"audio/{SPEC.key}.mp3")["ContentType"]

    await store.put_spec(SPEC)

    refreshed = s3.head_object(Bucket=BUCKET, Key=f"audio/{SPEC.key}.mp3")["ContentType"]
    spec = s3.head_object(Bucket=BUCKET, Key=f"specs/{SPEC.key}.json")["ContentType"]
    assert (written, refreshed, spec) == ("audio/mpeg", "audio/mpeg", "application/json")
