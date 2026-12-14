"""Server settings, read from environment variables (and a local .env file in development)."""

from pathlib import Path

from pydantic import PositiveInt, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Where chunk specs and audio are cached when running locally (DiskStore).
    store_dir: Path = Path(".audio-cache")
    # True by default so development and tests never spend credits; set ELEVENLABS_FAKE=0 to
    # call the real API.
    elevenlabs_fake: bool = True
    # Local-development fallback, used only when a request sends no X-ElevenLabs-Key header.
    # Never set it on a hosted server: there, every request carries the caller's own key.
    elevenlabs_key: SecretStr | None = None
    # Per client IP, for POST /v1/documents.
    documents_per_minute: PositiveInt = 20
    # Per API key, for chunk requests that have to call ElevenLabs.
    misses_per_minute: PositiveInt = 30
