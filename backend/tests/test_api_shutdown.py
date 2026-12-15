import asyncio
from pathlib import Path

from conftest import BuildApp

from app.chunks import ChunkService
from app.eleven import FAKE_SPEECH, FakeElevenLabs
from app.store import ChunkSpec, DiskStore

AUDIO = FAKE_SPEECH.read_bytes()
KEY = "sk_" + "0" * 48
SPEC = ChunkSpec(
    spoken_text="Hello there.",
    voice_id="nPczCjzI2devNBz1zQrb",
    model_id="eleven_multilingual_v2",
    voice_settings={"stability": 0.5},
    prep_version="rules-1",
    upstream_normalization=False,
)


async def test_shutdown_lets_a_running_generation_finish_and_be_stored(
    tmp_path: Path, build_app: BuildApp
) -> None:
    # About 17 pieces, 5 ms apart: still streaming when the server is told to stop.
    fake = FakeElevenLabs(piece_size=1024, delay=0.005)
    store = DiskStore(tmp_path)
    await store.put_spec(SPEC)
    api, _ = build_app(fake, store)

    async with api.router.lifespan_context(api):
        await api.state.chunks.serve(SPEC.key, KEY, None)  # the caller never reads the body

    assert await store.audio_size(SPEC.key) == len(AUDIO)
    assert await store.read_audio(SPEC.key) == AUDIO
    assert fake.closed


async def test_generation_past_the_grace_period_is_cancelled(tmp_path: Path) -> None:
    fake = FakeElevenLabs(piece_size=1024, delay=0.2)  # about 3.4 s in all
    store = DiskStore(tmp_path)
    await store.put_spec(SPEC)
    chunks = ChunkService(store, fake)
    await chunks.serve(SPEC.key, KEY, None)

    await asyncio.wait_for(chunks.aclose(grace_seconds=0.05), timeout=1)

    assert await store.audio_size(SPEC.key) is None
    assert fake.active == 0  # the upstream stream was closed, not left running
