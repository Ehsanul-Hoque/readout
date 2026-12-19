from pathlib import Path

import pytest

from app.config import Settings

SECRET = "sk_test_do_not_print_me"


@pytest.fixture(autouse=True)
def clean_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in (
        "STORE_DIR",
        "ELEVENLABS_FAKE",
        "ELEVENLABS_KEY",
        "DOCUMENTS_PER_MINUTE",
        "MISSES_PER_MINUTE",
        "STORE",
        "R2_ACCOUNT_ID",
        "R2_BUCKET",
        "R2_ACCESS_KEY_ID",
        "R2_SECRET_ACCESS_KEY",
    ):
        monkeypatch.delenv(name, raising=False)


def test_defaults_are_safe_for_local_development() -> None:
    settings = Settings(_env_file=None)

    assert settings.elevenlabs_fake is True  # no credits spent unless asked
    assert settings.elevenlabs_key is None
    assert settings.store == "disk"  # no cloud account needed to develop or test
    assert settings.store_dir == Path(".audio-cache")
    assert settings.documents_per_minute == 20
    assert settings.misses_per_minute == 30


def test_environment_variables_override_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("STORE_DIR", "/tmp/audio")
    monkeypatch.setenv("ELEVENLABS_FAKE", "0")
    monkeypatch.setenv("ELEVENLABS_KEY", SECRET)
    monkeypatch.setenv("MISSES_PER_MINUTE", "5")

    settings = Settings(_env_file=None)

    assert settings.store_dir == Path("/tmp/audio")
    assert settings.elevenlabs_fake is False
    assert settings.elevenlabs_key is not None
    assert settings.elevenlabs_key.get_secret_value() == SECRET
    assert settings.misses_per_minute == 5


def test_dotenv_in_the_working_directory_is_read(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / ".env").write_text("ELEVENLABS_FAKE=0\nSTORE_DIR=cache\n")
    monkeypatch.chdir(tmp_path)

    settings = Settings()  # as the server builds it: no explicit env file

    assert settings.elevenlabs_fake is False
    assert settings.store_dir == Path("cache")


def test_the_key_never_appears_when_settings_are_printed_or_dumped() -> None:
    settings = Settings(_env_file=None, elevenlabs_key=SECRET, r2_secret_access_key=SECRET)

    for shown in (repr(settings), str(settings), settings.model_dump_json()):
        assert SECRET not in shown


def test_rate_limits_must_be_positive() -> None:
    with pytest.raises(ValueError):
        Settings(_env_file=None, misses_per_minute=0)


R2 = {
    "r2_account_id": "0123456789abcdef0123456789abcdef",
    "r2_bucket": "readout-audio",
    "r2_access_key_id": "test-access-key-id",
    "r2_secret_access_key": SECRET,
}


def test_r2_store_needs_every_r2_setting() -> None:
    with pytest.raises(ValueError) as missing:
        Settings(_env_file=None, store="r2", r2_bucket="readout-audio")

    # The message names what to set, so a misconfigured deploy fails at startup, not on a play.
    for name in ("R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY"):
        assert name in str(missing.value)
    assert "R2_BUCKET" not in str(missing.value)


def test_r2_store_treats_empty_settings_as_missing() -> None:
    with pytest.raises(ValueError, match="R2_BUCKET, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY"):
        Settings(
            _env_file=None,
            store="r2",
            **{**R2, "r2_bucket": "", "r2_access_key_id": "", "r2_secret_access_key": ""},
        )


def test_r2_store_with_every_setting_is_accepted() -> None:
    assert Settings(_env_file=None, store="r2", **R2).store == "r2"


def test_only_disk_or_r2_is_a_store() -> None:
    with pytest.raises(ValueError):
        Settings(_env_file=None, store="s3")
