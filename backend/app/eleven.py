"""Talking to ElevenLabs: the client protocol, its typed errors, and a fake for dev and tests."""

import asyncio
import math
import re
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

import httpx
from pydantic import BaseModel

from app.store import ChunkSpec

FAKE_SPEECH = Path(__file__).parent / "assets" / "fake-speech.mp3"


class ElevenLabsError(Exception):
    """A failed ElevenLabs call."""


class InvalidKey(ElevenLabsError):
    pass


class OutOfCredits(ElevenLabsError):
    pass


class RateLimited(ElevenLabsError):
    pass


class UpstreamError(ElevenLabsError):
    pass


class Subscription(BaseModel):
    valid: bool
    remaining_credits: int | None
    resets_at: datetime | None


class Speech:
    """One generation's MP3 pieces, plus what ElevenLabs charged for it.

    Iterate it for the audio. `cost` is the credits ElevenLabs reported for the request, known
    once the response has started (before the first piece), or None if it wasn't reported.
    """

    def __init__(self, stream: Callable[["Speech"], AsyncIterator[bytes]]) -> None:
        self.cost: int | None = None
        self._pieces = stream(self)

    def __aiter__(self) -> "Speech":
        return self

    async def __anext__(self) -> bytes:
        return await anext(self._pieces)

    async def aclose(self) -> None:
        await self._pieces.aclose()


class ElevenLabsClient(Protocol):
    """Text to speech for one chunk, streamed; and the caller's credit balance."""

    def stream_speech(self, spec: ChunkSpec, key: str) -> Speech:
        """MP3 bytes as they are generated. Raises an ElevenLabsError, before or mid-stream."""
        ...

    async def subscription(self, key: str) -> Subscription: ...

    async def aclose(self) -> None:
        """Release network resources; called once when the server shuts down."""
        ...


class FakeElevenLabs:
    """Plays a bundled one-second MP3 instead of calling ElevenLabs: no network, no credits.

    The default client in development and tests. Knobs let tests make it slow, fail at a
    chosen piece (0 = before the first byte), reject particular keys, or treat keys as restricted
    (allowed to speak but not to read the account). `calls` counts
    generations so tests can prove a chunk was generated exactly once, `requests` keeps each
    generation's spec and key, `peak` is the most generations that ever streamed at once, and
    `closed` shows that aclose ran.
    """

    def __init__(
        self,
        audio: bytes | None = None,
        piece_size: int = 4096,
        delay: float = 0.0,
        fail_after: int | None = None,
        error: ElevenLabsError | None = None,
        invalid_keys: frozenset[str] = frozenset(),
        restricted_keys: frozenset[str] = frozenset(),
        cost_per_char: float | None = 1.0,
    ) -> None:
        self.audio = FAKE_SPEECH.read_bytes() if audio is None else audio
        self.piece_size = piece_size
        self.delay = delay
        self.fail_after = fail_after
        self.error = error or UpstreamError("fake failure")
        self.invalid_keys = invalid_keys
        self.restricted_keys = restricted_keys
        self.cost_per_char = cost_per_char  # None: report no cost, like a missing header
        self.calls = 0
        self.requests: list[tuple[ChunkSpec, str]] = []
        self.active = 0  # generations streaming right now
        self.peak = 0  # the most that ever streamed at once
        self.closed = False

    def stream_speech(self, spec: ChunkSpec, key: str) -> Speech:
        return Speech(lambda speech: self._pieces(spec, key, speech))

    async def _pieces(self, spec: ChunkSpec, key: str, speech: Speech) -> AsyncIterator[bytes]:
        if key in self.invalid_keys:
            raise InvalidKey("invalid API key")
        self.calls += 1
        self.requests.append((spec, key))
        if self.cost_per_char is not None:
            speech.cost = math.ceil(len(spec.spoken_text) * self.cost_per_char)
        self.active += 1
        self.peak = max(self.peak, self.active)
        try:
            for n, start in enumerate(range(0, len(self.audio), self.piece_size)):
                if n == self.fail_after:
                    raise self.error
                if self.closed:  # like a real client after aclose
                    raise UpstreamError("client closed")
                if self.delay:
                    await asyncio.sleep(self.delay)
                yield self.audio[start : start + self.piece_size]
        finally:
            self.active -= 1

    async def subscription(self, key: str) -> Subscription:
        if key in self.invalid_keys:
            raise InvalidKey("invalid API key")
        if key in self.restricted_keys:
            return Subscription(valid=True, remaining_credits=None, resets_at=None)
        return Subscription(
            valid=True, remaining_credits=10_000, resets_at=datetime(2027, 1, 1, tzinfo=UTC)
        )

    async def aclose(self) -> None:
        self.closed = True


# Generous read timeout: a long chunk can take a while between pieces; connecting should be quick.
_TIMEOUT = httpx.Timeout(connect=5.0, read=60.0, write=10.0, pool=5.0)
# insufficient_permissions is documented; missing_permissions is what the live API sends, in
# the "status" field (see docs/elevenlabs-error-responses.md).
_RESTRICTED_KEY_CODES = {"insufficient_permissions", "missing_permissions"}
# ElevenLabs voice ids are letters and digits (e.g. nPczCjzI2devNBz1zQrb). The id goes into the URL
# path, so anything else is refused: quoting alone would let ".." through and change the endpoint.
_VOICE_ID = re.compile(r"[A-Za-z0-9]+")


class HttpElevenLabs:
    """The real client: ElevenLabs' REST API over one shared async HTTP connection pool.

    Error responses look like {"detail": {"type", "code", "message", "request_id"}} and are
    mapped by HTTP status, except where the live API differs from the docs. It sends a wrong key
    as 400 invalid_api_key, a key over its credit limit as 401 quota_exceeded, and a restricted
    key as 401 with missing_permissions in "status"; each is recognised by its code, whatever the
    status. See docs/elevenlabs-error-responses.md.
    """

    def __init__(
        self, client: httpx.AsyncClient | None = None, base_url: str = "https://api.elevenlabs.io"
    ) -> None:
        self.client = client or httpx.AsyncClient(timeout=_TIMEOUT)
        self.base_url = base_url

    def stream_speech(self, spec: ChunkSpec, key: str) -> Speech:
        return Speech(lambda speech: self._pieces(spec, key, speech))

    async def _pieces(self, spec: ChunkSpec, key: str, speech: Speech) -> AsyncIterator[bytes]:
        if not _VOICE_ID.fullmatch(spec.voice_id):
            raise ValueError(f"not an ElevenLabs voice id: {spec.voice_id!r}")
        body = {
            "text": spec.spoken_text,
            "model_id": spec.model_id,
            "voice_settings": spec.voice_settings,
            "apply_text_normalization": "on" if spec.upstream_normalization else "off",
        }
        # Neighbouring text makes the joins between chunks sound natural; absent ones are omitted.
        if spec.previous_text is not None:
            body["previous_text"] = spec.previous_text
        if spec.next_text is not None:
            body["next_text"] = spec.next_text
        try:
            async with self.client.stream(
                "POST",
                f"{self.base_url}/v1/text-to-speech/{spec.voice_id}/stream",
                params={"output_format": "mp3_44100_128"},
                headers={"xi-api-key": key},
                json=body,
            ) as response:
                if response.is_error:
                    await response.aread()
                    raise _error_for(response)
                # What ElevenLabs actually charged; it can differ from the listed per-model rate.
                cost = response.headers.get("character-cost", "")
                # isascii: isdigit() also accepts digits such as "²", which int() refuses.
                speech.cost = int(cost) if cost.isascii() and cost.isdigit() else None
                async for piece in response.aiter_bytes():
                    yield piece
        except httpx.HTTPError as error:
            raise UpstreamError(f"ElevenLabs request failed: {type(error).__name__}") from None

    async def subscription(self, key: str) -> Subscription:
        try:
            response = await self.client.get(
                f"{self.base_url}/v1/user/subscription", headers={"xi-api-key": key}
            )
        except httpx.HTTPError as error:
            raise UpstreamError(f"ElevenLabs request failed: {type(error).__name__}") from None
        if response.is_error:
            # A restricted key may generate speech without being allowed to read the account.
            if _RESTRICTED_KEY_CODES & set(_error_codes(response)):
                return Subscription(valid=True, remaining_credits=None, resets_at=None)
            raise _error_for(response)
        data = response.json()
        reset = data.get("next_character_count_reset_unix")
        return Subscription(
            valid=True,
            remaining_credits=data["character_limit"] - data["character_count"],
            resets_at=datetime.fromtimestamp(reset, UTC) if reset is not None else None,
        )

    async def aclose(self) -> None:
        await self.client.aclose()


def _error_codes(response: httpx.Response) -> list[str]:
    """The error's "code" and "status" fields, in that order, skipping absent ones.

    The docs call "status" a legacy field, but the live API still uses it, sometimes for the more
    specific reason: a restricted key is code "unauthorized" with status "missing_permissions".
    """
    try:
        body = response.json()
    except ValueError:
        return []
    # A proxy in between may answer with any JSON at all, not only ElevenLabs' {"detail": ...}.
    detail = body.get("detail") if isinstance(body, dict) else None
    if not isinstance(detail, dict):
        return []
    return [value for value in (detail.get("code"), detail.get("status")) if isinstance(value, str)]


def _error_for(response: httpx.Response) -> ElevenLabsError:
    """Map an error response to a typed error. Messages never include the API key."""
    codes = _error_codes(response)
    message = f"ElevenLabs returned {response.status_code} ({codes[0] if codes else 'no code'})"
    status = response.status_code
    if status == 402 or {"insufficient_credits", "quota_exceeded"} & set(codes):
        return OutOfCredits(message)
    # A wrong key comes back as 400 invalid_api_key from the live API, not the documented 401.
    if status in (401, 403) or "invalid_api_key" in codes:
        return InvalidKey(message)
    if status == 429:
        return RateLimited(message)
    return UpstreamError(message)
