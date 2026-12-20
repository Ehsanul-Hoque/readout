"""Where chunk audio lives: the content-hash key, the chunk spec, and the AudioStore."""

import asyncio
import hashlib
import json
import os
import re
import uuid
from collections.abc import AsyncIterable, Mapping
from pathlib import Path
from typing import Any, Protocol

from botocore.exceptions import ClientError
from pydantic import BaseModel, ConfigDict

type VoiceSettings = Mapping[str, float | bool]


def chunk_key(
    *,
    spoken_text: str,
    voice_id: str,
    model_id: str,
    voice_settings: VoiceSettings,
    prep_version: str,
) -> str:
    """Name a chunk's audio by everything that changes how it sounds: 16 hex chars of sha256.

    Deliberately not inputs: the neighbouring text sent as previous_text/next_text (editing one
    paragraph must not invalidate the audio of the paragraphs around it) and playback speed (the
    phone applies it, so one recording serves every speed).
    """
    # Numbers are compared as floats, the way ChunkSpec stores them, so a setting of 1 and 1.0
    # give one key; booleans stay booleans (True is not the number 1 here).
    settings = {
        name: value if isinstance(value, bool) else float(value)
        for name, value in voice_settings.items()
    }
    # A JSON array is an unambiguous encoding: no separator can make two inputs collide.
    # sort_keys makes the settings' key order irrelevant.
    canonical = json.dumps(
        [spoken_text, voice_id, model_id, settings, prep_version],
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode()).hexdigest()[:16]


class ChunkSpec(BaseModel):
    """Everything needed to generate one chunk's audio, saved when its document is created."""

    model_config = ConfigDict(frozen=True)

    spoken_text: str
    voice_id: str
    model_id: str
    voice_settings: dict[str, float | bool]
    prep_version: str
    upstream_normalization: bool
    previous_text: str | None = None
    next_text: str | None = None

    @property
    def key(self) -> str:
        return chunk_key(
            spoken_text=self.spoken_text,
            voice_id=self.voice_id,
            model_id=self.model_id,
            voice_settings=self.voice_settings,
            prep_version=self.prep_version,
        )


class AudioStore(Protocol):
    """Chunk specs and audio, addressed by chunk key: DiskStore now, R2Store when hosted."""

    async def put_spec(self, spec: ChunkSpec) -> None: ...
    async def get_spec(self, key: str) -> ChunkSpec | None: ...
    async def audio_size(self, key: str) -> int | None: ...
    async def read_audio(self, key: str, start: int = 0, end: int | None = None) -> bytes: ...
    async def write_audio(self, key: str, pieces: AsyncIterable[bytes]) -> None:
        """Store the audio only once every piece has arrived; a failed stream stores nothing."""
        ...


_KEY = re.compile(r"[0-9a-f]{16}")


def _checked(key: str) -> str:
    # Keys arrive from URLs: anything but 16 lowercase hex chars could reach outside the store.
    if not _KEY.fullmatch(key):
        raise ValueError(f"not a chunk key: {key!r}")
    return key


class DiskStore:
    """AudioStore on a local folder: specs/<key>.json and audio/<key>.mp3.

    Reads and writes run in a worker thread so they don't block the event loop; only the small
    cleanup after a failed write runs inline.
    """

    def __init__(self, root: Path) -> None:
        self.specs = root / "specs"
        self.audio = root / "audio"

    async def put_spec(self, spec: ChunkSpec) -> None:
        # Same key means same content, so rewriting an existing spec is harmless.
        path = self.specs / f"{spec.key}.json"
        await asyncio.to_thread(_write_atomically, path, spec.model_dump_json().encode())

    async def get_spec(self, key: str) -> ChunkSpec | None:
        path = self.specs / f"{_checked(key)}.json"
        data = await asyncio.to_thread(_read_or_none, path)
        return None if data is None else ChunkSpec.model_validate_json(data)

    async def audio_size(self, key: str) -> int | None:
        path = self.audio / f"{_checked(key)}.mp3"
        return await asyncio.to_thread(_size_or_none, path)

    async def read_audio(self, key: str, start: int = 0, end: int | None = None) -> bytes:
        """Bytes [start, end) of a chunk's audio; end=None reads to the end."""
        path = self.audio / f"{_checked(key)}.mp3"
        return await asyncio.to_thread(_read_range, path, start, end)

    async def write_audio(self, key: str, pieces: AsyncIterable[bytes]) -> None:
        """Write to a temporary file and rename it only when the stream completes, so a dropped
        upstream connection can never leave a truncated file that would be served as a hit."""
        final = self.audio / f"{_checked(key)}.mp3"
        await asyncio.to_thread(final.parent.mkdir, parents=True, exist_ok=True)
        temporary = final.with_name(f"{final.name}.{uuid.uuid4().hex}.part")
        file = await asyncio.to_thread(temporary.open, "wb")
        try:
            async for piece in pieces:
                await asyncio.to_thread(file.write, piece)
            await asyncio.to_thread(file.close)
            await asyncio.to_thread(os.replace, temporary, final)
        except BaseException:
            file.close()
            temporary.unlink(missing_ok=True)
            raise


def _write_atomically(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f"{path.name}.{uuid.uuid4().hex}.part")
    temporary.write_bytes(data)
    os.replace(temporary, path)


def _read_or_none(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except FileNotFoundError:
        return None


def _size_or_none(path: Path) -> int | None:
    try:
        return path.stat().st_size
    except FileNotFoundError:
        return None


def _read_range(path: Path, start: int, end: int | None) -> bytes:
    with path.open("rb") as file:
        file.seek(start)
        return file.read() if end is None else file.read(max(0, end - start))


class R2Store:
    """AudioStore on a Cloudflare R2 bucket over its S3 API: specs/<key>.json and audio/<key>.mp3.

    boto3 is synchronous, so every call runs in a worker thread, as DiskStore's file I/O does.
    """

    def __init__(self, client: Any, bucket: str) -> None:
        self.client = client  # a boto3 S3 client pointed at R2's endpoint
        self.bucket = bucket

    async def put_spec(self, spec: ChunkSpec) -> None:
        """Refresh the chunk's audio age if the audio exists, then write the spec.

        R2's lifecycle rule expires each object by its last write. A spec is rewritten whenever
        anyone generates the same text, so without the refresh its audio could expire first and
        the next play would generate, and charge for, a chunk the app shows as cached.
        """
        # Audio first: if the refresh fails, no spec newer than its audio is ever written.
        if await self.audio_size(spec.key) is not None:
            await asyncio.to_thread(self._touch, f"audio/{spec.key}.mp3")
        await asyncio.to_thread(
            self._put, f"specs/{spec.key}.json", spec.model_dump_json().encode(), _JSON
        )

    async def get_spec(self, key: str) -> ChunkSpec | None:
        data = await asyncio.to_thread(self._get, f"specs/{_checked(key)}.json")
        return None if data is None else ChunkSpec.model_validate_json(data)

    async def audio_size(self, key: str) -> int | None:
        try:
            head = await asyncio.to_thread(
                self.client.head_object, Bucket=self.bucket, Key=f"audio/{_checked(key)}.mp3"
            )
        except ClientError as error:
            if _missing(error):
                return None
            raise
        return head["ContentLength"]

    async def read_audio(self, key: str, start: int = 0, end: int | None = None) -> bytes:
        """Bytes [start, end) of a chunk's audio; end=None reads to the end."""
        if end is not None and end <= start:
            return b""  # an empty span, as DiskStore reads it (S3 would refuse the range)
        # An HTTP Range is inclusive at both ends.
        byte_range = f"bytes={start}-" if end is None else f"bytes={start}-{end - 1}"
        name = f"audio/{_checked(key)}.mp3"
        data = await asyncio.to_thread(self._get, name, byte_range)
        if data is None:
            raise FileNotFoundError(name)  # gone since its size was read, as DiskStore reports it
        return data

    async def write_audio(self, key: str, pieces: AsyncIterable[bytes]) -> None:
        """Collect the whole chunk in memory (well under 1 MB) and upload it only when the stream
        completes, so a dropped upstream connection never leaves a truncated object."""
        name = f"audio/{_checked(key)}.mp3"
        data = b"".join([piece async for piece in pieces])
        await asyncio.to_thread(self._put, name, data, _MP3)

    def _put(self, name: str, data: bytes, content_type: str) -> None:
        self.client.put_object(Bucket=self.bucket, Key=name, Body=data, ContentType=content_type)

    def _touch(self, name: str) -> None:
        # A copy onto the same key is a new write with the same bytes; S3 requires REPLACE for it.
        self.client.copy_object(
            Bucket=self.bucket,
            Key=name,
            CopySource={"Bucket": self.bucket, "Key": name},
            MetadataDirective="REPLACE",
            ContentType=_MP3,  # REPLACE drops what it isn't given, the content type included
        )

    def _get(self, name: str, byte_range: str | None = None) -> bytes | None:
        extra = {"Range": byte_range} if byte_range else {}
        try:
            response = self.client.get_object(Bucket=self.bucket, Key=name, **extra)
        except ClientError as error:
            if _missing(error):
                return None
            raise
        return response["Body"].read()


_JSON = "application/json"
_MP3 = "audio/mpeg"


def _missing(error: ClientError) -> bool:
    return error.response.get("Error", {}).get("Code") in {"404", "NoSuchKey", "NotFound"}
