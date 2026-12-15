"""The FastAPI app: wiring settings, the audio store and the ElevenLabs client to the routes.

`create_app` takes its collaborators as arguments so tests can pass a fake client and a store on
a temporary folder; anything left out is built from the settings. `app` is the instance uvicorn
serves (`uvicorn app.main:app`).
"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import StreamingResponse

from app.chunks import ChunkNotFound, ChunkService, KeyRequired, RangeNotSatisfiable
from app.config import Settings
from app.documents import DocumentRequest, Manifest, build_manifest
from app.eleven import ElevenLabsClient, FakeElevenLabs, HttpElevenLabs
from app.keys import caller_key, required_key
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
    chunks = ChunkService(store, eleven)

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

    @api.get("/v1/chunks/{chunk_hash}.mp3")
    async def chunk_audio(
        chunk_hash: str,
        key: Annotated[str | None, Depends(caller_key)],
        range_header: Annotated[str | None, Header(alias="Range")] = None,
    ) -> StreamingResponse:
        try:
            audio = await chunks.serve(chunk_hash, key, range_header)
        except ChunkNotFound as error:
            raise HTTPException(404, "Unknown chunk: post the document again.") from error
        except KeyRequired as error:
            raise HTTPException(
                401, "Not cached yet: send your ElevenLabs API key in the X-ElevenLabs-Key header."
            ) from error
        except RangeNotSatisfiable as error:
            raise HTTPException(
                416, str(error), headers={"Content-Range": f"bytes */{error.size}"}
            ) from error
        return StreamingResponse(
            audio.body, status_code=audio.status, headers=audio.headers, media_type="audio/mpeg"
        )

    return api


app = create_app()
