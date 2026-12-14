"""Talking to ElevenLabs: the client protocol, its typed errors, and a fake for dev and tests."""

import asyncio
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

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


class ElevenLabsClient(Protocol):
    """Text to speech for one chunk, streamed; and the caller's credit balance."""

    def stream_speech(self, spec: ChunkSpec, key: str) -> AsyncIterator[bytes]:
        """MP3 bytes as they are generated. Raises an ElevenLabsError, before or mid-stream."""
        ...

    async def subscription(self, key: str) -> Subscription: ...


class FakeElevenLabs:
    """Plays a bundled one-second MP3 instead of calling ElevenLabs: no network, no credits.

    The default client in development and tests. Knobs let tests make it slow, fail at a
    chosen piece (0 = before the first byte), or reject particular keys; `calls` counts
    generations so tests can prove a chunk was generated exactly once.
    """

    def __init__(
        self,
        audio: bytes | None = None,
        piece_size: int = 4096,
        delay: float = 0.0,
        fail_after: int | None = None,
        error: ElevenLabsError | None = None,
        invalid_keys: frozenset[str] = frozenset(),
    ) -> None:
        self.audio = FAKE_SPEECH.read_bytes() if audio is None else audio
        self.piece_size = piece_size
        self.delay = delay
        self.fail_after = fail_after
        self.error = error or UpstreamError("fake failure")
        self.invalid_keys = invalid_keys
        self.calls = 0

    async def stream_speech(self, spec: ChunkSpec, key: str) -> AsyncIterator[bytes]:
        if key in self.invalid_keys:
            raise InvalidKey("invalid API key")
        self.calls += 1
        for n, start in enumerate(range(0, len(self.audio), self.piece_size)):
            if n == self.fail_after:
                raise self.error
            if self.delay:
                await asyncio.sleep(self.delay)
            yield self.audio[start : start + self.piece_size]

    async def subscription(self, key: str) -> Subscription:
        if key in self.invalid_keys:
            raise InvalidKey("invalid API key")
        return Subscription(
            valid=True, remaining_credits=10_000, resets_at=datetime(2027, 1, 1, tzinfo=UTC)
        )
