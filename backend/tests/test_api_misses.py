from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI

from app.config import Settings
from app.eleven import (
    FAKE_SPEECH,
    ElevenLabsError,
    FakeElevenLabs,
    InvalidKey,
    OutOfCredits,
    RateLimited,
    UpstreamError,
)
from app.main import create_app
from app.store import DiskStore

BRIAN = "nPczCjzI2devNBz1zQrb"
SECRET = "sk_" + "7" * 48
KEY = {"X-ElevenLabs-Key": SECRET}
AUDIO = FAKE_SPEECH.read_bytes()
FIRST = "The first paragraph talks about streaming audio. " * 6
SECOND = "The second paragraph is about caching what was paid for. " * 6


async def two_chunks(client: httpx.AsyncClient) -> list[dict]:
    body = {"text": f"{FIRST.strip()}\n\n{SECOND.strip()}", "voice_id": BRIAN}
    return (await client.post("/v1/documents", json=body, headers=KEY)).json()["chunks"]


async def test_miss_streams_fresh_audio_and_reports_its_cost(
    client: httpx.AsyncClient, fake: FakeElevenLabs
) -> None:
    _, chunk = await two_chunks(client)

    response = await client.get(chunk["url"], headers=KEY)

    assert response.status_code == 200
    assert response.content == AUDIO
    assert response.headers["content-type"] == "audio/mpeg"
    assert response.headers["x-readout-cache"] == "miss"
    assert response.headers["x-readout-credits"] == str(chunk["chars"])
    assert fake.calls == 1


async def test_miss_is_cached_so_the_next_request_is_a_free_hit(
    client: httpx.AsyncClient, fake: FakeElevenLabs
) -> None:
    _, chunk = await two_chunks(client)
    await client.get(chunk["url"], headers=KEY)

    again = await client.get(chunk["url"])  # no key needed any more

    assert again.status_code == 200
    assert again.headers["x-readout-cache"] == "hit"
    assert again.content == AUDIO
    assert fake.calls == 1


async def test_miss_generates_from_the_stored_spec_with_the_callers_key(
    client: httpx.AsyncClient, api: FastAPI, fake: FakeElevenLabs
) -> None:
    first, second = await two_chunks(client)

    await client.get(second["url"], headers=KEY)

    ((spec, key),) = fake.requests
    assert spec == await api.state.store.get_spec(second["hash"])
    assert spec.previous_text == first["spoken_text"]
    assert key == SECRET


async def test_local_fallback_key_pays_for_a_miss(tmp_path: Path) -> None:
    fake = FakeElevenLabs()
    settings = Settings(store_dir=tmp_path, elevenlabs_key="sk_" + "1" * 48)
    api = create_app(settings, DiskStore(tmp_path), fake)
    transport = httpx.ASGITransport(app=api, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        _, chunk = await two_chunks(client)

        response = await client.get(chunk["url"])

    assert response.status_code == 200
    assert fake.requests[0][1] == "sk_" + "1" * 48


def failing_client(tmp_path: Path, fake: FakeElevenLabs) -> tuple[FastAPI, httpx.AsyncClient]:
    api = create_app(Settings(store_dir=tmp_path), DiskStore(tmp_path), fake)
    transport = httpx.ASGITransport(app=api, raise_app_exceptions=False)
    return api, httpx.AsyncClient(transport=transport, base_url="http://test")


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (InvalidKey("invalid API key"), 401),
        (OutOfCredits("quota"), 402),
        (RateLimited("busy"), 429),
        (UpstreamError("ElevenLabs returned 500"), 502),
    ],
)
async def test_failure_before_the_first_byte_is_a_json_error(
    tmp_path: Path, error: ElevenLabsError, status: int
) -> None:
    api, client = failing_client(tmp_path, FakeElevenLabs(fail_after=0, error=error))
    async with client:
        _, chunk = await two_chunks(client)

        response = await client.get(chunk["url"], headers=KEY)

    assert response.status_code == status
    assert response.headers["content-type"] == "application/json"
    assert response.json()["detail"]
    assert SECRET not in response.text
    assert await api.state.store.audio_size(chunk["hash"]) is None


async def test_key_rejected_by_elevenlabs_is_unauthorized(tmp_path: Path) -> None:
    _, client = failing_client(tmp_path, FakeElevenLabs(invalid_keys=frozenset({SECRET})))
    async with client:
        _, chunk = await two_chunks(client)

        response = await client.get(chunk["url"], headers=KEY)

    assert response.status_code == 401


async def test_failure_mid_stream_cuts_the_response_and_caches_nothing(tmp_path: Path) -> None:
    fake = FakeElevenLabs(piece_size=1024, fail_after=3)
    api, client = failing_client(tmp_path, fake)
    async with client:
        _, chunk = await two_chunks(client)

        response = await client.get(chunk["url"], headers=KEY)
        retry = await client.get(chunk["url"], headers=KEY)

    assert response.status_code == 200  # the status line went out with the first piece
    assert response.content == AUDIO[: 3 * 1024]
    assert await api.state.store.audio_size(chunk["hash"]) is None
    assert retry.headers["x-readout-cache"] == "miss"
    assert fake.calls == 2


async def test_empty_upstream_stream_is_a_bad_gateway(tmp_path: Path) -> None:
    api, client = failing_client(tmp_path, FakeElevenLabs(audio=b""))
    async with client:
        _, chunk = await two_chunks(client)

        response = await client.get(chunk["url"], headers=KEY)

    assert response.status_code == 502
    assert await api.state.store.audio_size(chunk["hash"]) is None
