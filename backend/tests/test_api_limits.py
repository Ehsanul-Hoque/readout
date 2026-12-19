import asyncio

import httpx
from conftest import BuildApp

from app.eleven import FAKE_SPEECH, FakeElevenLabs

BRIAN = "nPczCjzI2devNBz1zQrb"
ALICE = {"X-ElevenLabs-Key": "sk_" + "a" * 48}
BOB = {"X-ElevenLabs-Key": "sk_" + "b" * 48}
AUDIO = FAKE_SPEECH.read_bytes()
PARAGRAPHS = [f"Paragraph {word} explains one more idea about narration. " * 6 for word in "ABC"]


async def post(client: httpx.AsyncClient, text: str, key: dict = ALICE) -> httpx.Response:
    return await client.post("/v1/documents", json={"text": text, "voice_id": BRIAN}, headers=key)


async def three_chunks(client: httpx.AsyncClient) -> list[dict]:
    text = "\n\n".join(paragraph.strip() for paragraph in PARAGRAPHS)
    return (await post(client, text)).json()["chunks"]


async def test_documents_beyond_the_per_ip_limit_are_refused(build_app: BuildApp) -> None:
    _, client = build_app(documents_per_minute=2)

    statuses = [(await post(client, "Hello there.")).status_code for _ in range(3)]
    # The budget belongs to the IP, not the key: a second key doesn't reset it.
    other_key = await post(client, "Hello there.", key=BOB)

    assert statuses == [200, 200, 429]
    assert other_key.status_code == 429


async def test_refusal_says_when_to_retry(build_app: BuildApp) -> None:
    _, client = build_app(documents_per_minute=1)
    await post(client, "Hello there.")

    refused = await post(client, "Hello there.")

    assert refused.status_code == 429
    assert 0 < int(refused.headers["retry-after"]) <= 60
    assert refused.json()["detail"]


async def test_misses_beyond_the_per_key_limit_are_refused(build_app: BuildApp) -> None:
    _, client = build_app(misses_per_minute=2)
    chunks = await three_chunks(client)

    statuses = [(await client.get(chunk["url"], headers=ALICE)).status_code for chunk in chunks]

    assert statuses == [200, 200, 429]


async def test_each_key_has_its_own_miss_budget(build_app: BuildApp) -> None:
    _, client = build_app(misses_per_minute=1)
    first, second, _ = await three_chunks(client)
    await client.get(first["url"], headers=ALICE)

    response = await client.get(second["url"], headers=BOB)

    assert response.status_code == 200
    assert response.headers["x-readout-cache"] == "miss"


async def test_hits_are_never_limited(build_app: BuildApp) -> None:
    _, client = build_app(misses_per_minute=1)
    first, *_ = await three_chunks(client)
    await client.get(first["url"], headers=ALICE)  # the one miss

    replays = [(await client.get(first["url"])).status_code for _ in range(5)]

    assert replays == [200] * 5


async def test_requests_without_a_key_do_not_use_up_the_budget(build_app: BuildApp) -> None:
    _, client = build_app(documents_per_minute=1)
    for _ in range(3):
        keyless = await client.post("/v1/documents", json={"text": "Hi.", "voice_id": BRIAN})
        assert keyless.status_code == 401

    assert (await post(client, "Hello there.")).status_code == 200


async def test_joining_a_running_generation_is_never_limited(build_app: BuildApp) -> None:
    fake = FakeElevenLabs(delay=0.01)
    _, client = build_app(fake, misses_per_minute=1)
    first, *_ = await three_chunks(client)

    starter, joiner = await asyncio.gather(
        client.get(first["url"], headers=ALICE), client.get(first["url"], headers=ALICE)
    )

    assert (starter.status_code, joiner.status_code) == (200, 200)
    assert fake.calls == 1


def forwarded(*addresses: str) -> dict[str, str]:
    return {**ALICE, "X-Forwarded-For": ", ".join(addresses)}


async def test_callers_behind_cloud_run_each_have_their_own_document_budget(
    build_app: BuildApp,
) -> None:
    # Behind Cloud Run every request reaches the app from Google's front end, so the socket
    # address is the same for everyone; the caller is the address the front end appends last.
    _, client = build_app(documents_per_minute=1)
    body = {"text": "Hello there.", "voice_id": BRIAN}

    first = await client.post("/v1/documents", json=body, headers=forwarded("203.0.113.7"))
    second = await client.post("/v1/documents", json=body, headers=forwarded("198.51.100.9"))

    assert (first.status_code, second.status_code) == (200, 200)


async def test_a_forged_first_forwarded_address_does_not_buy_a_new_budget(
    build_app: BuildApp,
) -> None:
    # Entries before the one Google appends come from the caller and can say anything.
    _, client = build_app(documents_per_minute=1)
    body = {"text": "Hello there.", "voice_id": BRIAN}

    first = await client.post("/v1/documents", json=body, headers=forwarded("203.0.113.7"))
    forged = await client.post(
        "/v1/documents", json=body, headers=forwarded("10.9.8.7", "203.0.113.7")
    )

    assert (first.status_code, forged.status_code) == (200, 429)
