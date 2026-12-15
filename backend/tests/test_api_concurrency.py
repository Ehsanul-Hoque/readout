import asyncio
from collections.abc import AsyncIterable
from pathlib import Path

import httpx
from fastapi import FastAPI

from app.config import Settings
from app.eleven import FAKE_SPEECH, FakeElevenLabs, UpstreamError
from app.main import create_app
from app.store import ChunkSpec, DiskStore

BRIAN = "nPczCjzI2devNBz1zQrb"
KEY = {"X-ElevenLabs-Key": "sk_" + "0" * 48}
AUDIO = FAKE_SPEECH.read_bytes()
PARAGRAPHS = [f"Paragraph {word} explains one more idea about narration. " * 6 for word in "ABC"]


def slow_app(tmp_path: Path, fake: FakeElevenLabs) -> tuple[FastAPI, httpx.AsyncClient]:
    api = create_app(Settings(store_dir=tmp_path), DiskStore(tmp_path), fake)
    transport = httpx.ASGITransport(app=api, raise_app_exceptions=False)
    return api, httpx.AsyncClient(transport=transport, base_url="http://test")


async def chunks_of(client: httpx.AsyncClient, count: int) -> list[dict]:
    text = "\n\n".join(paragraph.strip() for paragraph in PARAGRAPHS[:count])
    body = {"text": text, "voice_id": BRIAN}
    chunks = (await client.post("/v1/documents", json=body, headers=KEY)).json()["chunks"]
    assert len(chunks) == count
    return chunks


async def test_concurrent_misses_for_one_chunk_share_one_generation(tmp_path: Path) -> None:
    fake = FakeElevenLabs(piece_size=1024, delay=0.002)
    _, client = slow_app(tmp_path, fake)
    async with client:
        (chunk,) = await chunks_of(client, 1)

        first, second = await asyncio.gather(
            client.get(chunk["url"], headers=KEY), client.get(chunk["url"], headers=KEY)
        )

    assert fake.calls == 1
    assert first.content == second.content == AUDIO
    # Only one of the two requests spent credits.
    credits = sorted([first.headers["x-readout-credits"], second.headers["x-readout-credits"]])
    assert credits == ["0", str(chunk["chars"])]


async def test_request_joining_mid_stream_still_gets_the_whole_audio(tmp_path: Path) -> None:
    # About 17 pieces, 5 ms apart: the second request arrives after several have streamed.
    fake = FakeElevenLabs(piece_size=1024, delay=0.005)
    _, client = slow_app(tmp_path, fake)
    async with client:
        (chunk,) = await chunks_of(client, 1)

        async def late_request() -> httpx.Response:
            await asyncio.sleep(0.02)
            return await client.get(chunk["url"], headers=KEY)

        first, late = await asyncio.gather(client.get(chunk["url"], headers=KEY), late_request())

    assert late.headers["x-readout-cache"] == "miss"  # it joined; it didn't find a stored hit
    assert late.headers["x-readout-credits"] == "0"
    assert late.content == first.content == AUDIO
    assert fake.calls == 1


async def test_no_more_than_two_generations_stream_at_once(tmp_path: Path) -> None:
    fake = FakeElevenLabs(piece_size=1024, delay=0.002)
    _, client = slow_app(tmp_path, fake)
    async with client:
        chunks = await chunks_of(client, 3)

        responses = await asyncio.gather(
            *(client.get(chunk["url"], headers=KEY) for chunk in chunks)
        )

    assert [response.content for response in responses] == [AUDIO] * 3
    assert fake.calls == 3
    assert fake.peak == 2


async def test_failed_generations_give_their_upstream_slot_back(tmp_path: Path) -> None:
    fake = FakeElevenLabs(fail_after=0, error=UpstreamError("boom"))
    _, client = slow_app(tmp_path, fake)
    async with client:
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
) -> None:
    fake = FakeElevenLabs(piece_size=1024, delay=0.005)
    store = SpecReadOutlastsGeneration(tmp_path)
    api = create_app(Settings(store_dir=tmp_path), store, fake)
    transport = httpx.ASGITransport(app=api, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        (chunk,) = await chunks_of(client, 1)
        first = asyncio.create_task(client.get(chunk["url"], headers=KEY))
        await store.first_read.wait()  # the first request has started its generation

        second = await asyncio.wait_for(client.get(chunk["url"], headers=KEY), timeout=2)
        await first

    assert second.content == AUDIO
    assert second.headers["x-readout-credits"] == "0"
    assert fake.calls == 1
