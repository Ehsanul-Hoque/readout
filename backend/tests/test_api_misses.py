import math

import httpx
import pytest
from conftest import BuildApp
from fastapi import FastAPI

from app.eleven import (
    FAKE_SPEECH,
    ElevenLabsError,
    FakeElevenLabs,
    InvalidKey,
    OutOfCredits,
    RateLimited,
    UpstreamError,
)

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


async def test_local_fallback_key_pays_for_a_miss(build_app: BuildApp) -> None:
    fake = FakeElevenLabs()
    _, client = build_app(fake, elevenlabs_key="sk_" + "1" * 48)
    _, chunk = await two_chunks(client)

    response = await client.get(chunk["url"])

    assert response.status_code == 200
    assert fake.requests[0][1] == "sk_" + "1" * 48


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
    build_app: BuildApp, error: ElevenLabsError, status: int
) -> None:
    api, client = build_app(FakeElevenLabs(fail_after=0, error=error))
    _, chunk = await two_chunks(client)

    response = await client.get(chunk["url"], headers=KEY)

    assert response.status_code == status
    assert response.headers["content-type"] == "application/json"
    assert response.json()["detail"]
    assert SECRET not in response.text
    assert await api.state.store.audio_size(chunk["hash"]) is None


async def test_key_rejected_by_elevenlabs_is_unauthorized(build_app: BuildApp) -> None:
    _, client = build_app(FakeElevenLabs(invalid_keys=frozenset({SECRET})))
    _, chunk = await two_chunks(client)

    response = await client.get(chunk["url"], headers=KEY)

    assert response.status_code == 401


async def test_failure_mid_stream_cuts_the_response_and_caches_nothing(build_app: BuildApp) -> None:
    fake = FakeElevenLabs(piece_size=1024, fail_after=3)
    api, client = build_app(fake)
    _, chunk = await two_chunks(client)

    response = await client.get(chunk["url"], headers=KEY)
    retry = await client.get(chunk["url"], headers=KEY)

    assert response.status_code == 200  # the status line went out with the first piece
    assert response.content == AUDIO[: 3 * 1024]
    assert await api.state.store.audio_size(chunk["hash"]) is None
    assert retry.headers["x-readout-cache"] == "miss"
    assert fake.calls == 2


async def test_empty_upstream_stream_is_a_bad_gateway(build_app: BuildApp) -> None:
    api, client = build_app(FakeElevenLabs(audio=b""))
    _, chunk = await two_chunks(client)

    response = await client.get(chunk["url"], headers=KEY)

    assert response.status_code == 502
    assert await api.state.store.audio_size(chunk["hash"]) is None


async def test_miss_reports_what_elevenlabs_charged(build_app: BuildApp) -> None:
    # This account's real rate: about 0.4 credits a character (TASK-025), not the listed 1.
    _, client = build_app(FakeElevenLabs(cost_per_char=0.4))
    _, chunk = await two_chunks(client)

    response = await client.get(chunk["url"], headers=KEY)

    assert response.headers["x-readout-credits"] == str(math.ceil(chunk["chars"] * 0.4))


async def test_miss_without_a_reported_cost_counts_the_characters(build_app: BuildApp) -> None:
    _, client = build_app(FakeElevenLabs(cost_per_char=None))
    _, chunk = await two_chunks(client)

    response = await client.get(chunk["url"], headers=KEY)

    assert response.headers["x-readout-credits"] == str(chunk["chars"])


async def test_out_of_credits_says_so_for_the_key(build_app: BuildApp) -> None:
    # The live API refuses a key over its own credit limit even when the account has credits
    # left (TASK-025), so the message speaks of the key, which covers both cases.
    _, client = build_app(FakeElevenLabs(fail_after=0, error=OutOfCredits("quota")))
    _, chunk = await two_chunks(client)

    response = await client.get(chunk["url"], headers=KEY)

    assert response.status_code == 402
    assert response.json()["detail"] == "Not enough ElevenLabs credits left for this key."
