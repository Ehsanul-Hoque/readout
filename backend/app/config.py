"""Server settings, read from environment variables (and a local .env file in development)."""

from pathlib import Path
from typing import Literal

from pydantic import PositiveInt, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # Where chunk specs and audio live: "disk" locally and in tests, "r2" when hosted.
    store: Literal["disk", "r2"] = "disk"
    # Where chunk specs and audio are cached when running locally (DiskStore).
    store_dir: Path = Path(".audio-cache")
    # The R2 bucket and an R2 API token's S3 credentials, all required when store is "r2".
    r2_account_id: str | None = None
    r2_bucket: str | None = None
    r2_access_key_id: str | None = None
    r2_secret_access_key: SecretStr | None = None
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

    @model_validator(mode="after")
    def _r2_settings_complete(self) -> "Settings":
        # Fail at startup, naming what to set, rather than on the first request that needs R2.
        if self.store == "r2":
            names = ("r2_account_id", "r2_bucket", "r2_access_key_id", "r2_secret_access_key")
            # An empty value (NAME= in .env, an empty secret) is as missing as an absent one.
            missing = [name.upper() for name in names if not getattr(self, name)]
            if missing:
                raise ValueError(f"STORE=r2 needs {', '.join(missing)}")
        return self
