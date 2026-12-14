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
    ):
        monkeypatch.delenv(name, raising=False)


def test_defaults_are_safe_for_local_development() -> None:
    settings = Settings(_env_file=None)

    assert settings.elevenlabs_fake is True  # no credits spent unless asked
    assert settings.elevenlabs_key is None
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
    settings = Settings(_env_file=None, elevenlabs_key=SECRET)

    for shown in (repr(settings), str(settings), settings.model_dump_json()):
        assert SECRET not in shown


def test_rate_limits_must_be_positive() -> None:
    with pytest.raises(ValueError):
        Settings(_env_file=None, misses_per_minute=0)
