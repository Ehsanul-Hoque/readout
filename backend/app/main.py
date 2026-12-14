"""The FastAPI app: wiring settings, the audio store and the ElevenLabs client to the routes.

`create_app` takes its collaborators as arguments so tests can pass a fake client and a store on
a temporary folder; anything left out is built from the settings. `app` is the instance uvicorn
serves (`uvicorn app.main:app`).
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import Settings
from app.eleven import ElevenLabsClient, FakeElevenLabs, HttpElevenLabs
from app.store import AudioStore, DiskStore
from app.voices import VOICES, Voice


def create_app(
    settings: Settings | None = None,
    store: AudioStore | None = None,
    eleven: ElevenLabsClient | None = None,
) -> FastAPI:
    settings = settings or Settings()
    store = store or DiskStore(settings.store_dir)
    eleven = eleven or (FakeElevenLabs() if settings.elevenlabs_fake else HttpElevenLabs())

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await eleven.aclose()

    api = FastAPI(title="Readout", lifespan=lifespan)
    api.state.settings = settings
    api.state.store = store
    api.state.eleven = eleven

    @api.get("/healthz")
    async def healthz() -> dict[str, str]:
        return {"status": "ok"}

    @api.get("/v1/voices")
    async def voices() -> tuple[Voice, ...]:
        return VOICES

    return api


app = create_app()
