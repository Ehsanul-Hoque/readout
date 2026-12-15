"""Serving one chunk's audio: from the store when it is cached, from ElevenLabs when it is not.

A miss streams ElevenLabs' audio to the caller as it arrives and keeps a copy in memory; the copy
goes to the store only once the stream completes, so a failed generation never becomes a hit.
"""

import re
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

from app.eleven import ElevenLabsClient, UpstreamError
from app.store import AudioStore, ChunkSpec


class ChunkNotFound(Exception):
    """No spec under this hash: the app should post its document again."""


class KeyRequired(Exception):
    """The audio isn't cached, and generating it needs the caller's ElevenLabs key."""


class RangeNotSatisfiable(Exception):
    def __init__(self, size: int) -> None:
        super().__init__(f"range outside the {size}-byte audio")
        self.size = size


@dataclass(frozen=True)
class ChunkAudio:
    status: int
    body: AsyncIterator[bytes]
    headers: dict[str, str] = field(default_factory=dict)


# Chunk hashes are 16 lowercase hex digits (see store.chunk_key); anything else can't exist.
_HASH = re.compile(r"[0-9a-f]{16}")
# One "bytes=first-last" range; either side may be empty ("100-" to the end, "-50" the last 50).
_BYTE_RANGE = re.compile(r"bytes=(\d*)-(\d*)")


def requested_span(range_header: str | None, size: int) -> tuple[int, int] | None:
    """The [start, end) a Range header asks for, or None to send the whole audio.

    Follows RFC 9110: a header that is malformed, invalid (last before first) or asks for
    several ranges is ignored. A range that starts past the end raises RangeNotSatisfiable.
    """
    match = _BYTE_RANGE.fullmatch(range_header or "")
    if not match or match.group(1) == match.group(2) == "":
        return None
    first, last = match.groups()
    if not first:  # a suffix: the last N bytes
        if int(last) == 0:
            raise RangeNotSatisfiable(size)
        return max(0, size - int(last)), size
    start = int(first)
    if last and int(last) < start:
        return None
    if start >= size:
        raise RangeNotSatisfiable(size)
    return start, size if not last else min(int(last) + 1, size)


class ChunkService:
    def __init__(self, store: AudioStore, eleven: ElevenLabsClient) -> None:
        self.store = store
        self.eleven = eleven

    async def serve(self, key: str, api_key: str | None, range_header: str | None) -> ChunkAudio:
        """The audio for one chunk hash. A hit needs no key and honours Range; a miss doesn't.

        Raises ChunkNotFound, KeyRequired or RangeNotSatisfiable, or an ElevenLabsError when a
        miss fails before its first byte. A failure after that ends the body stream instead.
        """
        if not _HASH.fullmatch(key):
            raise ChunkNotFound(key)
        size = await self.store.audio_size(key)
        if size is not None:
            return self._hit(key, size, range_header)
        spec = await self.store.get_spec(key)
        if spec is None:
            raise ChunkNotFound(key)
        if api_key is None:
            raise KeyRequired(key)
        return await self._miss(key, spec, api_key)

    def _hit(self, key: str, size: int, range_header: str | None) -> ChunkAudio:
        span = requested_span(range_header, size)
        start, end = span or (0, size)
        headers = {
            "Content-Length": str(end - start),
            "Accept-Ranges": "bytes",
            "X-Readout-Cache": "hit",
            "X-Readout-Credits": "0",
        }
        if span:
            headers["Content-Range"] = f"bytes {start}-{end - 1}/{size}"
        return ChunkAudio(206 if span else 200, self._read(key, start, end), headers)

    async def _miss(self, key: str, spec: ChunkSpec, api_key: str) -> ChunkAudio:
        upstream = aiter(self.eleven.stream_speech(spec, api_key))
        # Waiting for the first piece means an upstream refusal (bad key, no credits, rate
        # limit) still becomes a proper error response: nothing has been sent to the caller yet.
        first = await anext(upstream, None)
        if not first:
            raise UpstreamError("ElevenLabs sent no audio")
        headers = {
            "X-Readout-Cache": "miss",
            "X-Readout-Credits": str(len(spec.spoken_text)),
        }
        return ChunkAudio(200, self._tee(key, first, upstream), headers)

    async def _tee(
        self, key: str, first: bytes, upstream: AsyncIterator[bytes]
    ) -> AsyncIterator[bytes]:
        """Yield each piece to the caller, then store them all once the stream has completed."""
        pieces = [first]
        yield first
        async for piece in upstream:
            pieces.append(piece)
            yield piece
        await self.store.write_audio(key, _replay(pieces))

    async def _read(self, key: str, start: int, end: int) -> AsyncIterator[bytes]:
        yield await self.store.read_audio(key, start, end)


async def _replay(pieces: list[bytes]) -> AsyncIterator[bytes]:
    for piece in pieces:
        yield piece
