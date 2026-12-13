# backend-core

Source: `docs/plans/2026-12-13-readout-v1-design.md` (approved 2026-12-13), mainly §5, §6 and §8. That doc wins if this file disagrees with it.

## What

The Python FastAPI backend for Readout, runnable locally with `uvicorn` and fully tested with pytest, without spending ElevenLabs credits. It turns pasted text into a manifest of speech-ready chunks, and streams each chunk's audio from ElevenLabs on first request, caching it for every request after that.

## Why

It's the main evidence for the CV's missing skill: "comfort with the backend API layer in Python". The code must read as idiomatic, typed, async FastAPI that an ElevenLabs engineer can scan quickly. It also owns everything the app shouldn't: talking to ElevenLabs, text preparation (changeable without an app release), caching (saves credits and latency), and rate limiting.

## In scope

- **Project setup:** `backend/` with `uv`, `pyproject.toml`, Python 3.12, ruff, pytest + pytest-asyncio + respx, `.env.example`, `pydantic-settings` config.
- **Text preparation** (`rules-1`), with each rule a small pure function in an ordered pipeline:
  - strip Markdown (link text kept, images dropped);
  - fenced code becomes a short spoken placeholder, inline code becomes its identifier;
  - Big-O and common math or symbols (`O(n)` → "O of n", `n^2`, `==`, `→`, `%`, `&`);
  - numbers to words via `num2words` (years, decimals, ordinals, version strings kept readable);
  - URLs become the domain.
- **Chunking:** paragraphs; merge chunks under ~200 chars, split chunks over ~800 chars at sentence ends; cap the document at 10,000 chars (`413` if over).
- **Cache key:** sha256 of `[spoken_text, voice_id, model_id, voice_settings, prep_version]`, first 16 hex chars. Neighbour text and speed stay out of it (same as the portfolio pipeline's `cache.ts`).
- **`AudioStore` protocol + `DiskStore`:** chunk spec `{hash}.json` and audio `{hash}.mp3`. Audio is committed only when the upstream stream completes; no truncated hits.
- **`ElevenLabsClient` protocol:**
  - `HttpElevenLabs` uses httpx streaming against `POST /v1/text-to-speech/{voice_id}/stream` with `eleven_multilingual_v2`, `mp3_44100_128`, `previous_text`/`next_text` and `apply_text_normalization`, plus a subscription lookup.
  - `FakeElevenLabs` returns a bundled short MP3 in timed pieces, and is the default in dev and tests.
- **Endpoints:** `POST /v1/documents`, `GET /v1/chunks/{hash}.mp3`, `GET /v1/voices`, `GET /v1/me`, `GET /v1/config`, `GET /healthz`. Contracts as in design §6:
  - `X-ElevenLabs-Key` header;
  - `X-Readout-Cache` and `X-Readout-Credits` response headers;
  - `401` on a miss without a key, `404` for an unknown hash, `413` for an oversized document;
  - HTTP `Range` on hits.
- **Chunk serving:** stream a miss to the client while teeing to the store; if the client disconnects, finish and cache anyway. Concurrent misses for the same hash share one upstream call, and a global semaphore allows 2 upstream calls at once.
- **Protection:** `POST /v1/documents` requires a key header (format check only) and is rate-limited per IP. Misses are rate-limited per key hash. Raw keys never appear in logs.
- **A/B flag:** `GET /v1/config` assigns `rules` or `api` by hashing an install id. The variant feeds `prep_version` and `apply_text_normalization`. This is the first thing to cut if time runs short.
- **Logging:** ElevenLabs time-to-first-byte per miss.
- **Backend README section:** run locally, run tests, switch to the real API.

## Out of scope (later features)

- `R2Store`, the Dockerfile, Cloud Run, Secret Manager and deploy CI belong to the **hosting** feature. The `AudioStore` protocol must make `R2Store` a drop-in.
- The GitHub Actions test workflow belongs to the hosting/CI feature.
- Everything Android.
