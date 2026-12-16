import logging
import re

import httpx
import pytest
from conftest import BuildApp

from app.eleven import FakeElevenLabs
from app.keys import key_fingerprint

BRIAN = "nPczCjzI2devNBz1zQrb"
SECRET = "sk_" + "3" * 48
KEY = {"X-ElevenLabs-Key": SECRET}


async def first_chunk(client: httpx.AsyncClient, text: str = "Hello there.") -> dict:
    body = {"text": text, "voice_id": BRIAN}
    return (await client.post("/v1/documents", json=body, headers=KEY)).json()["chunks"][0]


def test_fingerprint_is_short_stable_and_distinct() -> None:
    fingerprint = key_fingerprint(SECRET)

    assert re.fullmatch(r"[0-9a-f]{8}", fingerprint)
    assert key_fingerprint(SECRET) == fingerprint
    assert key_fingerprint("sk_" + "4" * 48) != fingerprint


async def test_a_miss_logs_time_to_first_byte_with_a_key_fingerprint(
    client: httpx.AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    chunk = await first_chunk(client)

    with caplog.at_level(logging.INFO, logger="readout"):
        await client.get(chunk["url"], headers=KEY)

    messages = [record.getMessage() for record in caplog.records]
    first_bytes = [message for message in messages if message.startswith("first byte")]
    assert len(first_bytes) == 1
    first_byte = first_bytes[0]
    assert f"chunk={chunk['hash']}" in first_byte
    assert f"key={key_fingerprint(SECRET)}" in first_byte
    assert re.search(r"ttfb_ms=\d+", first_byte)
    assert re.search(r"queued_ms=\d+", first_byte)
    assert any(message.startswith(f"stored chunk={chunk['hash']} ") for message in messages)


async def test_a_failed_generation_is_logged_with_its_error_type(
    build_app: BuildApp, caplog: pytest.LogCaptureFixture
) -> None:
    _, client = build_app(FakeElevenLabs(invalid_keys=frozenset({SECRET})))
    chunk = await first_chunk(client)

    with caplog.at_level(logging.INFO, logger="readout"):
        await client.get(chunk["url"], headers=KEY)

    failures = [r.getMessage() for r in caplog.records if "generation failed" in r.getMessage()]
    assert failures == [
        f"generation failed chunk={chunk['hash']} key={key_fingerprint(SECRET)} error=InvalidKey"
    ]


async def test_the_raw_key_never_reaches_any_log(
    build_app: BuildApp, caplog: pytest.LogCaptureFixture
) -> None:
    _, client = build_app(FakeElevenLabs(fail_after=1))
    caplog.set_level(logging.DEBUG)  # every logger, every level

    chunk = await first_chunk(client)
    await client.get(chunk["url"], headers=KEY)  # a miss that fails mid-stream
    await client.get("/v1/me", headers=KEY)
    await client.get("/v1/me", headers={"X-ElevenLabs-Key": "not a key " + SECRET})

    assert caplog.records  # something was logged, so the check below means something
    for record in caplog.records:
        assert SECRET not in record.getMessage()
        assert SECRET not in str(record.args)


async def test_time_to_first_byte_measures_the_wait_for_elevenlabs(
    build_app: BuildApp, caplog: pytest.LogCaptureFixture
) -> None:
    _, client = build_app(FakeElevenLabs(delay=0.02))  # 20 ms before every piece
    chunk = await first_chunk(client)

    with caplog.at_level(logging.INFO, logger="readout"):
        await client.get(chunk["url"], headers=KEY)

    (first_byte,) = [r.getMessage() for r in caplog.records if "first byte" in r.getMessage()]
    assert int(re.search(r"ttfb_ms=(\d+)", first_byte).group(1)) >= 20


def test_app_logs_reach_stderr(build_app: BuildApp) -> None:
    build_app()

    readout = logging.getLogger("readout")
    assert readout.level == logging.INFO
    assert any(isinstance(handler, logging.StreamHandler) for handler in readout.handlers)
