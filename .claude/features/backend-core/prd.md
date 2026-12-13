# backend-core — PRD

Source: `idea.md` in this folder, derived from the approved design `docs/plans/2026-12-13-readout-v1-design.md` (§5, §6, §8). The design doc wins on any conflict.

## Problem Statement

Readout's Android app needs a server that turns pasted text into natural-sounding narration without the app ever holding a server-side secret, without wasting the user's limited ElevenLabs credits, and without making the listener wait for a whole document to be generated before hearing anything.

Text written for reading often sounds wrong when read aloud verbatim: code blocks, Big-O notation, symbols, raw URLs and digits trip up speech. Long documents are slow and expensive to generate as one piece, can't be resumed or retried in parts, and regenerate entirely after a one-word edit.

For the author, the server is also the main evidence of comfort with a Python backend API layer. It has to be idiomatic, typed, async FastAPI that an ElevenLabs engineer can read and judge in minutes.

## Solution

A FastAPI service, runnable locally with one command and fully tested without spending credits, that:

1. Accepts a document and returns, for free, a **manifest**: the document split into paragraph-sized chunks, each rewritten into a speech-friendly "spoken text", content-hashed, marked cached or not, and priced in estimated credits.
2. Serves each chunk's audio from a per-chunk URL. On the first request it streams the audio from ElevenLabs to the client as it arrives, while saving it. Every later request for the same content is served from the cache, instantly and at zero credits.
3. Tells the client, per response, whether the audio came from the cache or was freshly generated and how many credits it cost, so the app can show it.
4. Uses the caller's own ElevenLabs key, sent per request, and never stores or logs it.
5. Protects users and itself with rate limits, a document size cap and a cap on concurrent ElevenLabs calls.
6. Exposes a server-driven A/B flag that switches between Readout's own text-preparation rules and ElevenLabs' built-in normalization.

## User Stories

### Creating a document (manifest)
1. As the Android app, I want to send a document's text and a chosen voice and get back a manifest of chunks, so that I can show the user the chunk list before any audio is generated.
2. As a user, I want creating a document to cost zero credits, so that I can see the chunks and the estimated cost before deciding to listen.
3. As a user, I want each chunk to show both my original text and the text that will actually be spoken, so that I can see what text preparation changed.
4. As a user, I want each chunk to report its character count and estimated credit cost, so that I know what listening to it will cost.
5. As a user, I want the manifest to say which chunks are already cached, so that I know which parts will play for free.
6. As a user, I want the manifest to report the total estimated credits for the uncached part of the document, so that I can decide whether to play it all.
7. As the Android app, I want each chunk to come with a ready-to-use audio URL, so that I can hand the URLs straight to the media player as a playlist.
8. As the Android app, I want the manifest to state the text-preparation version, the A/B variant and the model used, so that I can display and log them.
9. As a user, I want a document over 10,000 characters to be rejected with a clear message, so that I don't accidentally spend a month of free credits on one paste.
10. As a user, I want empty or whitespace-only text to be rejected with a clear message, so that I don't get a manifest with nothing in it.
11. As a user, I want an unknown voice id to be rejected with a clear message, so that I find the mistake before trying to play.
12. As the server operator, I want document creation to require an ElevenLabs key header and be rate-limited per client IP, so that the public endpoint can't be used as free storage.

### Text preparation
13. As a listener, I want Markdown formatting (headings, emphasis, lists, link syntax) removed from the spoken text, so that the narrator doesn't read out symbols.
14. As a listener, I want links read as their link text and images dropped, so that I don't hear raw URLs or image syntax.
15. As a listener, I want fenced code blocks replaced by a short spoken placeholder, so that I don't hear code read character by character.
16. As a listener, I want inline code read as its identifier with underscores and dots spoken naturally, so that names in prose still make sense.
17. As a listener, I want Big-O notation read naturally ("O of n", "O of n log n"), so that technical writing sounds like a person explaining it.
18. As a listener, I want common math and symbols (`n^2`, `==`, `!=`, `<=`, `>=`, `→`, `%`, `&`) read as words, so that they aren't skipped or mispronounced.
19. As a listener, I want numbers read as words, including years read as years, decimals and ordinals, so that numbers sound natural.
20. As a listener, I want version-like strings such as `v2.5` kept readable, so that they aren't mangled into a long number.
21. As a listener, I want bare URLs read as their domain name, so that I hear "github dot com", not a long path.
22. As the author, I want each preparation rule to be a small pure function applied in a fixed order, so that I can change one rule without breaking others and explain each in an interview.
23. As the author, I want the rule set to carry a version, so that changing the rules automatically produces new audio instead of serving stale audio for old rules.

### Chunking
24. As a listener, I want documents split at paragraph boundaries, so that each chunk is a natural unit of speech.
25. As a listener, I want very short paragraphs merged with the following one, so that I don't get a playlist of tiny fragments.
26. As a listener, I want very long paragraphs split at sentence ends, so that the first audio arrives quickly and a retry only redoes a small part.
27. As a user who edits one paragraph and re-submits, I want the unchanged paragraphs to keep the same chunk identity, so that only the edited part costs credits again.

### Listening to a chunk (audio)
28. As the Android app, I want to fetch a chunk's audio by URL and receive MP3 bytes streamed as they are generated, so that playback starts before the chunk is fully generated.
29. As a listener, I want a previously generated chunk to play instantly from the cache, so that replays are fast.
30. As a user, I want replaying a cached chunk to cost zero credits and work without a key, so that I'm never charged twice for the same audio.
31. As the Android app, I want every audio response to state whether it was a cache hit or a miss and how many credits it cost, so that I can show "cache · 0 cr" or "fresh · 253 cr" on the chunk.
32. As a listener, I want to seek inside a cached chunk, so that scrubbing works.
33. As a listener, I want adjacent chunks to sound continuous at their joins, so that the narration doesn't feel stitched together.
34. As a user without a key, I want a clear error when a chunk would need generating, so that the app can ask me to add my key.
35. As the Android app, I want a clear "unknown chunk" response for a hash the server doesn't know (for example after cache expiry), so that I can re-submit the document and get fresh URLs.
36. As a user whose connection drops mid-chunk, I want the server to finish generating and keep that chunk, so that the credits I already spent aren't wasted and a retry is instant.
37. As a user, I want a failed or interrupted generation never to be stored as a partial file, so that I never get truncated audio from the cache.
38. As a user, I want two requests for the same uncached chunk at the same moment to trigger only one generation, so that I'm not charged twice.
39. As a user on the free tier, I want the server to keep concurrent ElevenLabs calls within the free-tier limit, so that my requests don't fail with concurrency errors.
40. As a user, I want a clear error when my key is invalid or out of credits, so that the app can tell me what's wrong instead of failing silently.
41. As the server operator, I want generation requests rate-limited per key, so that a runaway client can't burn a reviewer's credits.

### Account, voices and config
42. As a user, I want to check that my key works and see my remaining credits and reset date, so that I know what I can afford before generating.
43. As a user with a restricted key that can't read account details, I want the check to still confirm the key without failing, so that restricted test keys remain usable.
44. As the Android app, I want a list of available voices with ids, names and short descriptions, so that I can show a voice picker.
45. As the Android app, I want a config endpoint that assigns my install to an A/B variant deterministically, so that the same install always gets the same variant.
46. As the author, I want the variant to switch between Readout's rules with ElevenLabs normalization off and minimal preparation with ElevenLabs normalization on, so that the two approaches can be compared.
47. As the author, I want the variant to be part of the cache identity, so that audio from one variant is never served for the other.
48. As the server operator, I want a health endpoint, so that the hosting platform can check the service is alive.

### Developer and operator experience
49. As the author, I want the server to run locally with one command and no cloud account, so that I can develop and demo offline.
50. As the author, I want tests and local runs to use a fake ElevenLabs client by default, so that development never spends credits.
51. As the author, I want an explicit opt-in switch to call the real ElevenLabs API locally, so that I can verify the real path deliberately.
52. As the author, I want the store behind a small interface with a disk implementation now, so that a cloud store can be added later without touching the endpoints.
53. As the server operator, I want the time from request to first ElevenLabs byte logged per miss, so that I can measure time-to-first-audio on the server side.
54. As a user, I want my API key never to appear in server logs (only a short hash), so that sending my key is safe.
55. As a CV reviewer, I want typed request and response models with clear names, so that I can understand the API contract from the code alone.
56. As a CV reviewer, I want the backend README section to explain how to run it, test it and switch to the real API, so that I can try it in minutes.

## Implementation Decisions

**Modules** (each a deep module with a small interface, matching the approved design layout):

- **Text preparation**: one entry point taking raw text and a variant, returning the ordered list of chunks, each with source text and spoken text. Internally an ordered pipeline of small pure rule functions, plus the chunker. It holds the `prep_version` constant (`rules-1`; the variant is part of the version string). It has no I/O and is the most heavily tested module.
- **Cache identity**: a pure function from (spoken text, voice id, model id, voice settings, prep version) to a 16-hex-char sha256 prefix, computed over a canonical serialization. Neighbour text and playback speed are deliberately excluded (same choice as the portfolio pipeline's `cache.ts`).
- **AudioStore**: a protocol with operations to read and write a chunk spec, check whether audio exists, read audio (whole or a byte range) and write audio atomically (temp then commit). `DiskStore` implements it on a local directory. `R2Store` comes in the hosting feature and must fit without endpoint changes.
- **ElevenLabsClient**: a protocol with two operations: stream speech for a chunk spec with a given key (yielding byte pieces), and get subscription info for a key.
  - `HttpElevenLabs` uses an async httpx client against the documented REST endpoints: the TTS stream endpoint with `model_id=eleven_multilingual_v2`, `output_format=mp3_44100_128`, `previous_text`, `next_text`, `apply_text_normalization`; and the user subscription endpoint.
  - It maps upstream 401/402/429 and quota errors to typed errors.
  - `FakeElevenLabs` yields a bundled short MP3 in timed pieces and counts calls, so tests can assert "exactly one generation".
- **Chunk service**: one entry point "serve chunk (hash, optional key, optional byte range) → status, headers, byte stream".
  - It owns hit/miss logic, the tee (stream to client while buffering for the store), commit-on-complete, finish-and-cache on client disconnect, in-flight deduplication by hash, and the global upstream semaphore (2).
  - It logs time to first upstream byte and a short key hash, never the key.
- **API layer** (FastAPI app factory taking settings, store and ElevenLabs client as dependencies): routes, Pydantic v2 request and response models, error mapping, rate limiting.
- **Settings** via `pydantic-settings`:
  - store directory;
  - `ELEVENLABS_FAKE` (default on in dev and tests);
  - optional `ELEVENLABS_KEY`, a local-dev fallback used only when no header is sent and never set in hosted environments;
  - rate-limit values.

**API contract** (prefix `/v1`):
- `POST /documents`
  - Body: text, voice id, optional install id (for the variant).
  - Requires an `X-ElevenLabs-Key` header. Only its format is checked, with no upstream call.
  - Prepares and chunks the text, writes each chunk spec (spoken text, voice, model, settings, previous text, next text) to the store, and returns the manifest.
  - Manifest fields: `prep_version`, `variant`, `model_id`, `estimated_credits` (uncached chunks only), and `chunks[]`. Each chunk has `index`, `hash`, `source_text`, `spoken_text`, `chars`, `cached` and `url`.
  - Errors: `400` for empty text, `413` for more than 10,000 chars, `422` for an unknown voice or invalid body, `401` for a missing key header, `429` when rate-limited.
- `GET /chunks/{hash}.mp3`
  - Hit: `200`, or `206` with HTTP `Range`, plus `X-Readout-Cache: hit` and `X-Readout-Credits: 0`; no key needed.
  - Miss: needs the key, else `401`. Streams `audio/mpeg` with `X-Readout-Cache: miss` and `X-Readout-Credits: <chars>`. A miss doesn't support `Range`; the client re-requests after it completes.
  - Unknown hash (no spec): `404`.
  - Upstream invalid key, out of credits, or upstream rate limit: `401`, `402` or `429` with a JSON error body when the failure happens before the first byte. Once streaming has started, the connection is closed and nothing is cached.
- `GET /voices`: a static shortlist from the portfolio `voices.md` (Brian, Eric, Daniel, George), each with id, name and description.
- `GET /me`: needs the key. Returns validity, remaining credits and reset date. If the key lacks the permission to read the subscription, returns `valid: true` with credits unknown.
- `GET /config?install_id=…`: returns `text_prep_variant` (`rules` or `api`), assigned 50/50 by hashing the install id.
- `GET /healthz`: `200`.

**Text preparation rules (`rules-1`)**, applied in order:
1. Strip Markdown: headings, emphasis, list markers, blockquotes; links become their link text, images are dropped.
2. Fenced code blocks become "Code sample skipped."
3. Inline code becomes its identifier, with `_` and `.` spoken naturally.
4. Bare URLs become their domain.
5. Big-O and math/symbol table.
6. Version strings are protected.
7. Numbers become words via `num2words`: years, decimals, ordinals.

In the `api` variant only rule 1 (and code-block removal) runs, and ElevenLabs normalization is turned on.

**Chunking:** split on blank lines; merge chunks under ~200 chars into the next; split chunks over ~800 chars at sentence ends; keep the original text alongside the spoken text per chunk; carry neighbours' spoken text into each spec for `previous_text`/`next_text`. Exact thresholds are tunable constants.

**Credits:** estimated as the chunk's spoken-text character count (1 credit per char on `eleven_multilingual_v2`). Whether `previous_text`/`next_text` are billed gets checked against the real API in the real-API verification item; if they are, the estimate formula is updated.

**Rate limits:** in-memory and per process. Document creation is limited per client IP (e.g. 20/min); misses per key hash (e.g. 30/min). Values come from settings. This is acceptable because the service runs as one instance.

**Storage atomicity:** audio is written under a temp name and renamed or committed only after the upstream stream completes without error. Chunk specs are written idempotently (same hash means same content).

**Dependencies:** FastAPI, uvicorn, Pydantic v2, pydantic-settings, httpx, num2words. Dev: pytest, pytest-asyncio, respx, ruff. Managed with `uv`, Python 3.12.

## Testing Decisions

- **What a good test is here:** it exercises behaviour through a public interface (the HTTP API, the text-prep entry point, the store protocol, the cache-key function) and survives refactors. No tests of private helpers, and no asserting on internal call order. Mock only at system boundaries: ElevenLabs goes through `FakeElevenLabs`, or `respx` when testing `HttpElevenLabs`' request shape and error mapping. Disk goes through a `DiskStore` on a pytest temp dir.
- **Text preparation:** table-driven `parametrize` tests, one row per rule case (input → spoken output), plus pipeline-order cases and chunking cases (merge, split, cap, stable identity of unchanged paragraphs). The test table doubles as readable documentation of the rules.
- **Cache identity:** same input gives the same key; each component changes the key; neighbours and speed don't.
- **DiskStore:** round trip; range reads; an interrupted write leaves no audio; existence checks.
- **HttpElevenLabs:** `respx` checks the request URL, headers (key sent as `xi-api-key`), body fields, and mapping of upstream 401/402/429 and quota errors; streaming yields pieces.
- **API (integration, httpx `AsyncClient` on the ASGI app with the fake client and a temp `DiskStore`):**
  - manifest shape and errors;
  - miss then hit with matching bytes and headers;
  - `401` on a miss without a key, while a hit needs no key;
  - `404` for an unknown hash;
  - `Range` on a hit;
  - two concurrent misses trigger exactly one fake generation;
  - a client disconnect mid-miss still caches the full audio;
  - upstream failure leaves nothing cached;
  - rate limits return `429`;
  - `/me` happy path and the restricted-key path;
  - `/config` is deterministic and splits roughly 50/50 over many ids;
  - no raw key appears in captured logs.
- **Mutation checks:** for core items, break the code on purpose (drop a rule, include neighbours in the key, skip the commit-on-complete) and confirm a test fails.
- **One real-API check** (opt-in, short text, credits logged): a miss against real ElevenLabs streams playable MP3, the hit replays it, and the billing of neighbour text is observed.
- **Prior art:** none in this repo yet. The portfolio pipeline's `cache.test.ts` and `eleven.test.ts` (read-only reference) cover the same ideas in TypeScript.

## Out of Scope

- `R2Store`, the Dockerfile, Cloud Run, Secret Manager, Workload Identity Federation and deploy CI (hosting feature).
- Everything Android, including the confirm sheet and the privacy copy UI. The backend README privacy note is in scope only as a draft paragraph.
- Word or paragraph timing (with-timestamps endpoint), offline download, LLM text preparation, analytics collection for the A/B test, user accounts.
- Multi-instance coordination (distributed rate limits or dedupe): the service runs as one instance by design.

## Further Notes

- **Delivery in four cycles**, each on its own branch `backend-core/<cycle>` with its own PR and review item: 1) `text-prep` (scaffold, CI, rules, chunking, variants); 2) `store-client` (cache key, settings, DiskStore, ElevenLabs clients); 3) `api` (endpoints, streaming tee, dedupe, disconnect); 4) `hardening` (`/me`, rate limits, logging, README, real-API check, A/B flag). The minimal GitHub Actions workflow (ruff + pytest on PRs) is in scope, in cycle 1, so every PR shows a check; the deploy workflow stays in the hosting feature.
- The working method: Claude implements item by item, test-first; the author reviews and commits every item. The final kanban item runs the `readout-code-reviewer` agent.
- Cut order if time runs short: the A/B flag (`/config` and the `api` variant) goes first. Keep it in the last implementation items so it can be dropped without touching others.
- Keep the code scannable: no extra layers, no abstraction with one implementation except the two the design names (`AudioStore`, `ElevenLabsClient`), which exist for the fake and for R2.
