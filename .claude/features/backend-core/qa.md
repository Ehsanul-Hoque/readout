# QA: backend-core

Manual checks for the Readout backend. Automated coverage is in `backend/tests` (pytest) and
`mutations/`. These steps check the running service the way the Android app will use it.

## Setup

1. `cd backend && cp .env.example .env && uv sync`.
2. Start the server with the fake client (no credits): `uv run uvicorn app.main:app --reload`.
3. In another terminal: `KEY=sk_local_test_key_000000`, and `BASE=http://localhost:8000`.
4. For the real-API cases (marked **real**) only:
   - Use a restricted ElevenLabs key: Text to Speech access, User read, and a small credit limit.
   - Put it in `backend/.env` as `ELEVENLABS_KEY`, and set `ELEVENLABS_FAKE=0`.
   - Restart, use short texts, and set `ELEVENLABS_FAKE=1` again afterwards.
   - Never paste the key into a command or a shared log.

## Test cases

1. **Health and voices.**
   - `curl $BASE/healthz` gives `{"status":"ok"}`.
   - `curl $BASE/v1/voices` lists Brian, Eric, Daniel and George, each with an id and a description.
2. **Manifest.**
   - POST `{"text": "<two paragraphs of 200+ characters each>", "voice_id": "nPczCjzI2devNBz1zQrb"}` with `X-ElevenLabs-Key: $KEY`.
   - Expected: 200, with `prep_version` `rules-1`, two chunks, and each chunk's `hash`, `chars`, `cached: false` and a `url`.
   - `estimated_credits` is the sum of `chars`.
3. **Speech-friendly text.**
   - Post `"Version 2.1 shipped in 2024. Visit https://example.com/docs and run \`load_data\`."`.
   - The `spoken_text` reads "two point one", "twenty twenty-four", "example dot com" and "load data".
4. **Miss, then hit.**
   - GET a chunk `url` with the key: 200 `audio/mpeg`, `X-Readout-Cache: miss`, `X-Readout-Credits` equal to the chunk's `chars` (with the fake).
   - GET again without a key: 200, `X-Readout-Cache: hit`, `X-Readout-Credits: 0`, the same bytes.
5. **Range on a hit.**
   - `curl -H "Range: bytes=0-99"` gives 206 and `Content-Range: bytes 0-99/<size>`.
   - `bytes=99999999-` gives 416 and `Content-Range: bytes */<size>`.
6. **Manifest after caching.** Post the same document again: the generated chunk shows `cached: true`, and `estimated_credits` drops by its `chars`.
7. **Key check.** `GET /v1/me` with the key gives `valid: true`, with credits and a reset date (10,000 with the fake).
8. **A/B flag.**
   - `GET /v1/config?install_id=install-0` gives `api`; `install-1` gives `rules`.
   - Posting the same text with each install id gives `prep_version` `api-1` and `rules-1`, and different hashes.
   - The `api` variant keeps "2.1" as written.
9. **Logs.** A miss prints `readout.chunks first byte chunk=… key=<8 hex> …` and `stored chunk=… credits=…`. Search the whole log for the key: there must be no match.
10. **Real API (real).**
    - A short two-chunk document streams playable MP3 on its first GET, and replays as a hit.
    - `X-Readout-Credits` matches the "Charged" figure in ElevenLabs' request log.

## Edge cases

- **Document errors:**
  - empty text: 400;
  - 10,001 characters: 413, saying "10,000";
  - an unknown `voice_id`: 422;
  - no key, or a malformed key such as `not a key`: 401.
- **Chunk errors:**
  - `GET /v1/chunks/0000000000000000.mp3`: 404;
  - `GET /v1/chunks/not-a-hash.mp3`: 404;
  - a miss without a key: 401, and nothing is spent.
- **Rate limits:** restart with `DOCUMENTS_PER_MINUTE=1`. The second post gives 429 with `Retry-After`. Keyless posts don't use up the budget.
- **Concurrency:** two simultaneous GETs for one uncached chunk. Both get the same bytes, one reports the credits and the other 0, and there is one `first byte` log line.
- **Disconnect:** start a miss and stop the download early. The log still shows `stored`, and the next GET is a hit.
- **Shutdown:** stop the server (Ctrl+C) during a slow real miss. The audio is still stored if it finishes within 8 s.
- **Real error responses (real, costing no credits):**
  - a made-up key on `/v1/me`: 401 "rejected the API key";
  - a key without User read on `/v1/me`: 200, `valid: true`, credits `null`;
  - a key whose credit limit is below the request's cost: a miss gives 402 "Not enough ElevenLabs credits left for this key."

## Regression checks

- `uv run pytest`, `uv run ruff check` and `uv run ruff format --check` all pass. CI runs the same checks on every PR.
- Every spec in `mutations/` still reports KILLED, COMPILE or HUNG. After any `--update`, check the duplicate-line targets listed in `mutations/README.md`.
- The pinned cache key in `tests/test_store.py` is unchanged. Changing it would orphan every cached chunk.
- No `.env` is tracked (`git ls-files | grep .env` shows only `.env.example`), and no key literal is in the repository.
