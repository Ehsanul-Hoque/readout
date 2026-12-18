from pathlib import Path

import httpx
import pytest

from app.config import Settings
from app.eleven import FakeElevenLabs, HttpElevenLabs
from app.main import create_app
from app.store import DiskStore

# A woman after each man, Brian first so the default voice stays the same.
SHORTLIST = [
    ("Brian", "nPczCjzI2devNBz1zQrb"),
    ("Bella", "hpp4J3VqNfWAUOO0d1Us"),
    ("Eric", "cjVigY5qzO86Huf0OWal"),
    ("Sarah", "EXAVITQu4vr4xnSDxMaL"),
    ("Daniel", "onwK4e9ZLuTAKqWW03F9"),
    ("Alice", "Xb7hH8MSUJpSbSDYk0k2"),
    ("George", "JBFqnCBsd6RMkjVDRZzb"),
    ("Lily", "pFZP5JQG7iQjIQuC4Bku"),
]


async def test_healthz_says_ok(client: httpx.AsyncClient) -> None:
    response = await client.get("/healthz")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_voices_lists_the_eight_narrators_in_order_with_samples(
    client: httpx.AsyncClient,
) -> None:
    response = await client.get("/v1/voices")

    assert response.status_code == 200
    voices = response.json()
    assert [(voice["name"], voice["id"]) for voice in voices] == SHORTLIST
    assert all(voice["description"] for voice in voices)
    # A public sample per voice, played by the app with no key (so it costs nothing).
    assert all(voice["preview_url"].startswith("https://") for voice in voices)


@pytest.mark.parametrize(
    ("fake_setting", "client_type"), [(True, FakeElevenLabs), (False, HttpElevenLabs)]
)
def test_settings_pick_the_elevenlabs_client(
    tmp_path: Path, fake_setting: bool, client_type: type
) -> None:
    api = create_app(Settings(store_dir=tmp_path, elevenlabs_fake=fake_setting))

    assert isinstance(api.state.eleven, client_type)


def test_default_store_lives_in_the_configured_folder(tmp_path: Path) -> None:
    api = create_app(Settings(store_dir=tmp_path))

    assert isinstance(api.state.store, DiskStore)
    assert api.state.store.audio == tmp_path / "audio"


def test_injected_collaborators_are_used_as_given(tmp_path: Path) -> None:
    store, fake = DiskStore(tmp_path), FakeElevenLabs()

    api = create_app(Settings(store_dir=tmp_path), store, fake)

    assert api.state.store is store
    assert api.state.eleven is fake


async def test_shutdown_closes_the_elevenlabs_client(tmp_path: Path) -> None:
    fake = FakeElevenLabs()
    api = create_app(Settings(store_dir=tmp_path), DiskStore(tmp_path), fake)

    async with api.router.lifespan_context(api):
        assert not fake.closed

    assert fake.closed
