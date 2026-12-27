# Readout backend

A small FastAPI service that turns pasted text into streamed ElevenLabs narration for the Readout
Android app. It prepares the text for speech (code, URLs, numbers and math are rewritten so they
read well aloud), splits it into paragraph-sized chunks, and serves each chunk as MP3. A chunk is
generated once, streamed to the listener while ElevenLabs produces it, and replayed from the cache
after that.

The server never holds an ElevenLabs key of its own: every request that can cost credits carries
the caller's key in the `X-ElevenLabs-Key` header.

## Run it locally

You need [uv](https://docs.astral.sh/uv/). Python 3.12 is installed by uv if missing.

```sh
cd backend
cp .env.example .env          # fake ElevenLabs by default: no network, no credits
uv sync
uv run uvicorn app.main:app --reload
```

Then, in another terminal:

```sh
KEY=sk_local_test_key_000000   # any well-formed key works with the fake client

curl localhost:8000/v1/voices

curl -X POST localhost:8000/v1/documents \
  -H "X-ElevenLabs-Key: $KEY" -H "Content-Type: application/json" \
  -d '{"text": "Readout turns text into speech. Version 2.1 shipped in 2024.", "voice_id": "nPczCjzI2devNBz1zQrb"}'

# Use a "url" from the manifest. The first request generates (a miss), the second is a cache hit.
curl -s -D - -o first.mp3  -H "X-ElevenLabs-Key: $KEY" localhost:8000/v1/chunks/<hash>.mp3
curl -s -D - -o second.mp3 localhost:8000/v1/chunks/<hash>.mp3
```

With the fake client, every chunk plays the same one-second tone (`app/assets/fake-speech.mp3`).
Interactive API docs are at <http://localhost:8000/docs>.

### In Docker

The image is what Cloud Run runs: runtime dependencies only, a non-root user, no `.env` inside.

```sh
cd backend
docker build -t readout-backend .
docker run --rm -p 8000:8080 -e ELEVENLABS_FAKE=1 readout-backend
```

Settings come from `-e` variables, as on Cloud Run. Build with `--platform linux/amd64` for Cloud
Run when building on an Apple-silicon Mac.

## Run the tests

```sh
cd backend
uv run pytest                 # fast, and never touches the network
uv run ruff check
uv run ruff format --check
```

The same three checks run in CI on every pull request. Each work item also has a mutation spec
(`.claude/features/backend-core/mutations/`) that breaks the code on purpose and checks a test
fails. From the repository root, for example:

```sh
python3 -I .claude/scripts/mutate-python.py .claude/features/backend-core/mutations/TASK-019.json
```

## Use the real ElevenLabs API

This spends your ElevenLabs credits: at most one credit per character of spoken text with
`eleven_multilingual_v2` (neighbouring text sent for context is not billed). Start with a short
text.

1. In `backend/.env`, set `ELEVENLABS_FAKE=0`.
2. Send your key in the `X-ElevenLabs-Key` header. For local experiments only, you can instead
   put it in `ELEVENLABS_KEY` in `.env`; it is used when a request has no header.
   **Never set `ELEVENLABS_KEY` on a hosted server**, or everyone's requests would spend your
   credits.
3. Restart the server. `GET /v1/me` with your key shows your remaining credits.

## API

All paths are under `/v1`, except the health check. Error bodies are JSON:
`{"detail": "..."}`.

| Method and path | What it does | Key | Responses |
|---|---|---|---|
| `GET /health` | Liveness check (not `/healthz`: Cloud Run reserves some paths ending in z) | no | 200 |
| `GET /v1/voices` | The eight narrator voices (a woman after each man): id, name, description, and `preview_url`, a public ElevenLabs sample that plays without a key | no | 200 |
| `GET /v1/me` | Checks the key; remaining credits and reset date. A restricted key is valid with credits `null` | yes | 200, 401, 402, 429, 502 |
| `GET /v1/config?install_id=…` | The install's text-preparation variant: `{"text_prep_variant": "rules"\|"api"}` | no | 200, 422 |
| `POST /v1/documents` | Body `{"text", "voice_id", "install_id"?}`. Prepares and chunks the text, returns the manifest. **Spends no credits** | yes | 200, 400 empty, 413 over 10,000 characters, 422 unknown voice, 401, 429 |
| `GET /v1/chunks/{hash}.mp3` | One chunk's audio | for a miss | 200, 206, 401, 404, 416, 429, 402, 502 |

**The manifest** lists the chunks with `index`, `hash`, `source_text`, `spoken_text`, `chars`,
`cached` and `url`, plus `prep_version`, `variant`, `model_id` and `estimated_credits`: an upper
bound, one credit per spoken character of the chunks not cached yet. That is the listed rate for
`eleven_multilingual_v2`; some accounts pay less.

**Chunk audio:**
- **Hit** (already cached): no key needed, `Range` supported (206), headers
  `X-Readout-Cache: hit` and `X-Readout-Credits: 0`.
- **Miss**: needs a key (else 401). The MP3 streams as ElevenLabs produces it, with
  `X-Readout-Cache: miss` and `X-Readout-Credits`: what ElevenLabs actually charged, from its
  `character-cost` response header (the spoken characters if it doesn't say). The audio is cached
  only when the stream completes, so a failed generation is never served as a hit. ElevenLabs
  refusing the key, being out of credits or rate-limiting gives 401, 402 or 429 before any audio
  is sent.
- Simultaneous requests for the same chunk share one generation; only the first is charged. At
  most two generations call ElevenLabs at once.
- **Cached only** (`X-Readout-Cached-Only: 1`): a miss that would start a generation gets 404
  instead, and nothing is generated; hits, ranges and joining a running generation work as
  usual. The app sends it for every chunk its listener's consent didn't cover, so audio the app
  shows as cached is never generated, and charged, without asking (for example if the audio was
  deleted but its text was not).
- **Unknown hash**: 404. The app posts the document again to recreate it.

ElevenLabs' live error responses differ from its documentation in three cases (a wrong key, a
restricted key, a key over its credit limit). Readout handles both forms; the details are in
[`docs/elevenlabs-error-responses.md`](../docs/elevenlabs-error-responses.md).

**The text-preparation experiment.** Each app install is assigned one of two variants, 50/50,
from a hash of its install id, and keeps it:
- `rules`: Readout's own speech rules (code, URLs, numbers, math), ElevenLabs normalisation off.
- `api`: only Markdown and code are cleaned up; ElevenLabs' own text normalisation does the rest.

A document posted with an `install_id` uses that install's variant; without one, `rules`. The
variant is part of `prep_version`, so each variant's audio is cached separately. The metric to
compare them on is the chunk listen-through rate, measured in the app.

**Rate limits** (per server process): 20 document posts per minute per client IP, and 30 new
generations per minute per key. Over the limit: 429 with `Retry-After`. Cache hits are never
limited. Behind Cloud Run the client IP is the last `X-Forwarded-For` entry, the one Google's
front end appends; earlier entries come from the caller and are ignored.

## Configuration

Read from environment variables, or `backend/.env` locally.

| Variable | Default | Meaning |
|---|---|---|
| `ELEVENLABS_FAKE` | `1` | `1` uses the bundled fake; `0` calls the real API |
| `ELEVENLABS_KEY` | unset | Local-only fallback key for requests without a header. Never on a hosted server |
| `STORE` | `disk` | `disk` keeps chunk specs and audio in `STORE_DIR`; `r2` keeps them in a Cloudflare R2 bucket |
| `STORE_DIR` | `.audio-cache` | Where chunk specs and audio are cached when `STORE=disk` |
| `R2_ACCOUNT_ID`, `R2_BUCKET` | unset | The Cloudflare account and bucket, when `STORE=r2` |
| `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` | unset | An R2 API token's S3 credentials, when `STORE=r2`. Secrets: never in the repo or the image |
| `DOCUMENTS_PER_MINUTE` | `20` | Document posts per client IP per minute |
| `MISSES_PER_MINUTE` | `30` | New generations per key per minute |

## Privacy

- **Your API key** is sent with each request so the server can call ElevenLabs for you. The
  server never saves or logs it. Logs carry only an 8-character fingerprint (a hash prefix), so
  one key's requests can be told apart without revealing it.
- **Don't paste personal or sensitive information.** Text and generated audio are cached on the
  server, keyed by a hash of the content, and replay for anyone who submits the same text with
  the same voice. The hosted server keeps them until 90 days after anyone last generates the
  same text or first plays its audio: R2 lifecycle rules delete a chunk's text 88 days and its
  audio 90 days after their last write. Generating the text writes its specs (and refreshes audio
  that exists), a chunk's first play writes its audio, and replays write nothing. See
  `docs/deploy.md`, step 11. A local server keeps them in `STORE_DIR` until you delete the
  folder.

## Code map

| File | Responsibility |
|---|---|
| `app/main.py` | App factory, routes, error mapping, logging setup |
| `app/config.py` | Settings, from environment variables or `.env` |
| `app/textprep.py` | Speech rules (Markdown, code, URLs, emails, math, numbers) and chunking |
| `app/documents.py` | `POST /v1/documents`: manifest building |
| `app/chunks.py` | Chunk serving: hits, ranges, shared generations, the upstream cap, shutdown |
| `app/store.py` | Cache key, the disk store (write to a temporary file, rename when complete) and the R2 store (upload once the stream completes; writing a spec refreshes its audio's age) |
| `app/eleven.py` | ElevenLabs HTTP client, typed errors, and the fake used in development and tests |
| `app/keys.py` | Which key pays for a request, and the key fingerprint for logs |
| `app/limits.py` | The sliding-window rate limiter |
| `app/experiments.py` | The text-preparation A/B assignment by install id |
| `app/voices.py` | Voice shortlist, model and voice settings |
