"""The FastAPI app: wiring settings, the audio store and the ElevenLabs client to the routes.

`create_app` takes its collaborators as arguments so tests can pass a fake client and a store on
a temporary folder; anything left out is built from the settings. `app` is the instance uvicorn
serves (`uvicorn app.main:app`).
"""

import logging
import math
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

import boto3
from botocore.config import Config
from fastapi import Depends, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import StreamingResponse

from app.chunks import (
    ChunkNotFound,
    ChunkService,
    KeyRequired,
    NotCached,
    RangeNotSatisfiable,
    TooManyMisses,
)
from app.config import Settings
from app.documents import DocumentRequest, Manifest, build_manifest
from app.eleven import (
    ElevenLabsClient,
    ElevenLabsError,
    FakeElevenLabs,
    HttpElevenLabs,
    InvalidKey,
    OutOfCredits,
    RateLimited,
    Subscription,
)
from app.experiments import assign_variant
from app.keys import caller_key, required_key
from app.limits import SlidingWindow, caller_ip
from app.store import AudioStore, DiskStore, R2Store
from app.textprep import DocumentError, DocumentTooLong
from app.voices import VOICES, Voice

# Fixed messages: nothing ElevenLabs sends back is passed on to the caller.
_UPSTREAM_ERRORS: dict[type[ElevenLabsError], tuple[int, str]] = {
    InvalidKey: (401, "ElevenLabs rejected the API key."),
    OutOfCredits: (402, "Not enough ElevenLabs credits left for this key."),
    RateLimited: (429, "ElevenLabs is rate-limiting this key; try again shortly."),
}
_UPSTREAM_FAILED = (502, "ElevenLabs couldn't complete the request; try again.")


def _upstream_error(error: ElevenLabsError) -> HTTPException:
    status, message = next(
        (reply for kind, reply in _UPSTREAM_ERRORS.items() if isinstance(error, kind)),
        _UPSTREAM_FAILED,
    )
    return HTTPException(status, message)


def _too_many(retry_after: float) -> HTTPException:
    return HTTPException(
        429,
        "Too many requests; try again shortly.",
        headers={"Retry-After": str(math.ceil(retry_after))},
    )


def _log_to_stderr() -> None:
    """Send the app's own INFO lines to stderr, where Cloud Run collects them. uvicorn sets up
    only its own loggers, so without this the readout lines would be dropped."""
    readout = logging.getLogger("readout")
    if not readout.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(levelname)s:     %(name)s %(message)s"))
        readout.addHandler(handler)
        readout.setLevel(logging.INFO)


def _open_store(settings: Settings) -> AudioStore:
    if settings.store == "disk":
        return DiskStore(settings.store_dir)
    # The settings check guarantees every R2 setting is present here.
    client = boto3.client(
        "s3",
        endpoint_url=f"https://{settings.r2_account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=settings.r2_access_key_id,
        aws_secret_access_key=settings.r2_secret_access_key.get_secret_value(),
        region_name="auto",  # R2 has no regions; this is the value Cloudflare documents
        # Fail fast rather than boto's default 60 s, retrying transient errors a little.
        config=Config(
            connect_timeout=5,
            read_timeout=15,
            retries={"mode": "standard", "total_max_attempts": 3},
        ),
    )
    return R2Store(client, settings.r2_bucket)


def create_app(
    settings: Settings | None = None,
    store: AudioStore | None = None,
    eleven: ElevenLabsClient | None = None,
) -> FastAPI:
    _log_to_stderr()
    settings = settings or Settings()
    store = store or _open_store(settings)
    eleven = eleven or (FakeElevenLabs() if settings.elevenlabs_fake else HttpElevenLabs())

    chunks = ChunkService(store, eleven, SlidingWindow(settings.misses_per_minute))
    documents_per_ip = SlidingWindow(settings.documents_per_minute)

    async def documents_budget(
        request: Request, _key: Annotated[str, Depends(required_key)]
    ) -> None:
        # After the key check, so requests without a key don't use up anyone's budget. Async, so
        # FastAPI runs it on the event loop with the rest of the limiter's users, not in a thread.
        socket_host = request.client.host if request.client else None
        wait = documents_per_ip.take(caller_ip(request.headers.get("X-Forwarded-For"), socket_host))
        if wait is not None:
            raise _too_many(wait)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await chunks.aclose()  # before the client: running generations still need it
        await eleven.aclose()

    api = FastAPI(title="Readout", lifespan=lifespan)
    api.state.settings = settings
    api.state.store = store
    api.state.eleven = eleven
    api.state.chunks = chunks

    @api.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    @api.get("/v1/voices")
    async def voices() -> tuple[Voice, ...]:
        return VOICES

    @api.post("/v1/documents", dependencies=[Depends(documents_budget)])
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
        cached_only: Annotated[str | None, Header(alias="X-Readout-Cached-Only")] = None,
    ) -> StreamingResponse:
        try:
            audio = await chunks.serve(
                chunk_hash, key, range_header, cached_only=cached_only == "1"
            )
        except NotCached as error:
            raise HTTPException(
                404, "Not cached: generating it needs the listener's consent."
            ) from error
        except ChunkNotFound as error:
            raise HTTPException(404, "Unknown chunk: post the document again.") from error
        except KeyRequired as error:
            raise HTTPException(
                401, "Not cached yet: send your ElevenLabs API key in the X-ElevenLabs-Key header."
            ) from error
        except ElevenLabsError as error:
            raise _upstream_error(error) from error
        except TooManyMisses as error:
            raise _too_many(error.retry_after) from error
        except RangeNotSatisfiable as error:
            raise HTTPException(
                416, str(error), headers={"Content-Range": f"bytes */{error.size}"}
            ) from error
        return StreamingResponse(
            audio.body, status_code=audio.status, headers=audio.headers, media_type="audio/mpeg"
        )

    @api.get("/v1/config")
    async def config(
        install_id: Annotated[str, Query(min_length=1, max_length=128)],
    ) -> dict[str, str]:
        """The install's text-preparation variant, so the app can show it. Free: no key."""
        return {"text_prep_variant": assign_variant(install_id)}

    @api.get("/v1/me")
    async def me(key: Annotated[str, Depends(required_key)]) -> Subscription:
        """Check the caller's key and report its credits. A restricted key, allowed to speak
        but not to read the account, is valid with the credits unknown."""
        try:
            return await eleven.subscription(key)
        except ElevenLabsError as error:
            raise _upstream_error(error) from error

    return api


app = create_app()
