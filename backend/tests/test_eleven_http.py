import json
from collections.abc import AsyncIterator
from datetime import UTC, datetime

import httpx
import pytest
import respx

from app.eleven import (
    ElevenLabsError,
    HttpElevenLabs,
    InvalidKey,
    OutOfCredits,
    RateLimited,
    UpstreamError,
)
from app.store import ChunkSpec

BASE_URL = "https://api.elevenlabs.io"
KEY = "sk_test_secret_value"
SPEC = ChunkSpec(
    spoken_text="Hello there.",
    voice_id="nPczCjzI2devNBz1zQrb",
    model_id="eleven_multilingual_v2",
    voice_settings={"stability": 0.5, "similarity_boost": 0.75},
    prep_version="rules-1",
    upstream_normalization=False,
    previous_text="Before.",
    next_text="After.",
)
STREAM_URL = f"{BASE_URL}/v1/text-to-speech/{SPEC.voice_id}/stream"
SUBSCRIPTION_URL = f"{BASE_URL}/v1/user/subscription"


async def audio_in_pieces() -> AsyncIterator[bytes]:
    for piece in (b"ID3-first-", b"second-", b"third"):
        yield piece


def error_body(code: str, field: str = "code") -> dict:
    """An ElevenLabs error body with [code] in [field]: "code" today, or the legacy "status"."""
    return {"detail": {"type": "x", field: code, "message": "m", "request_id": "r"}}


# Real responses, recorded against the live API on 2026-12-16 (TASK-025); request ids shortened.
REAL_INVALID_KEY = {
    "detail": {
        "type": "authentication_error",
        "code": "invalid_api_key",
        "message": "API key is invalid.",
        "status": "invalid_api_key",
        "request_id": "cbf3b1d5",
        "param": "api_key",
    }
}  # sent with status 400, not 401
REAL_RESTRICTED_KEY = {
    "detail": {
        "type": "authentication_error",
        "code": "unauthorized",
        "message": "The API key you used is missing the permission user_read to execute this "
        "operation.",
        "status": "missing_permissions",
        "request_id": "0d347782",
    }
}  # sent with status 401: the reason is in "status", not "code"
REAL_KEY_QUOTA_EXCEEDED = {
    "detail": {
        "type": "invalid_request",
        "code": "quota_exceeded",
        "message": "This request exceeds your API key (Readout - Simple TTS App) quota of 10. You "
        "have 0 credits remaining, while 24 credits are required for this request.",
        "status": "quota_exceeded",
        "request_id": "597bc794",
    }
}  # sent with status 401, not the documented 402


@pytest.fixture
async def eleven() -> AsyncIterator[HttpElevenLabs]:
    client = HttpElevenLabs(base_url=BASE_URL)
    yield client
    await client.aclose()


async def collect(eleven: HttpElevenLabs, spec: ChunkSpec = SPEC) -> list[bytes]:
    return [piece async for piece in eleven.stream_speech(spec, KEY)]


@respx.mock
async def test_stream_request_carries_key_format_and_chunk_context(eleven: HttpElevenLabs) -> None:
    route = respx.post(STREAM_URL).mock(return_value=httpx.Response(200, content=b"mp3"))

    await collect(eleven)

    request = route.calls.last.request
    assert request.headers["xi-api-key"] == KEY
    assert request.url.params["output_format"] == "mp3_44100_128"
    assert json.loads(request.content) == {
        "text": "Hello there.",
        "model_id": "eleven_multilingual_v2",
        "voice_settings": {"stability": 0.5, "similarity_boost": 0.75},
        "previous_text": "Before.",
        "next_text": "After.",
        "apply_text_normalization": "off",
    }


@respx.mock
async def test_api_variant_asks_elevenlabs_to_normalize(eleven: HttpElevenLabs) -> None:
    route = respx.post(STREAM_URL).mock(return_value=httpx.Response(200, content=b"mp3"))
    spec = SPEC.model_copy(update={"upstream_normalization": True, "previous_text": None})

    await collect(eleven, spec)

    body = json.loads(route.calls.last.request.content)
    assert body["apply_text_normalization"] == "on"
    assert "previous_text" not in body  # absent neighbours are left out, not sent as null


@respx.mock
async def test_audio_is_yielded_as_it_streams_in(eleven: HttpElevenLabs) -> None:
    respx.post(STREAM_URL).mock(return_value=httpx.Response(200, content=audio_in_pieces()))

    pieces = await collect(eleven)

    assert len(pieces) > 1
    assert b"".join(pieces) == b"ID3-first-second-third"


@pytest.mark.parametrize(
    ("status", "body", "error"),
    [
        pytest.param(401, error_body("invalid_api_key"), InvalidKey, id="401-invalid-key"),
        pytest.param(400, REAL_INVALID_KEY, InvalidKey, id="400-invalid-key-real"),
        pytest.param(401, REAL_KEY_QUOTA_EXCEEDED, OutOfCredits, id="401-key-quota-real"),
        pytest.param(402, error_body("insufficient_credits"), OutOfCredits, id="402-no-credits"),
        pytest.param(402, {"detail": "Payment required"}, OutOfCredits, id="402-without-code"),
        pytest.param(
            401, error_body("quota_exceeded", "status"), OutOfCredits, id="401-quota-exceeded"
        ),
        pytest.param(403, error_body("insufficient_permissions"), InvalidKey, id="403-permission"),
        pytest.param(429, error_body("concurrent_limit_exceeded"), RateLimited, id="429-limit"),
        pytest.param(500, error_body("internal_error"), UpstreamError, id="500"),
        pytest.param(503, {"detail": "maintenance"}, UpstreamError, id="503-string-detail"),
        pytest.param(502, ["bad gateway"], UpstreamError, id="502-non-object-body"),
    ],
)
@respx.mock
async def test_upstream_errors_become_typed_errors(
    eleven: HttpElevenLabs, status: int, body: object, error: type[ElevenLabsError]
) -> None:
    respx.post(STREAM_URL).mock(return_value=httpx.Response(status, json=body))

    with pytest.raises(error) as raised:
        await collect(eleven)

    assert KEY not in str(raised.value)


@respx.mock
async def test_network_failure_becomes_an_upstream_error(eleven: HttpElevenLabs) -> None:
    respx.post(STREAM_URL).mock(side_effect=httpx.ConnectError("no route"))

    with pytest.raises(UpstreamError):
        await collect(eleven)


@respx.mock
async def test_subscription_reports_remaining_credits_and_reset(eleven: HttpElevenLabs) -> None:
    respx.get(SUBSCRIPTION_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "character_count": 2_580,
                "character_limit": 10_000,
                "next_character_count_reset_unix": 1_798_761_600,
            },
        )
    )

    subscription = await eleven.subscription(KEY)

    assert subscription.valid is True
    assert subscription.remaining_credits == 7_420
    assert subscription.resets_at == datetime(2027, 1, 1, tzinfo=UTC)


@pytest.mark.parametrize(
    ("status", "body"),
    [
        pytest.param(403, error_body("insufficient_permissions"), id="403-permission"),
        pytest.param(
            401, error_body("missing_permissions", "status"), id="401-missing-permissions"
        ),
        pytest.param(401, REAL_RESTRICTED_KEY, id="401-restricted-real"),
    ],
)
@respx.mock
async def test_restricted_key_is_valid_with_unknown_credits(
    eleven: HttpElevenLabs, status: int, body: dict
) -> None:
    respx.get(SUBSCRIPTION_URL).mock(return_value=httpx.Response(status, json=body))

    subscription = await eleven.subscription(KEY)

    assert subscription.valid is True
    assert subscription.remaining_credits is None


@respx.mock
async def test_subscription_with_an_invalid_key_raises(eleven: HttpElevenLabs) -> None:
    respx.get(SUBSCRIPTION_URL).mock(
        return_value=httpx.Response(401, json=error_body("invalid_api_key"))
    )

    with pytest.raises(InvalidKey):
        await eleven.subscription(KEY)


@respx.mock
async def test_connection_dropping_mid_stream_becomes_an_upstream_error(
    eleven: HttpElevenLabs,
) -> None:
    async def dropping() -> AsyncIterator[bytes]:
        yield b"first-piece"
        raise httpx.ReadError("connection reset")

    respx.post(STREAM_URL).mock(return_value=httpx.Response(200, content=dropping()))
    received: list[bytes] = []

    with pytest.raises(UpstreamError):
        async for piece in eleven.stream_speech(SPEC, KEY):
            received.append(piece)

    assert received == [b"first-piece"]


@pytest.mark.parametrize("voice_id", ["../../user", "..", "a/b", "voice id", "", "v%2F"])
@respx.mock
async def test_voice_id_that_could_change_the_request_path_is_refused(
    eleven: HttpElevenLabs, voice_id: str
) -> None:
    route = respx.route()  # anything at all: nothing may be sent

    with pytest.raises(ValueError):
        await collect(eleven, SPEC.model_copy(update={"voice_id": voice_id}))

    assert not route.called


@pytest.mark.parametrize(
    ("headers", "cost"),
    [
        ({"character-cost": "84"}, 84),
        ({}, None),
        ({"character-cost": "a lot"}, None),
        ({"character-cost": b"\xb2"}, None),  # "²" in Latin-1: a digit to isdigit(), not int()
    ],
)
@respx.mock
async def test_speech_carries_the_credits_elevenlabs_charged(
    eleven: HttpElevenLabs, headers: dict, cost: int | None
) -> None:
    respx.post(STREAM_URL).mock(
        return_value=httpx.Response(200, headers=headers, stream=audio_in_pieces())
    )
    speech = eleven.stream_speech(SPEC, KEY)

    await anext(speech)  # the cost is known by the first piece

    assert speech.cost == cost


@respx.mock
async def test_subscription_with_the_real_invalid_key_reply_raises(eleven: HttpElevenLabs) -> None:
    respx.get(SUBSCRIPTION_URL).mock(return_value=httpx.Response(400, json=REAL_INVALID_KEY))

    with pytest.raises(InvalidKey):
        await eleven.subscription(KEY)
