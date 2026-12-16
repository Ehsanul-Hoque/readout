"""Turning pasted text into a manifest: the chunk list the app shows before any audio exists.

Building a manifest spends no credits. Each chunk's spec is written to the store so that a later
GET of its hash knows what to generate; the manifest says which chunks are already cached and
what the rest would cost.
"""

import asyncio

from pydantic import BaseModel, Field, field_validator

from app.experiments import assign_variant
from app.store import AudioStore, ChunkSpec
from app.textprep import Variant, prepare_document
from app.voices import MODEL_ID, VOICE_SETTINGS, VOICES

_VOICE_IDS = frozenset(voice.id for voice in VOICES)


class DocumentRequest(BaseModel):
    text: str
    voice_id: str
    # The app's install id picks the text-preparation variant; without one, it's "rules".
    install_id: str | None = Field(default=None, min_length=1, max_length=128)

    @field_validator("voice_id")
    @classmethod
    def _known_voice(cls, voice_id: str) -> str:
        if voice_id not in _VOICE_IDS:
            raise ValueError("unknown voice; pick one from GET /v1/voices")
        return voice_id


class ManifestChunk(BaseModel):
    index: int
    hash: str
    source_text: str
    spoken_text: str
    chars: int
    cached: bool
    url: str


class Manifest(BaseModel):
    prep_version: str
    variant: Variant
    model_id: str
    # An upper bound: one credit per spoken character, the listed rate for the model. What a
    # miss actually costs is reported with its audio (X-Readout-Credits), from ElevenLabs.
    estimated_credits: int
    chunks: list[ManifestChunk]


async def build_manifest(request: DocumentRequest, store: AudioStore) -> Manifest:
    """Prepare and chunk the text, store every chunk spec, and describe the result.

    Raises a textprep DocumentError for empty or over-long text.
    """
    # Text preparation is pure CPU work; a long document shouldn't stall other requests.
    variant = assign_variant(request.install_id) if request.install_id else Variant.RULES
    document = await asyncio.to_thread(prepare_document, request.text, variant)
    specs = [
        ChunkSpec(
            spoken_text=chunk.spoken_text,
            voice_id=request.voice_id,
            model_id=MODEL_ID,
            voice_settings=VOICE_SETTINGS,
            prep_version=document.prep_version,
            upstream_normalization=document.upstream_normalization,
            previous_text=chunk.previous_text,
            next_text=chunk.next_text,
        )
        for chunk in document.chunks
    ]
    await asyncio.gather(*(store.put_spec(spec) for spec in specs))
    sizes = await asyncio.gather(*(store.audio_size(spec.key) for spec in specs))

    chunks = [
        ManifestChunk(
            index=chunk.index,
            hash=spec.key,
            source_text=chunk.source_text,
            spoken_text=chunk.spoken_text,
            chars=len(chunk.spoken_text),
            cached=size is not None,
            url=f"/v1/chunks/{spec.key}.mp3",
        )
        for chunk, spec, size in zip(document.chunks, specs, sizes, strict=True)
    ]
    return Manifest(
        prep_version=document.prep_version,
        variant=document.variant,
        model_id=MODEL_ID,
        estimated_credits=sum(chunk.chars for chunk in chunks if not chunk.cached),
        chunks=chunks,
    )
