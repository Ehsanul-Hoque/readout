"""Serving one chunk's audio: from the store when it is cached, from ElevenLabs when it is not.

A miss starts a generation: a background task that streams ElevenLabs' audio into memory and
writes it to the store only once the stream completes, so a failed generation never becomes a
hit. Callers read the generation as it grows. A second request for the same chunk joins the one
already running instead of paying again, and at most MAX_UPSTREAM generations talk to ElevenLabs
at once.
"""

import asyncio
import contextlib
import logging
import re
import time
from collections.abc import AsyncIterator
from dataclasses import dataclass, field

from app.eleven import ElevenLabsClient, Speech, UpstreamError
from app.keys import key_fingerprint
from app.limits import SlidingWindow
from app.store import AudioStore, ChunkSpec


class ChunkNotFound(Exception):
    """No spec under this hash: the app should post its document again."""


class NotCached(ChunkNotFound):
    """A cached-only request for audio that isn't stored: generating it needs consent."""


class KeyRequired(Exception):
    """The audio isn't cached, and generating it needs the caller's ElevenLabs key."""


class TooManyMisses(Exception):
    """This key has started too many generations recently."""

    def __init__(self, retry_after: float) -> None:
        super().__init__(f"retry in {retry_after:.0f} s")
        self.retry_after = retry_after


class RangeNotSatisfiable(Exception):
    def __init__(self, size: int) -> None:
        super().__init__(f"range outside the {size}-byte audio")
        self.size = size


@dataclass(frozen=True)
class ChunkAudio:
    status: int
    body: AsyncIterator[bytes]
    headers: dict[str, str] = field(default_factory=dict)


logger = logging.getLogger("readout.chunks")

# Chunk hashes are 16 lowercase hex digits (see store.chunk_key); anything else can't exist.
_HASH = re.compile(r"[0-9a-f]{16}")
# One "bytes=first-last" range; either side may be empty ("100-" to the end, "-50" the last 50).
# Positions are capped at 18 digits, far past any chunk, so int() never sees a hostile number.
_BYTE_RANGE = re.compile(r"bytes=(\d{0,18})-(\d{0,18})")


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


# The free ElevenLabs plan runs two eleven_multilingual_v2 requests at once and queues the rest;
# capping here too keeps a small server's memory and connections bounded. The cap is global,
# across all callers' keys.
MAX_UPSTREAM = 2
# Cloud Run allows 10 s between SIGTERM and SIGKILL; generations get most of it to finish.
SHUTDOWN_GRACE_SECONDS = 8.0


class _Generation:
    """One chunk's audio as ElevenLabs produces it.

    Any number of readers can follow it, each from the first piece, so a request that joins late
    gets exactly the bytes the first one got.
    """

    def __init__(self, cost: int) -> None:
        self.cost = cost  # credits charged: an upper bound until ElevenLabs reports the real one
        self.pieces: list[bytes] = []
        self.error: BaseException | None = None
        self.done = False
        self._changed = asyncio.Event()

    def add(self, piece: bytes) -> None:
        self.pieces.append(piece)
        self._wake()

    def finish(self) -> None:
        self.done = True
        self._wake()

    def fail(self, error: BaseException) -> None:
        self.error = error
        self._wake()

    def _wake(self) -> None:
        self._changed.set()
        self._changed = asyncio.Event()

    async def read(self) -> AsyncIterator[bytes]:
        sent = 0
        while True:
            changed = self._changed  # taken first, so a piece added while we yield isn't missed
            while sent < len(self.pieces):
                yield self.pieces[sent]
                sent += 1
            if self.error is not None:
                raise self.error
            if self.done:
                return
            await changed.wait()


class ChunkService:
    def __init__(
        self, store: AudioStore, eleven: ElevenLabsClient, misses: SlidingWindow | None = None
    ) -> None:
        self.store = store
        self.eleven = eleven
        self.misses = misses  # per key: how many generations a key may start
        self._in_flight: dict[str, _Generation] = {}
        self._upstream_slots = asyncio.Semaphore(MAX_UPSTREAM)
        self._tasks: set[asyncio.Task[None]] = set()  # held so running tasks aren't collected

    async def serve(
        self, key: str, api_key: str | None, range_header: str | None, cached_only: bool = False
    ) -> ChunkAudio:
        """The audio for one chunk hash. A hit needs no key and honours Range; a miss doesn't.

        With `cached_only`, a miss that would start a generation raises NotCached instead.
        Raises ChunkNotFound, KeyRequired, RangeNotSatisfiable or TooManyMisses, or an
        ElevenLabsError when a miss fails before its first byte. A failure after that ends the
        body stream instead.
        A request that joins a running generation shares its outcome: if the starter's key is
        refused (401, 402), the joiner gets that error too, and a retry starts afresh with its
        own key.
        """
        if not _HASH.fullmatch(key):
            raise ChunkNotFound(key)
        # Looked up before the store reads as well as after them: a generation that finishes
        # while this request reads the store has left _in_flight but may not have been stored
        # when audio_size looked, so only this first lookup catches it.
        running = self._in_flight.get(key)
        if running is not None and api_key is not None:
            return await self._listen(running, starter=False)
        size = await self.store.audio_size(key)
        if size is not None:
            return self._hit(key, size, range_header)
        spec = await self.store.get_spec(key)
        if spec is None:
            raise ChunkNotFound(key)
        # The app marks chunks its listener didn't agree to pay for: never generate those. Joining
        # is free, including a generation that began during the store reads (joined just below).
        if cached_only and key not in self._in_flight:
            raise NotCached(key)
        if api_key is None:
            raise KeyRequired(key)
        # Checked again after the awaits above, with no await before _start, so two requests for
        # the same chunk can't both start a generation.
        running = self._in_flight.get(key)
        if running is not None:
            return await self._listen(running, starter=False)
        # Only a generation this request starts is limited: hits and joiners spend nothing.
        # The limiter sees a hash of the key, never the key itself.
        if self.misses is not None:
            wait = self.misses.take(key_fingerprint(api_key))
            if wait is not None:
                raise TooManyMisses(wait)
        return await self._listen(self._start(key, spec, api_key), starter=True)

    async def aclose(self, grace_seconds: float = SHUTDOWN_GRACE_SECONDS) -> None:
        """Wait for running generations, whose credits are already spent, so their audio is
        stored; cancel any still running after `grace_seconds`."""
        if not self._tasks:
            return
        _, unfinished = await asyncio.wait(set(self._tasks), timeout=grace_seconds)
        for task in unfinished:
            task.cancel()
        await asyncio.gather(*unfinished, return_exceptions=True)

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

    async def _read(self, key: str, start: int, end: int) -> AsyncIterator[bytes]:
        yield await self.store.read_audio(key, start, end)

    def _start(self, key: str, spec: ChunkSpec, api_key: str) -> _Generation:
        # Until ElevenLabs reports what it charged: at most one credit per spoken character.
        generation = _Generation(cost=len(spec.spoken_text))
        self._in_flight[key] = generation
        task = asyncio.create_task(self._generate(key, spec, api_key, generation))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return generation

    async def _generate(
        self, key: str, spec: ChunkSpec, api_key: str, generation: _Generation
    ) -> None:
        fingerprint = key_fingerprint(api_key)
        started = time.monotonic()
        try:
            async with self._upstream_slots:
                called = time.monotonic()
                speech = self.eleven.stream_speech(spec, api_key)
                async with contextlib.aclosing(speech):
                    async for piece in speech:
                        if not generation.pieces:
                            self._first_piece(generation, speech, key, fingerprint, started, called)
                        generation.add(piece)
            if not generation.pieces:
                raise UpstreamError("ElevenLabs sent no audio")
            await self.store.write_audio(key, _replay(generation.pieces))
            generation.finish()
            logger.info(
                "stored chunk=%s bytes=%d credits=%d total_ms=%d",
                key,
                sum(map(len, generation.pieces)),
                generation.cost,
                (time.monotonic() - started) * 1000,
            )
        except Exception as error:
            # The error's type only: messages are written to be safe, but a log is no place to
            # find out that one wasn't.
            logger.warning(
                "generation failed chunk=%s key=%s error=%s", key, fingerprint, type(error).__name__
            )
            generation.fail(error)
        except asyncio.CancelledError:
            generation.fail(UpstreamError("generation cancelled"))
            raise
        finally:
            del self._in_flight[key]

    @staticmethod
    def _first_piece(
        generation: _Generation,
        speech: Speech,
        key: str,
        fingerprint: str,
        started: float,
        called: float,
    ) -> None:
        if speech.cost is not None:
            generation.cost = speech.cost
        logger.info(
            "first byte chunk=%s key=%s queued_ms=%d ttfb_ms=%d",
            key,
            fingerprint,
            (called - started) * 1000,
            (time.monotonic() - called) * 1000,
        )

    async def _listen(self, generation: _Generation, starter: bool) -> ChunkAudio:
        reader = generation.read()
        # Waiting for the first piece means an upstream refusal (bad key, no credits, rate
        # limit) still becomes a proper error response: nothing has been sent to the caller yet.
        # By then ElevenLabs has reported what it charged. A joiner was charged nothing.
        first = await anext(reader)
        credits = generation.cost if starter else 0
        headers = {"X-Readout-Cache": "miss", "X-Readout-Credits": str(credits)}
        return ChunkAudio(200, _prepend(first, reader), headers)


async def _prepend(first: bytes, rest: AsyncIterator[bytes]) -> AsyncIterator[bytes]:
    yield first
    async for piece in rest:
        yield piece


async def _replay(pieces: list[bytes]) -> AsyncIterator[bytes]:
    for piece in pieces:
        yield piece
