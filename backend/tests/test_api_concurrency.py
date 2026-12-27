import asyncio
from collections.abc import AsyncIterable
from pathlib import Path

import httpx
from conftest import BuildApp

from app.eleven import FAKE_SPEECH, FakeElevenLabs, UpstreamError
from app.store import ChunkSpec, DiskStore

BRIAN = "nPczCjzI2devNBz1zQrb"
KEY = {"X-ElevenLabs-Key": "sk_" + "0" * 48}
AUDIO = FAKE_SPEECH.read_bytes()
PARAGRAPHS = [f"Paragraph {word} explains one more idea about narration. " * 6 for word in "ABC"]


async def chunks_of(client: httpx.AsyncClient, count: int) -> list[dict]:
    text = "\n\n".join(paragraph.strip() for paragraph in PARAGRAPHS[:count])
    body = {"text": text, "voice_id": BRIAN}
    chunks = (await client.post("/v1/documents", json=body, headers=KEY)).json()["chunks"]
    assert len(chunks) == count
    return chunks


async def test_concurrent_misses_for_one_chunk_share_one_generation(build_app: BuildApp) -> None:
    fake = FakeElevenLabs(piece_size=1024, delay=0.002)
    _, client = build_app(fake)
    (chunk,) = await chunks_of(client, 1)

    first, second = await asyncio.gather(
        client.get(chunk["url"], headers=KEY), client.get(chunk["url"], headers=KEY)
    )

    assert fake.calls == 1
    assert first.content == second.content == AUDIO
    # Only one of the two requests spent credits.
    credits = sorted([first.headers["x-readout-credits"], second.headers["x-readout-credits"]])
    assert credits == ["0", str(chunk["chars"])]


async def test_request_joining_mid_stream_still_gets_the_whole_audio(build_app: BuildApp) -> None:
    # About 17 pieces, 5 ms apart: the second request arrives after several have streamed.
    fake = FakeElevenLabs(piece_size=1024, delay=0.005)
    _, client = build_app(fake)
    (chunk,) = await chunks_of(client, 1)

    async def late_request() -> httpx.Response:
        await asyncio.sleep(0.02)
        return await client.get(chunk["url"], headers=KEY)

    first, late = await asyncio.gather(client.get(chunk["url"], headers=KEY), late_request())

    assert late.headers["x-readout-cache"] == "miss"  # it joined; it didn't find a stored hit
    assert late.headers["x-readout-credits"] == "0"
    assert late.content == first.content == AUDIO
    assert fake.calls == 1


async def test_no_more_than_two_generations_stream_at_once(build_app: BuildApp) -> None:
    fake = FakeElevenLabs(piece_size=1024, delay=0.002)
    _, client = build_app(fake)
    chunks = await chunks_of(client, 3)

    responses = await asyncio.gather(*(client.get(chunk["url"], headers=KEY) for chunk in chunks))

    assert [response.content for response in responses] == [AUDIO] * 3
    assert fake.calls == 3
    assert fake.peak == 2


async def test_failed_generations_give_their_upstream_slot_back(build_app: BuildApp) -> None:
    fake = FakeElevenLabs(fail_after=0, error=UpstreamError("boom"))
    _, client = build_app(fake)
    (chunk,) = await chunks_of(client, 1)
    # A leaked slot would make the third request wait forever, hence the timeouts.
    for _ in range(3):
        failed = await asyncio.wait_for(client.get(chunk["url"], headers=KEY), timeout=2)
        assert failed.status_code == 502

    fake.fail_after = None
    response = await asyncio.wait_for(client.get(chunk["url"], headers=KEY), timeout=2)

    assert response.status_code == 200
    assert response.content == AUDIO


class SpecReadOutlastsGeneration(DiskStore):
    """The second spec read returns only once the chunk's audio is stored: a slow network store
    (R2) does the same when a generation ends during the read."""

    def __init__(self, root: Path) -> None:
        super().__init__(root)
        self.first_read = asyncio.Event()
        self.stored = asyncio.Event()

    async def get_spec(self, key: str) -> ChunkSpec | None:
        if self.first_read.is_set():
            await self.stored.wait()
            await asyncio.sleep(0.01)  # long enough for the generation to leave _in_flight
        spec = await super().get_spec(key)
        self.first_read.set()
        return spec

    async def write_audio(self, key: str, pieces: AsyncIterable[bytes]) -> None:
        await super().write_audio(key, pieces)
        self.stored.set()


async def test_request_arriving_as_a_generation_finishes_does_not_pay_again(
    tmp_path: Path,
    build_app: BuildApp,
) -> None:
    fake = FakeElevenLabs(piece_size=1024, delay=0.005)
    store = SpecReadOutlastsGeneration(tmp_path)
    _, client = build_app(fake, store)
    (chunk,) = await chunks_of(client, 1)
    first = asyncio.create_task(client.get(chunk["url"], headers=KEY))
    await store.first_read.wait()  # the first request has started its generation

    second = await asyncio.wait_for(client.get(chunk["url"], headers=KEY), timeout=2)
    await first

    assert second.content == AUDIO
    assert second.headers["x-readout-credits"] == "0"
    assert fake.calls == 1


async def test_a_cached_only_request_joins_a_running_generation(build_app: BuildApp) -> None:
    # Joining spends nothing: the starter's key pays, once.
    fake = FakeElevenLabs(piece_size=1024, delay=0.002)
    _, client = build_app(fake)
    (chunk,) = await chunks_of(client, 1)

    async def joiner() -> httpx.Response:
        await asyncio.sleep(0.01)  # after the starter has begun
        return await client.get(chunk["url"], headers={**KEY, "X-Readout-Cached-Only": "1"})

    starter, joined = await asyncio.gather(client.get(chunk["url"], headers=KEY), joiner())

    assert fake.calls == 1
    assert (starter.status_code, joined.status_code) == (200, 200)
    assert joined.content == AUDIO


async def test_a_cached_only_request_joins_a_generation_that_starts_while_it_reads_the_store(
    build_app: BuildApp,
) -> None:
    # Found nothing running when it arrived, but a generation began during its store reads.
    fake = FakeElevenLabs(piece_size=1024, delay=0.002)
    api, client = build_app(fake)
    (chunk,) = await chunks_of(client, 1)
    store = api.state.store
    audio_size = store.audio_size
    reading, generating, go_on = asyncio.Event(), asyncio.Event(), asyncio.Event()
    stream_speech = fake.stream_speech

    def noted_stream_speech(spec: ChunkSpec, key: str):
        generating.set()
        return stream_speech(spec, key)

    fake.stream_speech = noted_stream_speech

    async def held_audio_size(key: str) -> int | None:
        if not reading.is_set():  # only the cached-only request's read is held
            reading.set()
            await go_on.wait()
        return await audio_size(key)

    store.audio_size = held_audio_size
    cached_only = asyncio.create_task(
        client.get(chunk["url"], headers={**KEY, "X-Readout-Cached-Only": "1"})
    )
    async with asyncio.timeout(5):
        await reading.wait()
        starter = asyncio.create_task(client.get(chunk["url"], headers=KEY))
        await generating.wait()
        go_on.set()
        joined, started = await cached_only, await starter
    assert fake.calls == 1
    assert (joined.status_code, started.status_code) == (200, 200)
    assert joined.content == AUDIO
