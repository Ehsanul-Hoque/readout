from pathlib import Path

import httpx
import pytest

from app.config import Settings
from app.eleven import FakeElevenLabs, HttpElevenLabs
from app.main import create_app
from app.store import DiskStore, R2Store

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


async def test_health_says_ok(client: httpx.AsyncClient) -> None:
    response = await client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_no_route_ends_in_z(tmp_path: Path) -> None:
    # Cloud Run reserves some paths ending in "z" (such as /healthz) and may answer them itself.
    paths = [route.path for route in create_app(Settings(store_dir=tmp_path)).routes]

    assert "/health" in paths
    assert [path for path in paths if path.endswith("z")] == []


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


def test_r2_settings_give_the_app_an_r2_store_on_the_accounts_endpoint(tmp_path: Path) -> None:
    api = create_app(
        Settings(
            store_dir=tmp_path,
            store="r2",
            r2_account_id="0123456789abcdef0123456789abcdef",
            r2_bucket="readout-audio",
            r2_access_key_id="test-access-key-id",
            r2_secret_access_key="test-secret",
        )
    )

    store = api.state.store
    assert isinstance(store, R2Store)
    assert store.bucket == "readout-audio"
    assert store.client.meta.endpoint_url == (
        "https://0123456789abcdef0123456789abcdef.r2.cloudflarestorage.com"
    )
    # botocore has no public getter for a client's credentials.
    credentials = store.client._request_signer._credentials
    assert (credentials.access_key, credentials.secret_key) == ("test-access-key-id", "test-secret")


def test_the_r2_client_gives_up_quickly(tmp_path: Path) -> None:
    # A stalled R2 call should fail fast with an error, not hold a play (and a worker thread)
    # for boto's default 60 s.
    settings = Settings(
        store_dir=tmp_path,
        store="r2",
        r2_account_id="0123456789abcdef0123456789abcdef",
        r2_bucket="readout-audio",
        r2_access_key_id="test-access-key-id",
        r2_secret_access_key="test-secret",
    )

    config = create_app(settings).state.store.client.meta.config

    assert (config.connect_timeout, config.read_timeout) == (5, 15)
    assert config.retries == {"mode": "standard", "total_max_attempts": 3}
