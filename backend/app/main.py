"""The FastAPI app: wiring settings, the audio store and the ElevenLabs client to the routes.

`create_app` takes its collaborators as arguments so tests can pass a fake client and a store on
a temporary folder; anything left out is built from the settings. `app` is the instance uvicorn
serves (`uvicorn app.main:app`).
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException

from app.config import Settings
from app.documents import DocumentRequest, Manifest, build_manifest
from app.eleven import ElevenLabsClient, FakeElevenLabs, HttpElevenLabs
from app.keys import required_key
from app.store import AudioStore, DiskStore
from app.textprep import DocumentError, DocumentTooLong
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

    @api.post("/v1/documents", dependencies=[Depends(required_key)])
    async def create_document(body: DocumentRequest) -> Manifest:
        # The key isn't used yet: no credits are spent here. Requiring one keeps this public
        # endpoint from being free storage for anyone without an ElevenLabs account.
        try:
            return await build_manifest(body, store)
        except DocumentTooLong as error:
            raise HTTPException(413, str(error)) from error
        except DocumentError as error:
            raise HTTPException(400, str(error)) from error

    return api


app = create_app()
