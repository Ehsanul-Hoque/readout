import re
from pathlib import Path

import httpx
from fastapi import FastAPI

from app.config import Settings
from app.eleven import FakeElevenLabs
from app.main import create_app
from app.store import DiskStore

BRIAN = "nPczCjzI2devNBz1zQrb"
KEY = {"X-ElevenLabs-Key": "sk_" + "0" * 48}
FIRST = "The first paragraph talks about streaming audio. " * 6
SECOND = "The second paragraph is about caching what was paid for. " * 6
TWO_PARAGRAPHS = f"{FIRST.strip()}\n\n{SECOND.strip()}"


async def post(
    client: httpx.AsyncClient, text: str = TWO_PARAGRAPHS, **overrides
) -> httpx.Response:
    body = {"text": text, "voice_id": BRIAN, **overrides}
    return await client.post("/v1/documents", json=body, headers=KEY)


async def test_manifest_describes_each_chunk(client: httpx.AsyncClient) -> None:
    response = await post(client)

    assert response.status_code == 200
    manifest = response.json()
    assert manifest["prep_version"] == "rules-1"
    assert manifest["variant"] == "rules"
    assert manifest["model_id"] == "eleven_multilingual_v2"
    chunks = manifest["chunks"]
    assert [chunk["index"] for chunk in chunks] == [0, 1]
    assert chunks[0]["source_text"] == FIRST.strip()
    assert chunks[1]["source_text"] == SECOND.strip()
    for chunk in chunks:
        assert re.fullmatch(r"[0-9a-f]{16}", chunk["hash"])
        assert chunk["spoken_text"]
        assert chunk["chars"] == len(chunk["spoken_text"])
        assert chunk["cached"] is False
        assert chunk["url"] == f"/v1/chunks/{chunk['hash']}.mp3"


async def test_new_document_costs_every_chunk(client: httpx.AsyncClient) -> None:
    chunks = (await post(client)).json()["chunks"]
    manifest = (await post(client)).json()

    assert manifest["estimated_credits"] == sum(chunk["chars"] for chunk in chunks)


async def test_credits_are_counted_on_the_spoken_text(client: httpx.AsyncClient) -> None:
    # ElevenLabs bills the text it is sent, which is the prepared text, not the pasted Markdown.
    manifest = (await post(client, text="**Uptime** rose to 99.9% in 2024.")).json()

    (chunk,) = manifest["chunks"]
    assert len(chunk["spoken_text"]) != len(chunk["source_text"])
    assert chunk["chars"] == len(chunk["spoken_text"])
    assert manifest["estimated_credits"] == chunk["chars"]


async def test_each_chunk_spec_is_stored_under_its_hash(
    client: httpx.AsyncClient, api: FastAPI
) -> None:
    first, second = (await post(client)).json()["chunks"]

    spec = await api.state.store.get_spec(second["hash"])
    assert spec is not None
    assert spec.key == second["hash"]
    assert spec.spoken_text == second["spoken_text"]
    assert spec.voice_id == BRIAN
    assert spec.model_id == "eleven_multilingual_v2"
    assert spec.voice_settings == {
        "stability": 0.5,
        "similarity_boost": 0.75,
        "style": 0.0,
        "use_speaker_boost": True,
    }
    assert spec.prep_version == "rules-1"
    assert spec.upstream_normalization is False
    assert spec.previous_text == first["spoken_text"]
    assert spec.next_text is None
    assert (await api.state.store.get_spec(first["hash"])).next_text == second["spoken_text"]


async def test_posting_a_document_spends_nothing(
    client: httpx.AsyncClient, fake: FakeElevenLabs
) -> None:
    await post(client)

    assert fake.calls == 0


async def test_same_text_gets_the_same_hashes(client: httpx.AsyncClient) -> None:
    first = (await post(client)).json()["chunks"]
    again = (await post(client)).json()["chunks"]

    assert [chunk["hash"] for chunk in again] == [chunk["hash"] for chunk in first]


async def test_cached_chunks_are_flagged_and_cost_nothing(
    client: httpx.AsyncClient, api: FastAPI
) -> None:
    first, second = (await post(client)).json()["chunks"]

    async def audio():
        yield b"mp3 bytes"

    await api.state.store.write_audio(first["hash"], audio())
    manifest = (await post(client)).json()

    assert [chunk["cached"] for chunk in manifest["chunks"]] == [True, False]
    assert manifest["estimated_credits"] == second["chars"]


async def test_empty_text_is_a_bad_request(client: httpx.AsyncClient) -> None:
    response = await post(client, text=" \n\n ")

    assert response.status_code == 400
    assert response.json()["detail"]


async def test_text_over_the_cap_is_too_large(client: httpx.AsyncClient) -> None:
    response = await post(client, text="a" * 10_001)

    assert response.status_code == 413
    assert "10,000" in response.json()["detail"]


async def test_text_at_the_cap_is_accepted(client: httpx.AsyncClient) -> None:
    words = ("word " * 2_000)[:10_000]

    assert (await post(client, text=words)).status_code == 200


async def test_voice_outside_the_shortlist_is_rejected(client: httpx.AsyncClient) -> None:
    response = await post(client, voice_id="someOtherVoice123")

    assert response.status_code == 422
    assert "voice" in str(response.json()["detail"]).lower()


async def test_missing_key_is_unauthorized(client: httpx.AsyncClient) -> None:
    body = {"text": TWO_PARAGRAPHS, "voice_id": BRIAN}

    response = await client.post("/v1/documents", json=body)

    assert response.status_code == 401


async def test_malformed_key_is_unauthorized(client: httpx.AsyncClient) -> None:
    body = {"text": TWO_PARAGRAPHS, "voice_id": BRIAN}

    response = await client.post(
        "/v1/documents", json=body, headers={"X-ElevenLabs-Key": "not a key"}
    )

    assert response.status_code == 401


async def local_client(tmp_path: Path, **settings) -> httpx.AsyncClient:
    api = create_app(
        Settings(store_dir=tmp_path, **settings), DiskStore(tmp_path), FakeElevenLabs()
    )
    transport = httpx.ASGITransport(app=api, raise_app_exceptions=False)
    return httpx.AsyncClient(transport=transport, base_url="http://test")


async def test_local_fallback_key_stands_in_for_a_missing_header(tmp_path: Path) -> None:
    body = {"text": TWO_PARAGRAPHS, "voice_id": BRIAN}

    async with await local_client(tmp_path, elevenlabs_key="sk_" + "1" * 48) as client:
        response = await client.post("/v1/documents", json=body)

    assert response.status_code == 200


async def test_fallback_key_does_not_cover_a_malformed_header(tmp_path: Path) -> None:
    body = {"text": TWO_PARAGRAPHS, "voice_id": BRIAN}

    async with await local_client(tmp_path, elevenlabs_key="sk_" + "1" * 48) as client:
        response = await client.post(
            "/v1/documents", json=body, headers={"X-ElevenLabs-Key": "not a key"}
        )

    assert response.status_code == 401
