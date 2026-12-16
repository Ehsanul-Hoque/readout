# hardening — Review Report
2026-12-16 · Base ref: `dd38bf8` (main after cycle 3 merged, given by the caller) · Branch `backend-core/hardening`

Covered: 10 commits `3dd018a..14853c2` (TASK-021 to TASK-027, FIX-010 to FIX-013). 41 files, +1940/-164: `backend/app/{chunks,eleven,main,documents,keys}.py`, new `app/limits.py` and `app/experiments.py`, six new or extended test modules, `backend/README.md`, `docs/elevenlabs-error-responses.md`, plus kanban, progress and mutation specs. At the start, the working tree held only the kanban status change, which I ignored. After review it also holds the four auto-fixes below and the re-anchored `mutations/FIX-010.json`.

## Verdict: PASS-WITH-FIXES

**Resolution (updated 2026-12-16, after the fixes landed):** every finding is closed. Each code change is its own item and commit, at the maintainer's request.
- 1 (P2): the hosting hand-off in progress.md is corrected. Trust only Cloud Run's front-end range, never `'*'`; I verified the claim in uvicorn 0.56's `proxy_headers.py`, lines 176–187. The guidance is recorded for `docs/deploy.md`.
- 2: FIX-017, `3547531`. The sweep runs at most once per window, with a test that counts sweeps.
- 3: FIX-014, `1839d94`. The reviewer's fix, verified: without it, `"²"` raises `ValueError`.
- 4: FIX-015, `e914a07`, and 5: FIX-016, `f8d89b7`. The reviewer's tests, each verified to fail under its mutation. Both mutations are kept as two-edit specs.
- 6, 7, 8 and 9: FIX-019, `6ea5de5` (wording; 6 is the reviewer's reflow).
- 10: the gitignored design doc is updated, with no commit. 11: recorded in the Android hand-off.
- 12: FIX-018, `d3ed447` (`async def documents_budget`).

The sections below are the review as written on 2026-12-16.

There are no P0 or P1 findings. One P2 is about a hosting note, not code: the `--forwarded-allow-ips='*'` advice recorded for the hosting feature would let any client choose its own rate-limit IP. That one is left for the maintainer. I applied four small P3 fixes (a header parse, two missing tests and a docstring wrap). Seven P3 notes are left as suggestions.

## Findings
| # | Severity | Category | Location (file:line) | Finding | Fix status |
|---|---|---|---|---|---|
| 1 | P2 | B/C. Rate limit (hosting) | .claude/features/backend-core/progress.md:414; backend/app/main.py:92-96 | The hosting hand-off says to run uvicorn with `--forwarded-allow-ips='*'`. In uvicorn 0.56 that makes the client IP the **leftmost** `X-Forwarded-For` entry, and the client writes that entry, so the per-IP document limit could be bypassed with a random header. Nothing in `main.py` mentions the proxy either. | fixed in the hand-off: progress.md corrected, guidance for docs/deploy.md recorded (review-close commit) |
| 2 | P3 | D. Perf / abuse | backend/app/limits.py:35-36; chunks.py:180-183 | Above 10,000 active names, every allowed `take` sweeps the whole map: 1.66 ms per call against 0.8 µs, measured. The miss budget is keyed by fingerprint, and well-formed fake keys cost nothing to make, so one client can create names freely. Each fake key costs one upstream 401 round trip, which holds one of the two global slots while it runs. | fixed as FIX-017 in `3547531` (sweep at most once per window) |
| 3 | P3 | C. Robustness | backend/app/eleven.py:207 | `cost.isdigit()` accepts `"²"` (a Latin-1 header byte), and then `int()` raises `ValueError`. That isn't an `httpx.HTTPError`, so the generation failed with a 500 before its first byte. | fixed by the reviewer; committed as FIX-014 in `1839d94` |
| 4 | P3 | F. Test coverage | backend/tests/test_api_limits.py | No test showed that a request without a key leaves the document budget alone (the "budget after the key check" rule). | fixed by the reviewer; committed as FIX-015 in `e914a07` |
| 5 | P3 | F. Test coverage | backend/tests/test_api_limits.py | No test showed that a request joining a running generation is not limited. `test_hits_are_never_limited` covers hits only. | fixed by the reviewer; committed as FIX-016 in `f8d89b7` |
| 6 | P3 | E. Readability | backend/app/chunks.py:150-152 | `serve`'s docstring broke mid-sentence: "or an / ElevenLabsError when a / miss fails". | fixed by the reviewer; committed with FIX-019 in `6ea5de5` |
| 7 | P3 | G. Stale wording | backend/app/eleven.py:150-151, 159-163 | The comment on `_RESTRICTED_KEY_CODES` and the `HttpElevenLabs` docstring call `missing_permissions` and `quota_exceeded` codes accepted "as a precaution". TASK-025 showed they are exactly what the live API sends. The docstring also lists only one of the three live deviations. | fixed as FIX-019 in `6ea5de5` |
| 8 | P3 | G. Stale list | backend/README.md (Code map) | The code map lists 9 modules but leaves out `app/config.py` (settings) and `app/experiments.py`, which this cycle added. | fixed as FIX-019 in `6ea5de5` |
| 9 | P3 | Copy accuracy | docs/elevenlabs-error-responses.md ("How Readout handles these") | It says `insufficient_permissions` or `missing_permissions` "means a restricted key: valid". That holds only for the subscription call (`/v1/me`). On the speech endpoint, the same body maps to `InvalidKey`, so the reply is 401 "ElevenLabs rejected the API key." | fixed as FIX-019 in `6ea5de5` |
| 10 | P3 | B. Design drift | docs/plans/2026-12-13-readout-v1-design.md:76 | The design's §6 table still shows the POST body as `{text, voice_id, variant?}`. The PRD and the code use `install_id?`, which is deliberate: the client can't choose its variant. The design doc wasn't updated. | fixed: the design doc's §6 row now shows `install_id?` (gitignored file, no commit) |
| 11 | P3 | Hand-off (Android) | backend/app/documents.py:58 | A POST without `install_id` falls back to `rules`. If the app ever leaves it out (for example on a re-post after a 404), an `api` install gets `rules` hashes. That splits its cache and its experiment exposure. The server can't tell, but the manifest's `variant` lets the app check. | recorded in the Android hand-off in progress.md (review-close commit) |
| 12 | P3 | C. Concurrency | backend/app/main.py:92 | `documents_budget` is a sync `def`, so FastAPI 0.168 runs it in a worker thread (`run_in_threadpool`). `SlidingWindow.take` does check-then-append and assumes one thread; the miss limiter does run on the loop. I couldn't make it fail (8 threads, switch interval 1 µs, 30 trials), so this is hardening, not a bug. | fixed as FIX-018 in `d3ed447` |

### 1 (P2, resolved in the hand-off): the proxy note would make the IP limit spoofable
Evidence: in `uvicorn/middleware/proxy_headers.py` (0.56.0), `get_trusted_client_address` returns `x_forwarded_for_hosts[0]` when `always_trust` is set (`'*'`, lines 176-177). Cloud Run appends the real client IP to whatever `X-Forwarded-For` the client sent, so the first entry is the client's own choice. With a specific trusted list, uvicorn instead walks the header from the right and returns the first untrusted host (lines 180-187). That is the real client.

Suggested approach for the hosting feature (`docs/deploy.md`):
- On the deployed service, log the peer address and `X-Forwarded-For` once.
- Then trust only the front end's peer range, for example `--forwarded-allow-ips=169.254.0.0/16` if that is what Cloud Run shows, instead of `'*'`. Alternatively, have `documents_budget` take the last `X-Forwarded-For` entry behind a setting such as `TRUSTED_PROXY_HOPS=1`.
- Correct the progress.md line 414 hand-off at the same time.
- A one-line comment at `documents_budget` ("behind a proxy, `request.client` is only right if uvicorn trusts the proxy: see docs/deploy.md") would also tell a reader of `main.py` that the IP depends on deployment.

### Suggested patch for 2: sweep at most once per window
```python
# limits.py
self._last_sweep = -math.inf  # in __init__
...
if len(self._times) > _SWEEP_ABOVE and now - self._last_sweep >= self.window:
    self._sweep(now)
    self._last_sweep = now
```
Memory stays bounded by the names active within a window, as it is now, and the cost of sweeping drops to once a minute. `test_idle_names_are_forgotten_once_there_are_many` still passes, because its first sweep runs at once. Whether misses also need a per-IP budget, given that fake keys are free, is a design call. They spend no credits, but they do take upstream slots.

### Suggested wording for 7
- `_RESTRICTED_KEY_CODES` comment: "insufficient_permissions is the documented code; the live API sends missing_permissions, in the legacy status field (docs/elevenlabs-error-responses.md)."
- `HttpElevenLabs` docstring, second paragraph: "...mapped by HTTP status, except where the live API differs from the docs (docs/elevenlabs-error-responses.md): a wrong key is 400 invalid_api_key, a key over its own credit limit is 401 quota_exceeded, and a key without a permission is 401 with status missing_permissions."
- The mutation name "quota_exceeded precaution not recognised" in `TASK-014.json` could drop "precaution" in the same change.

### Suggested wording for 8
Add two rows: `app/config.py | Settings, read from the environment or .env` and `app/experiments.py | The A/B variant assignment for an app install`.

### Suggested wording for 9
"- `insufficient_permissions` or `missing_permissions` from the subscription endpoint means a restricted key: valid, credit balance unknown. From the speech endpoint, the key can't be used, so 401."

### 10 and 11
- 10: update the design §6 row to `{text, voice_id, install_id?}`, or note there that the PRD replaced `variant?`.
- 11: add to the Android feature's kanban that every `POST /v1/documents`, re-posts included, sends the install id used for `/v1/config`, and that a mismatch between the manifest's `variant` and `/v1/config` is logged.

### Suggested patch for 12
`async def documents_budget(...)` (no awaits inside), so the limiter always runs on the event loop and the request skips a thread hop.

## Auto-fixes applied (by the reviewer; committed as FIX-014, FIX-015, FIX-016 and with FIX-019)
One FIX item per bullet:
- **Finding 3**, `backend/app/eleven.py:207-208`: `int(cost) if cost.isascii() and cost.isdigit() else None`, with a one-line comment. Test: a new case `({"character-cost": b"\xb2"}, None)` in `test_speech_carries_the_credits_elevenlabs_charged` (`backend/tests/test_eleven_http.py`). It raised `ValueError` at eleven.py:208 before the fix. Because the fix changes the anchored line, I updated the three cost-line mutations in `mutations/FIX-010.json` by hand (new `old` text, line 208), and FIX-010 is still 8 of 8 killed. Suggested mutation for the FIX spec: drop `cost.isascii() and `. The new case kills it.
- **Finding 4**, `backend/tests/test_api_limits.py`: `test_requests_without_a_key_do_not_use_up_the_budget`. With `documents_per_minute=1`, three keyless posts get 401 and a keyed post then gets 200. Mutant: `documents_budget` without the `required_key` dependency, and the key checked by a second route dependency after it. Result: fails.
- **Finding 5**, `backend/tests/test_api_limits.py`: `test_joining_a_running_generation_is_never_limited`. With `misses_per_minute=1` and a slow fake, two simultaneous GETs from one key both get 200 and `fake.calls == 1`. Mutant: the miss-limit block moved above the late `_in_flight` lookup. Result: failed in 5 of 5 runs. (Adds `import asyncio` and `FakeElevenLabs`.)
- **Finding 6**, `backend/app/chunks.py:150-152`: the `serve` docstring paragraph reflowed. No behaviour change.

Line drift from the eleven.py comment: FIX-004, FIX-011, FIX-012 and TASK-014 now show `[moved: +1]` on dry-run, all onto the right lines. That includes TASK-014's "network errors not wrapped (stream)", whose nearest match, line 211, is the one in `_pieces`. Run `--update` when committing.

## Left for the maintainer (all resolved: see Resolution above)
- Finding 1: the proxy trust setting for Cloud Run, plus the progress.md and `docs/deploy.md` hand-off.
- Finding 2: sweep once per window (patch above); per-IP miss budget, a design call.
- Findings 7, 8 and 9: wording (above).
- Findings 10 and 11: the design doc row; the Android hand-off.
- Finding 12: `async def documents_budget`.

## Areas checked with no finding
- **`Speech` plumbing:**
  - `HttpElevenLabs` sets `cost` before its first `yield`, and the fake does too, so `_first_piece` always sees the final value. `_listen` reads `generation.cost` only after `anext(reader)` returns the first piece, so the starter's header carries the reported cost. A joiner reports 0, from both the early and the late lookup.
  - `contextlib.aclosing(speech)` closes the generator on every exit. On cancellation, `CancelledError` is raised inside the generator's `aiter_bytes` await and leaves through `async with client.stream`, which releases the response. `aclosing` is a harmless second guarantee, and closing a generator that never started is a no-op.
  - A failure after the first piece: the starter has already sent its headers (a real charge), the body is cut off, nothing is stored, and a warning logs only the error type. A retry starts afresh, as documented.
- **Error mapping against the recorded bodies:**
  - 400 `invalid_api_key`/`invalid_api_key` → `InvalidKey`.
  - 401 `quota_exceeded`/`quota_exceeded` → `OutOfCredits`. This depends on the order: the credit check comes before the 401 → `InvalidKey` rule, and does.
  - 401 `unauthorized`/`missing_permissions`: on the subscription call, the restricted check runs before `_error_for`, so the key is valid; on speech it is `InvalidKey`.
  - No ordering of the two fields maps any recorded body wrongly, because `_error_codes` returns both and every check is a set intersection.
- **Rate limiter:**
  - Window edges: a request exactly `window` seconds old has left the window. `Retry-After` is `ceil` of a positive wait. A refused request isn't counted. `limit` is a `PositiveInt`.
  - The miss limit is taken after the late lookup, with no await before `_start`.
  - Probe: keyless POSTs get 401 and spend no budget; a joiner gets 200 at 0 credits; hits are unlimited (existing test). TASK-022: 11 of 11 killed.
- **Key leakage:**
  - `caller_key` declares the header with no constraints, so FastAPI never answers 422 echoing it. Probe: `/v1/config` without an id gives a 422 with `input: null`, and a key header is not echoed. A malformed key on `/v1/me` gets a fixed 401 message.
  - Logs carry `key_fingerprint` (8 hex characters of sha256; keys hold 192 bits, so it can't be reversed) and error type names only.
  - httpx errors are re-raised `from None` with only the class name, which also covers h11's "Illegal header value" from a malformed `.env` fallback key. `test_the_raw_key_never_reaches_any_log` checks every logger at DEBUG.
- **A/B assignment:** `sha256("text_prep:" + id)[0] % 2` is fair (a uniform byte) and stable. It is salted per experiment. `install_id` is 1 to 128 characters on both `/v1/config` and the POST body, so they agree, and the client can't choose a variant directly.
- **Copy honesty:**
  - README privacy note: "never saves or logs it" is true. The key lives only in memory during a request and its generation task; the limiter keeps the fingerprint.
  - "8-character fingerprint": true.
  - "Up to 90 days" is stated as a hosting rule (correct: DiskStore has no expiry, and the README says so).
  - "Upper bound": one credit per spoken character at the listed rate, and neighbour text isn't billed (TASK-025).
  - The rate-limit numbers match the `Settings` defaults (20 and 30).
  - "Cache hits are never limited": true, and joiners aren't limited either.
  - The README endpoint table matches the routes. `.env.example` exists.
- **Hard rules:**
  - No key literal: the only `sk_` match is the all-zeros made-up key in the doc's curl example. No `.env` is tracked.
  - The fake is the default.
  - Cache key and commit-on-complete are unchanged.
  - POST, `/me` and `/config` spend no credits (`/me` reads the subscription, which is free).
  - No new abstractions: `SlidingWindow` is a concrete class, and `Speech` is a result type, not a protocol.
- **Mutation specs:**
  - TASK-019: lookup on line 175 (the late one), joiner on line 177 (late), empty stream on line 235 (after the loop). These are the intended lines.
  - TASK-021: `/me` except on line 168, not the chunk route's line 143.
  - FIX-007: early lookup on line 162.
  - All PLACED. Run results: TASK-019 8 killed and 2 HUNG (as before), TASK-021 4/4, FIX-007 1/1, TASK-022 11/11, FIX-010 8/8 (before and after the re-anchor), FIX-012 2/2. Every file was restored byte for byte.
- **Feature completeness against the PRD's Implementation Decisions:**
  - Covered: text prep, cache identity, `AudioStore`/`DiskStore`, `ElevenLabsClient` (HTTP and fake, with typed 401/402/429/quota errors), the chunk service (tee, commit on complete, disconnect, dedupe, the cap of 2, TTFB plus key-hash logging), and every endpoint in the contract with its status codes.
  - Settings (store directory, fake switch, fallback key, rate-limit values) are covered too, as are the per-IP and per-key limits, the 50/50 `/config`, and the real-API check with the neighbour-billing question answered.
  - Nothing is missing outside the stated out-of-scope list. One small mismatch: `/me` reports `valid`, but the field is always `true`, because an invalid key gives 401 instead. That matches the README, so I'm not counting it as a finding.

## Checks run
- `cd backend && uv run ruff check`: all checks passed. `uv run ruff format --check`: 34 files already formatted (before and after the fixes).
- `uv run pytest -q`: 261 passed before the fixes and 264 after them.
- New tests against their mutants: the cost case fails (`ValueError` at eleven.py:208); the keyless-budget test fails; the joiner test fails (5 of 5 runs). The source was restored from backups afterwards.
- Probes (a temporary test file in `backend/tests/`, deleted afterwards):
  - the joiner gets 200/200 at 12/0 credits;
  - keyless POSTs give 401 three times, then a keyed POST gets 200;
  - `character-cost: \xb2` raised `ValueError`;
  - `/v1/config` 422 body;
  - `/v1/me` malformed header → fixed 401.
- Limiter timing: `take` costs 1.66 ms with 10,001 active names, against 0.8 µs for an empty map. The thread-race probe (8 threads, `setswitchinterval(1e-6)`, 20 and 30 trials) showed no overshoot and no errors.
- uvicorn 0.56.0 `proxy_headers.py` lines 169-187 read for finding 1. FastAPI 0.168.0 `dependencies/utils.py:805` (`run_in_threadpool`) read for finding 12.
- `python3 -I .claude/scripts/mutate.py` with `--dry-run` on every spec (all PLACED after the FIX-010 re-anchor), and full runs as listed above.
- `git grep -nE 'sk_[A-Za-z0-9]{20,}'`: only the made-up all-zeros key in `docs/elevenlabs-error-responses.md:160` and the existing sentinel in `mutations/TASK-018.json`. `git ls-files` lists no `.env`. `backend/.env` was not read.
