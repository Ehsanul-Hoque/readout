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


VOICES: tuple[Voice, ...] = (
    Voice(
        id="nPczCjzI2devNBz1zQrb",
        name="Brian",
        description="Deep, resonant and comforting. American, middle-aged.",
    ),
    Voice(
        id="cjVigY5qzO86Huf0OWal",
        name="Eric",
        description="Smooth and trustworthy. American, middle-aged.",
    ),
    Voice(
        id="onwK4e9ZLuTAKqWW03F9",
        name="Daniel",
        description="Steady broadcaster. British, middle-aged.",
    ),
    Voice(
        id="JBFqnCBsd6RMkjVDRZzb",
        name="George",
        description="Warm, captivating storyteller. British, middle-aged.",
    ),
)
