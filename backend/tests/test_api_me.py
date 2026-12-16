import httpx
from conftest import BuildApp

from app.eleven import FakeElevenLabs

SECRET = "sk_" + "5" * 48
KEY = {"X-ElevenLabs-Key": SECRET}


async def test_valid_key_shows_remaining_credits_and_reset_date(
    client: httpx.AsyncClient,
) -> None:
    response = await client.get("/v1/me", headers=KEY)

    assert response.status_code == 200
    assert response.json() == {
        "valid": True,
        "remaining_credits": 10_000,
        "resets_at": "2027-01-01T00:00:00Z",
    }


async def test_key_rejected_by_elevenlabs_is_unauthorized(build_app: BuildApp) -> None:
    _, client = build_app(FakeElevenLabs(invalid_keys=frozenset({SECRET})))

    response = await client.get("/v1/me", headers=KEY)

    assert response.status_code == 401
    assert response.json()["detail"] == "ElevenLabs rejected the API key."
    assert SECRET not in response.text


async def test_restricted_key_is_valid_with_credits_unknown(build_app: BuildApp) -> None:
    # A key may be allowed to generate speech but not to read the account's subscription.
    _, client = build_app(FakeElevenLabs(restricted_keys=frozenset({SECRET})))

    response = await client.get("/v1/me", headers=KEY)

    assert response.status_code == 200
    assert response.json() == {"valid": True, "remaining_credits": None, "resets_at": None}


async def test_missing_key_is_unauthorized(client: httpx.AsyncClient) -> None:
    assert (await client.get("/v1/me")).status_code == 401
