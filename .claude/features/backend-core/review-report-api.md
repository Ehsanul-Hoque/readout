# api — Review Report
2026-12-15 · Base ref: `bf956a6` (main after cycle 2 merged, given by the caller) · Branch `backend-core/api`

Covered: 6 commits `68e40fe..3d91c68` (TASK-015 to TASK-020). 27 files, +2021/-47: `backend/app/{main,documents,keys,chunks,voices}.py` (new), `backend/app/eleven.py` (`aclose`, fake counters), `tests/conftest.py` and six `test_api_*.py` modules, plus kanban, progress and mutation specs. At the start, the working tree held only the kanban status change, which I ignored. After review it also holds the two auto-fixes below.

## Verdict: PASS-WITH-FIXES

**Resolution (updated 2026-12-15, after the fixes landed):** every finding is closed. Each code change is its own item and commit, at the maintainer's request.
- 1 (P1): FIX-007, `183adbf`. The reviewer's fix, verified: the new test fails without it (`'311' == '0'`) and passed 5 runs out of 5 with it. The kanban's TASK-019 note understated the gap; progress.md now records the wider cause.
- 2 (P3): FIX-008, `2d4509b`. The reviewer's fix, set aside while FIX-007 was committed, then re-applied test-first (`500 == 200`, then green).
- 3 (P2): FIX-009, `21235be`. The suggested patch, extended:
  - `ChunkService.aclose(grace_seconds=8.0)` also cancels and gathers the generations still running after the grace period, so shutdown always ends.
  - The parameter is `grace_seconds` because ruff's ASYNC109 flags `timeout`.
  - The fake refuses pieces after `aclose`, which makes the shutdown order testable.
- 4 (P3): accepted and documented, at the maintainer's decision. `serve`'s docstring says a joiner shares the starter's outcome and that a retry starts afresh. Committed with FIX-007.
- 5 (P3): REFACTOR-001, `9ccf5ec`. One `build_app` factory fixture in `conftest.py`. It also ignores a local `.env` `ELEVENLABS_KEY` unless a test passes one.
- 6 (P3): deferred to the hosting feature, at the maintainer's decision. It's recorded in progress.md (REVIEW-003 entry) for `docs/deploy.md`.

The sections below are the review as written on 2026-12-15.

There are no P0 findings. The one P1 (a double spend in the in-flight dedupe) is fixed in the working tree and has a regression test, so no P0 or P1 is still open. One P2 and four P3 items are left for the maintainer.

## Findings
| # | Severity | Category | Location (file:line) | Finding | Fix status |
|---|---|---|---|---|---|
| 1 | P1 | C. Correctness (credits) | backend/app/chunks.py:131-152 | Known gap 2 is wider than recorded. A request double-pays whenever a running generation **finishes** during that request's store reads. The generation doesn't have to start *and* finish in that window. With a store whose `get_spec` takes 100 ms (an R2 round trip), a second request that arrives near the end of a generation starts a second paid generation. | fixed by the reviewer; committed as FIX-007 in `183adbf` |
| 2 | P3 | C. Robustness | backend/app/chunks.py:43 | `Range: bytes=<5000 digits>-` made `int()` raise `ValueError` (Python's 4300-digit limit), so the reply was a 500. | fixed by the reviewer; committed as FIX-008 in `2d4509b` |
| 3 | P2 | C. Correctness (credits) | backend/app/main.py:50-53, chunks.py:123 | Known gap 1. Shutdown closes the ElevenLabs client while generations may still be streaming, for example one left running by a disconnected client. Those generations then fail and are not cached, even though ElevenLabs has already been paid. That is the waste the design's "finish and cache" rule is there to prevent. | fixed as FIX-009 in `21235be` (the patch, plus cancelling after the grace period) |
| 4 | P3 | C. Edge | backend/app/chunks.py:150-152, 195-200 | A joiner inherits the starter's pre-first-byte error. When the starter's key is invalid or out of credits, a joiner with a valid key also gets 401 or 402. | accepted and documented in `serve`'s docstring (committed with FIX-007, `183adbf`) |
| 5 | P3 | E. Duplication | tests/test_api_concurrency.py:19, test_api_misses.py:78,90, test_api_disconnect.py:62, test_api_documents.py:163 | The same "create_app plus ASGITransport(raise_app_exceptions=False) plus AsyncClient" block appears 6 times. `slow_app` and `failing_client` are the same function under two names. | fixed as REFACTOR-001 in `9ccf5ec` |
| 6 | P3 | Hosting note | (hosting feature) | Generation that continues after a client disconnects runs outside any request. On Cloud Run with request-based CPU allocation, that background work is throttled. | deferred to the hosting feature's `docs/deploy.md` (noted in progress.md) |

### 1 (P1, fixed; committed as FIX-007): a generation that ends during another request's store reads is paid for twice
The old flow in `serve` was: `audio_size` (await), then `get_spec` (await), then a single `_in_flight` lookup. Suppose generation G is running when request B arrives. B's `audio_size` sees no audio, because G hasn't committed yet. G then commits and runs `finally: del self._in_flight[key]` while B is still inside `get_spec`. B's lookup finds nothing, so B starts a second generation and spends the chunk's characters again. The window is the length of B's `get_spec` plus a few thread hops. With DiskStore that is about a millisecond. With R2Store in the hosting feature it is a network round trip. Progress.md (TASK-019) describes the gap as "a generation that starts and finishes entirely during another request's spec read". That understates it, and the earlier lookup that TASK-019 removed as redundant was the guard against exactly this case.

Evidence: a probe (scratchpad `probe_race.py`) used a DiskStore subclass whose `get_spec` sleeps 100 ms. A second GET fired 200 ms after the first one gave `fake.calls == 2`, and both responses reported `X-Readout-Credits: 311`.

Fix (working tree): `serve` looks up `_in_flight` once more, before any await, and joins at 0 credits if the caller has a key. The lookup after the awaits stays, because it is still what stops two simultaneous first requests from both starting a generation. What's left is a generation that starts and finishes entirely inside one request's store reads, which takes seconds against milliseconds. A keyless request still falls through to the existing path and gets 401. Regression test: `test_request_arriving_as_a_generation_finishes_does_not_pay_again` uses a store whose second `get_spec` returns only after the audio has been stored. It is event-driven, with no timing guesses. Without the fix it fails with `assert '311' == '0'`. With the fix it passes (5 of 5 runs).

### 3 (P2, suggested; applied in FIX-009): let running generations finish before closing the client
uvicorn's graceful shutdown waits for open connections, not for the service's detached tasks, and the lifespan then calls `eleven.aclose()` straight away. With `min instances 0` this is rare (Cloud Run scales to zero only after it has been idle), but it can happen on a deploy. Suggested patch:
```python
# chunks.py
async def aclose(self, timeout: float = 8.0) -> None:
    """Give running generations time to finish and be stored (Cloud Run allows 10 s)."""
    if self._tasks:
        await asyncio.wait(set(self._tasks), timeout=timeout)

# main.py lifespan
yield
await chunks.aclose()
await eleven.aclose()
```
Test: start a slow miss, run `api.router.lifespan_context(api)` to exit, and assert the audio is stored and the fake is closed afterwards.

### 4 (P3, accepted and documented): the joiner shares the starter's fate
Seen in the probe: starter key rejected, valid-key joiner gets `401`. It's self-healing (the generation leaves `_in_flight`, so a retry starts a fresh one with the joiner's key), and the overlap of two different users' requests is rare. The options are to accept and document it, or to have `_listen` retry with the joiner's own key when the joined generation fails before its first piece. I lean towards accepting it and adding one line to the `serve` docstring.

### 5 (P3, applied in REFACTOR-001): one client factory for the API tests
Add `def app_client(api: FastAPI) -> httpx.AsyncClient` (or a `make_client(tmp_path, fake, settings=None, store=None)`) to `conftest.py` and use it from the `client` fixture and the six inline copies.

### 6 (P3, deferred to hosting): note for the hosting feature
`docs/deploy.md` doesn't exist yet. When it's written, it should say why the service uses instance-based CPU allocation (`--no-cpu-throttling`), or else that a disconnected client's generation may stall until the next request. Otherwise the TASK-020 guarantee holds locally but not reliably on Cloud Run.

## Auto-fixes applied (by the reviewer; committed as FIX-007 in `183adbf` and FIX-008 in `2d4509b`)
One FIX item per bullet:
- **Finding 1**, `backend/app/chunks.py` (`serve`): an `_in_flight` lookup before the store reads; the comment on the second lookup now says "again". Test: `backend/tests/test_api_concurrency.py`, with the new `SpecReadOutlastsGeneration` store and `test_request_arriving_as_a_generation_finishes_does_not_pay_again` (imports `AsyncIterable` and `ChunkSpec` added). Suggested mutation for the FIX spec: delete the two early-join lines. The new test kills it (`'311' == '0'`).
- **Finding 2**, `backend/app/chunks.py` (`_BYTE_RANGE`): positions capped at 18 digits, so an overlong position no longer matches and is ignored (200 with the whole audio, as RFC 9110 allows). Test: a new case `"bytes=" + "9" * 5000 + "-"` in `test_range_that_cannot_be_read_serves_the_whole_audio` in `backend/tests/test_api_chunks.py`. It gave `500 == 200` before the fix. Suggested mutation: restore `\d*`.

Mutation specs: after the fixes, TASK-017 (18 of 18), TASK-018 (12 of 12), TASK-019 (8 killed, 2 HUNG) and TASK-020 (1 of 1) still catch everything, with anchors moved automatically. The re-anchoring (`--update`) was done when each fix was committed.

## Left for the maintainer (all resolved: see Resolution above)
- Finding 3: `ChunkService.aclose()` awaited in the lifespan before `eleven.aclose()` (patch above).
- Finding 4: accept and document, or retry the joiner with its own key.
- Finding 5: a shared test-client factory in `conftest.py`.
- Finding 6: a CPU-allocation note for `docs/deploy.md` in the hosting feature.

## Known gaps raised by the implementer
1. Shutdown doesn't drain generations. **Confirmed**, finding 3 (P2).
2. Double generation during `get_spec`. **Wider than recorded**, finding 1 (P1, fixed).
3. A joiner still needs a key. **Fine.** It matches the contract ("miss needs the key, else 401"). It also keeps a keyless client from sitting on someone else's in-flight paid audio before it is cached. The fix for finding 1 keeps this behaviour.
4. A hit reads the whole span in one `read_audio`. **Fine for this cycle.** A span is at most about 1 MB on local disk. The R2Store should stream ranged `get_object` bodies, and that belongs to the hosting feature.

## Areas checked with no finding
- **`_Generation` wake logic:** `read()` takes the current Event before it yields, and `_wake` sets that Event before replacing it. So a piece, a finish or a failure that happens while a reader is suspended at `yield` wakes it at once, and no wakeup is missed. Every exit from `_generate` ends in `finish()` or `fail()` (the `Exception` branch, plus the `CancelledError` branch, which re-raises), so readers can't hang. The one exception is a task cancelled before its first step: then neither runs and its `_in_flight` entry stays, but only loop teardown does that. One shared error object raised in several readers is harmless: the route maps by type to fixed messages, and the traceback only grows for log output.
- **`_in_flight` cleanup:** `finally: del` runs on success, error and cancel. There is no await between `finish()` or `fail()` and the `del`. A `KeyError` is impossible, because `_start` runs only when the key is absent, with no await in between.
- **Semaphore:** `async with` around the upstream stream only, so it is released on success, error and cancellation, before the store write. The slot-release test covers the error path, with timeouts.
- **Key leakage:** `caller_key` declares the header with no constraints, so FastAPI never answers 422 with the key echoed back. A malformed key gets a fixed 401 message. Upstream errors map to fixed messages (`_UPSTREAM_ERRORS`), and `HttpElevenLabs` messages carry only the status and the code (`from None`). No code in this cycle logs anything. uvicorn's access log has no headers. A mid-stream traceback carries the `ElevenLabsError` message only. `ELEVENLABS_KEY` stays a `SecretStr` until the moment it is used.
- **Error mapping:** 401 (and 403) → 401; 402, `insufficient_credits` and `quota_exceeded` → 402; 429 → 429; everything else, including an empty stream, → 502, with a JSON body before the first byte. After the first byte the response is cut off and nothing is stored (tested). A `ValueError` for a bad voice id would be a 500, but the 422 shortlist check in `DocumentRequest` makes it unreachable.
- **Range (RFC 9110 §14):** `a-b`, `a-` and `-n`; an end clamped to the audio; a suffix longer than the audio means the whole audio; `-0` and a start at or past the size give 416 with `Content-Range: bytes */size`. An invalid range, several ranges or another unit are ignored, which the RFC allows. A miss ignores Range, as the contract says.
- **Contract against the PRD and design §6:** the manifest has `prep_version`, `variant`, `model_id`, `estimated_credits` (uncached chunks only) and chunks with `index`, `hash`, `source_text`, `spoken_text`, `chars`, `cached` and a relative `url`. That matches design lines 83-94. POST answers 400, 413, 422 and 401 as specified and spends nothing (tested with `fake.calls == 0`). Chunk GET: a hit is 200 or 206 with `X-Readout-Cache: hit` and `X-Readout-Credits: 0` and needs no key; a miss is `audio/mpeg` with the miss header and the chunk's chars; 401 and 404 as specified. Not in this cycle: `install_id`/`variant` in the body (TASK-026), and rate limits, `/me`, `/config` and logging (hardening). Models live in `documents.py` rather than the design's sketched `models.py`. That's fine, because the layout in the design is a sketch.
- **Hard rules:** no key in the repo; the fake is the default (`create_app` reads `elevenlabs_fake`, and conftest injects the fake); the cache key is unchanged; audio is committed only after the stream completes (`write_audio` after the loop, mutation-checked); a miss streams pieces as they arrive (`_listen` waits only for the first one); POST spends nothing; no extra abstractions.
- **Event loop:** text prep runs in `asyncio.to_thread`, store I/O runs in threads (DiskStore), and httpx is async.

## Checks run
- `cd backend && uv run ruff check`: all checks passed. `uv run ruff format --check`: 25 files already formatted (before and after the fixes).
- `uv run pytest -q`: 218 passed before the fixes and 220 passed after them. `tests/test_api_concurrency.py` was run 5 times after the fix: 5 of 5 passed.
- The new race test with the early lookup removed: fails (`assert '311' == '0'`). The new Range case before the fix: fails (`assert 500 == 200`).
- Probe `/private/tmp/claude-501/s/443050973353/scratchpad/probe_race.py`: double generation (calls = 2, both 311 credits), the joiner inheriting a 401, and the `ValueError` from the overlong Range.
- `python3 -I .claude/scripts/mutate.py` on TASK-017 (18 of 18 killed) and TASK-018 (12 of 12 killed) against the fixed tree. TASK-019: 8 killed and 2 HUNG (counted as caught, as before). TASK-020: 1 of 1 killed. Every file was restored byte for byte.
- `git grep -nE 'sk_[A-Za-z0-9]{20,}|xi-api-key'`: the matches are the header name (`eleven.py:159`, docs, kanban, specs) and one sentinel `sk_777…7` in `mutations/TASK-018.json` (the "message passed on" mutation, all sevens). Test keys are built at runtime (`"sk_" + "0" * 48`). There is no real key literal. `git ls-files` lists no `.env`.
