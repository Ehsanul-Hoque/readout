"""The voices the app offers: a short list of calm ElevenLabs premade narrators."""

from pydantic import BaseModel

# Every chunk is spoken with this model and these settings, so they are part of each chunk's
# cache key. Playback speed is not: the phone applies it. eleven_multilingual_v2 costs one
# credit per character.
MODEL_ID = "eleven_multilingual_v2"
VOICE_SETTINGS: dict[str, float | bool] = {
    "stability": 0.5,
    "similarity_boost": 0.75,
    "style": 0.0,
    "use_speaker_boost": True,
}


class Voice(BaseModel):
    id: str
    name: str
    description: str
    # ElevenLabs' public sample of the voice. It plays without a key, so it costs nothing. It is
    # fixed here because the hosted server holds no key to look it up (checked with the CLI).
    preview_url: str


# A woman after each man; Brian stays first, so the app's default voice is unchanged.
VOICES: tuple[Voice, ...] = (
    Voice(
        id="nPczCjzI2devNBz1zQrb",
        name="Brian",
        description="Deep, resonant and comforting. American, middle-aged.",
        preview_url="https://api.us.elevenlabs.io/v1/voices/nPczCjzI2devNBz1zQrb/previews/audio?payload=eyJ2b2ljZV9zb3VyY2UiOiJwcmVtYWRlIiwiZmlsZW5hbWUiOiIyZGQzZTcyYy00ZmQzLTQyZjEtOTNlYS1hYmM1ZDRlNWFhMWQubXAzIiwidGltZXN0YW1wIjoxNzk3NjA5NjAwMDAwMDAwfQ%3D%3D",
    ),
    Voice(
        id="hpp4J3VqNfWAUOO0d1Us",
        name="Bella",
        description="Professional, bright and warm. American, middle-aged.",
        preview_url="https://storage.googleapis.com/eleven-public-prod/premade/voices/hpp4J3VqNfWAUOO0d1Us/dab0f5ba-3aa4-48a8-9fad-f138fea1126d.mp3",
    ),
    Voice(
        id="cjVigY5qzO86Huf0OWal",
        name="Eric",
        description="Smooth and trustworthy. American, middle-aged.",
        preview_url="https://storage.googleapis.com/eleven-public-prod/premade/voices/cjVigY5qzO86Huf0OWal/d098fda0-6456-4030-b3d8-63aa048c9070.mp3",
    ),
    Voice(
        id="EXAVITQu4vr4xnSDxMaL",
        name="Sarah",
        description="Mature, reassuring and confident. American, young.",
        preview_url="https://storage.googleapis.com/eleven-public-prod/premade/voices/EXAVITQu4vr4xnSDxMaL/01a3e33c-6e99-4ee7-8543-ff2216a32186.mp3",
    ),
    Voice(
        id="onwK4e9ZLuTAKqWW03F9",
        name="Daniel",
        description="Steady broadcaster. British, middle-aged.",
        preview_url="https://api.us.elevenlabs.io/v1/voices/onwK4e9ZLuTAKqWW03F9/previews/audio?payload=eyJ2b2ljZV9zb3VyY2UiOiJwcmVtYWRlIiwiZmlsZW5hbWUiOiI3ZWVlMDIzNi0xYTcyLTRiODYtYjMwMy01ZGNhZGMwMDdiYTkubXAzIiwidGltZXN0YW1wIjoxNzk3NjA5NjAwMDAwMDAwfQ%3D%3D",
    ),
    Voice(
        id="Xb7hH8MSUJpSbSDYk0k2",
        name="Alice",
        description="Clear, engaging educator. British, middle-aged.",
        preview_url="https://storage.googleapis.com/eleven-public-prod/premade/voices/Xb7hH8MSUJpSbSDYk0k2/d10f7534-11f6-41fe-a012-2de1e482d336.mp3",
    ),
    Voice(
        id="JBFqnCBsd6RMkjVDRZzb",
        name="George",
        description="Warm, captivating storyteller. British, middle-aged.",
        preview_url="https://api.us.elevenlabs.io/v1/voices/JBFqnCBsd6RMkjVDRZzb/previews/audio?payload=eyJ2b2ljZV9zb3VyY2UiOiJwcmVtYWRlIiwiZmlsZW5hbWUiOiJlNjIwNmQxYS0wNzIxLTQ3ODctYWFmYi0wNmE2ZTcwNWNhYzUubXAzIiwidGltZXN0YW1wIjoxNzk3NjA5NjAwMDAwMDAwfQ%3D%3D",
    ),
    Voice(
        id="pFZP5JQG7iQjIQuC4Bku",
        name="Lily",
        description="Velvety and confident. British, middle-aged.",
        preview_url="https://storage.googleapis.com/eleven-public-prod/premade/voices/pFZP5JQG7iQjIQuC4Bku/89b68b35-b3dd-4348-a84a-a3c13a3c2b30.mp3",
    ),
)
