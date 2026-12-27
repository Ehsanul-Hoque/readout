import httpx
import pytest
from fastapi import FastAPI

from app.eleven import FAKE_SPEECH, FakeElevenLabs

BRIAN = "nPczCjzI2devNBz1zQrb"
KEY = {"X-ElevenLabs-Key": "sk_" + "0" * 48}
AUDIO = FAKE_SPEECH.read_bytes()
SIZE = len(AUDIO)


async def posted_chunk(client: httpx.AsyncClient) -> dict:
    body = {"text": "A short paragraph to narrate.", "voice_id": BRIAN}
    (chunk,) = (await client.post("/v1/documents", json=body, headers=KEY)).json()["chunks"]
    return chunk


async def cached_chunk(client: httpx.AsyncClient, api: FastAPI) -> dict:
    chunk = await posted_chunk(client)

    async def pieces():
        yield AUDIO

    await api.state.store.write_audio(chunk["hash"], pieces())
    return chunk


async def test_hit_streams_the_stored_audio_without_a_key(
    client: httpx.AsyncClient, api: FastAPI, fake: FakeElevenLabs
) -> None:
    chunk = await cached_chunk(client, api)

    response = await client.get(chunk["url"])

    assert response.status_code == 200
    assert response.content == AUDIO
    assert response.headers["content-type"] == "audio/mpeg"
    assert response.headers["content-length"] == str(SIZE)
    assert response.headers["accept-ranges"] == "bytes"
    assert response.headers["x-readout-cache"] == "hit"
    assert response.headers["x-readout-credits"] == "0"
    assert fake.calls == 0


@pytest.mark.parametrize(
    ("range_header", "start", "end"),
    [
        ("bytes=10-19", 10, 20),
        ("bytes=100-", 100, SIZE),
        ("bytes=-50", SIZE - 50, SIZE),
        ("bytes=-99999999", 0, SIZE),  # a suffix longer than the audio is the whole audio
        ("bytes=0-99999999", 0, SIZE),  # an end past the audio is cut to the audio
        (f"bytes={SIZE - 1}-{SIZE - 1}", SIZE - 1, SIZE),
    ],
)
async def test_range_on_a_hit_returns_those_bytes(
    client: httpx.AsyncClient, api: FastAPI, range_header: str, start: int, end: int
) -> None:
    chunk = await cached_chunk(client, api)

    response = await client.get(chunk["url"], headers={"Range": range_header})

    assert response.status_code == 206
    assert response.content == AUDIO[start:end]
    assert response.headers["content-range"] == f"bytes {start}-{end - 1}/{SIZE}"
    assert response.headers["content-length"] == str(end - start)
    assert response.headers["x-readout-cache"] == "hit"


@pytest.mark.parametrize("range_header", [f"bytes={SIZE}-", "bytes=-0"])
async def test_range_outside_the_audio_is_not_satisfiable(
    client: httpx.AsyncClient, api: FastAPI, range_header: str
) -> None:
    chunk = await cached_chunk(client, api)

    response = await client.get(chunk["url"], headers={"Range": range_header})

    assert response.status_code == 416
    assert response.headers["content-range"] == f"bytes */{SIZE}"


@pytest.mark.parametrize(
    "range_header",
    [
        "lines=1-2",
        "bytes=a-b",
        "bytes=0-1,5-6",
        "bytes=-",
        "bytes=30-20",
        "bytes=" + "9" * 5000 + "-",  # more digits than int() accepts
    ],
)
async def test_range_that_cannot_be_read_serves_the_whole_audio(
    client: httpx.AsyncClient, api: FastAPI, range_header: str
) -> None:
    # RFC 9110: a server may ignore a Range it doesn't support; it then sends the full content.
    chunk = await cached_chunk(client, api)

    response = await client.get(chunk["url"], headers={"Range": range_header})

    assert response.status_code == 200
    assert response.content == AUDIO


@pytest.mark.parametrize("chunk_hash", ["0123456789abcdef", "not-a-hash", "..%2F..%2Fsecret"])
async def test_unknown_hash_is_not_found(
    client: httpx.AsyncClient, fake: FakeElevenLabs, chunk_hash: str
) -> None:
    response = await client.get(f"/v1/chunks/{chunk_hash}.mp3", headers=KEY)

    assert response.status_code == 404
    assert fake.calls == 0


async def test_miss_without_a_key_is_unauthorized_and_spends_nothing(
    client: httpx.AsyncClient, fake: FakeElevenLabs
) -> None:
    chunk = await posted_chunk(client)

    response = await client.get(chunk["url"])

    assert response.status_code == 401
    assert "X-ElevenLabs-Key" in response.json()["detail"]
    assert fake.calls == 0


CACHED_ONLY = {**KEY, "X-Readout-Cached-Only": "1"}


async def test_cached_only_miss_is_not_found_and_generates_nothing(
    client: httpx.AsyncClient, fake: FakeElevenLabs
) -> None:
    # The app sends this for chunks its consent didn't cover: their audio must never be generated.
    chunk = await posted_chunk(client)

    response = await client.get(chunk["url"], headers=CACHED_ONLY)

    assert response.status_code == 404
    assert response.json()["detail"] == "Not cached: generating it needs the listener's consent."
    assert fake.calls == 0
    # Only "1" asks for cached audio only; any other value generates, as without the header.
    other = await client.get(chunk["url"], headers={**KEY, "X-Readout-Cached-Only": "0"})
    assert other.headers["x-readout-cache"] == "miss"


async def test_cached_only_hit_and_range_are_served(
    client: httpx.AsyncClient, api: FastAPI
) -> None:
    chunk = await cached_chunk(client, api)

    whole = await client.get(chunk["url"], headers=CACHED_ONLY)
    part = await client.get(chunk["url"], headers={**CACHED_ONLY, "Range": "bytes=10-19"})

    assert (whole.status_code, whole.content) == (200, AUDIO)
    assert (part.status_code, part.content) == (206, AUDIO[10:20])
