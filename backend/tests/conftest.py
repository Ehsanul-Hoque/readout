from collections.abc import AsyncIterator
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI

from app.config import Settings
from app.eleven import FakeElevenLabs
from app.main import create_app
from app.store import DiskStore


@pytest.fixture
def fake() -> FakeElevenLabs:
    return FakeElevenLabs()


@pytest.fixture
def api(tmp_path: Path, fake: FakeElevenLabs) -> FastAPI:
    """The app on a throwaway disk store with the fake ElevenLabs client: no network, no credits."""
    settings = Settings(store_dir=tmp_path, elevenlabs_fake=True, elevenlabs_key=None)
    return create_app(settings, DiskStore(tmp_path), fake)


@pytest.fixture
async def client(api: FastAPI) -> AsyncIterator[httpx.AsyncClient]:
    # Unhandled errors come back as a 500, as a real client would see them.
    transport = httpx.ASGITransport(app=api, raise_app_exceptions=False)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client
