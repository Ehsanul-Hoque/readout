"""Whose ElevenLabs key pays: the caller's own, sent in the X-ElevenLabs-Key header.

The server never stores a key and holds none of its own when hosted. In local development only,
ELEVENLABS_KEY stands in for a missing header.
"""

import hashlib
import re
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request

# Letters, digits, "_" and "-": today's keys are "sk_" plus 48 hex digits, older ones 32 hex
# digits. Only the shape is checked here; ElevenLabs itself rejects a wrong key, on the first miss.
_KEY_SHAPE = re.compile(r"[A-Za-z0-9_-]{16,128}")


def caller_key(
    request: Request, x_elevenlabs_key: Annotated[str | None, Header()] = None
) -> str | None:
    """The key for this request: the header, else the local fallback; None when there is neither.

    A header that is present but malformed is refused, never swapped for the fallback.
    """
    if x_elevenlabs_key is None:
        fallback = request.app.state.settings.elevenlabs_key
        return fallback.get_secret_value() if fallback else None
    if not _KEY_SHAPE.fullmatch(x_elevenlabs_key):
        raise HTTPException(401, "The X-ElevenLabs-Key header is not an ElevenLabs API key.")
    return x_elevenlabs_key


def required_key(key: Annotated[str | None, Depends(caller_key)]) -> str:
    if key is None:
        raise HTTPException(401, "Send your ElevenLabs API key in the X-ElevenLabs-Key header.")
    return key


def key_fingerprint(key: str) -> str:
    """A short, stable stand-in for a key in logs and rate limits; the key itself is never kept."""
    return hashlib.sha256(key.encode()).hexdigest()[:8]
