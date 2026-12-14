"""Where chunk audio lives: the content-hash key, and (next) the AudioStore it addresses."""

import hashlib
import json
from collections.abc import Mapping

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
    # A JSON array is an unambiguous encoding: no separator can make two inputs collide.
    # sort_keys makes the settings' key order irrelevant.
    canonical = json.dumps(
        [spoken_text, voice_id, model_id, dict(voice_settings), prep_version],
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    return hashlib.sha256(canonical.encode()).hexdigest()[:16]
