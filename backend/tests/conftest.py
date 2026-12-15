from collections.abc import AsyncIterator, Callable
from contextlib import AsyncExitStack
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI

from app.config import Settings
from app.eleven import ElevenLabsClient, FakeElevenLabs
from app.main import create_app
from app.store import AudioStore, DiskStore

BuildApp = Callable[..., tuple[FastAPI, httpx.AsyncClient]]


@pytest.fixture
def fake() -> FakeElevenLabs:
    return FakeElevenLabs()


@pytest.fixture
async def build_app(tmp_path: Path) -> AsyncIterator[BuildApp]:
    """Build the app and an HTTP client for it; every client is closed when the test ends.

    The app runs on a throwaway disk store with a fake ElevenLabs client, so nothing touches the
    network or spends credits. The settings ignore any local .env key unless a test passes one.
    Unhandled errors come back as a 500, as a real client would see them.
    """
    async with AsyncExitStack() as clients:

        def build(
            eleven: ElevenLabsClient | None = None,
            store: AudioStore | None = None,
            **settings: object,
        ) -> tuple[FastAPI, httpx.AsyncClient]:
            settings = {"elevenlabs_fake": True, "elevenlabs_key": None, **settings}
            api = create_app(
                Settings(store_dir=tmp_path, **settings),
                store or DiskStore(tmp_path),
                eleven or FakeElevenLabs(),
            )
            transport = httpx.ASGITransport(app=api, raise_app_exceptions=False)
            client = httpx.AsyncClient(transport=transport, base_url="http://test")
            clients.push_async_callback(client.aclose)
            return api, client

        yield build


@pytest.fixture
def app_and_client(build_app: BuildApp, fake: FakeElevenLabs) -> tuple[FastAPI, httpx.AsyncClient]:
    return build_app(fake)


@pytest.fixture
def api(app_and_client: tuple[FastAPI, httpx.AsyncClient]) -> FastAPI:
    return app_and_client[0]


@pytest.fixture
def client(app_and_client: tuple[FastAPI, httpx.AsyncClient]) -> httpx.AsyncClient:
    return app_and_client[1]
