"""The voices the app offers: a short list of calm ElevenLabs premade narrators."""

from pydantic import BaseModel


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
