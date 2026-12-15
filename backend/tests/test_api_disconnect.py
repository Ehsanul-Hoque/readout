import asyncio

from conftest import BuildApp
from fastapi import FastAPI

from app.eleven import FAKE_SPEECH, FakeElevenLabs

BRIAN = "nPczCjzI2devNBz1zQrb"
KEY = {"X-ElevenLabs-Key": "sk_" + "0" * 48}
AUDIO = FAKE_SPEECH.read_bytes()


async def read_first_piece_then_hang_up(api: FastAPI, path: str) -> bytes:
    """Drive the app over raw ASGI: take the first piece of the body, then disconnect.

    httpx's ASGI transport reads whole responses, so it can't leave halfway through.
    """
    first_piece = asyncio.Event()
    body = bytearray()
    request_sent = False

    async def receive() -> dict:
        nonlocal request_sent
        if not request_sent:
            request_sent = True
            return {"type": "http.request", "body": b"", "more_body": False}
        await first_piece.wait()
        return {"type": "http.disconnect"}

    async def send(message: dict) -> None:
        if message["type"] == "http.response.body" and message.get("body"):
            body.extend(message["body"])
            first_piece.set()

    scope = {
        "type": "http",
        "asgi": {"version": "3.0"},
        "http_version": "1.1",
        "method": "GET",
        "scheme": "http",
        "path": path,
        "raw_path": path.encode(),
        "query_string": b"",
        "root_path": "",
        "headers": [(name.lower().encode(), value.encode()) for name, value in KEY.items()],
        "client": ("127.0.0.1", 50000),
        "server": ("test", 80),
    }
    await asyncio.wait_for(api(scope, receive, send), timeout=2)
    return bytes(body)


async def test_generation_finishes_and_is_cached_after_the_client_hangs_up(
    build_app: BuildApp,
) -> None:
    # About 17 pieces, 5 ms apart, so the hang-up comes well before the end.
    fake = FakeElevenLabs(piece_size=1024, delay=0.005)
    api, client = build_app(fake)
    body = {"text": "A short paragraph to narrate.", "voice_id": BRIAN}
    (chunk,) = (await client.post("/v1/documents", json=body, headers=KEY)).json()["chunks"]

    received = await read_first_piece_then_hang_up(api, chunk["url"])
    assert 0 < len(received) < len(AUDIO)  # it really left halfway

    for _ in range(200):  # the generation carries on without the client
        if await api.state.store.audio_size(chunk["hash"]) is not None:
            break
        await asyncio.sleep(0.01)
    replay = await client.get(chunk["url"])

    assert replay.headers["x-readout-cache"] == "hit"
    assert replay.content == AUDIO
    assert fake.calls == 1
