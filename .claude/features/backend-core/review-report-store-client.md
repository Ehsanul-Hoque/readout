# store-client — Review Report
2026-12-14 · Base ref: `10ca6bc` (merge-base with `main`, the merge of cycle 1) · Branch `backend-core/store-client`

Covered: 6 commits `d7b00c3..a980fb8` (TASK-010 to TASK-014 plus the docs commit). 17 files, +1288/-15: `backend/app/{store,config,eleven}.py`, `app/assets/fake-speech.mp3`, `.env.example`, four test modules, kanban/progress/mutation specs. The working tree was clean at the start. After review it holds only the auto-fix below.

## Verdict: PASS-WITH-FIXES

**Resolution (updated 2026-12-15, after the fixes landed):** every finding is closed, one FIX item and one commit each, at the maintainer's request.
- #1: FIX-004, `51df4fa`: the reviewer's fix, plus a mutation check.
- #2: FIX-005, `998f3f3`. The suggested `quote()` was checked first and is not enough: it leaves a voice id of `..` unchanged, and `/v1/text-to-speech/../stream` still resolves to `/v1/stream`. So the client now refuses any voice id that isn't letters and digits, before any request is sent. Cycle 3 still validates against the shortlist (422).
- #3: FIX-006, `f17628a`. Option (b) was chosen over the recommended (a): fixing `chunk_key` itself makes both paths agree by construction, with no rule to remember in cycle 3. The pinned key is unchanged.
- #4: FIX-006, `f17628a`.

The sections below are the review as written on 2026-12-15.

There are no P0 or P1 findings. The reviewer fixed one P2 correctness bug (committed as FIX-004 in `51df4fa`). The other P2 and the two P3 items were resolved as above.

## Findings
| # | Severity | Category | Location (file:line) | Finding | Fix status |
|---|---|---|---|---|---|
| 1 | P2 | C. Correctness | backend/app/eleven.py:169-180 | `_error_code` called `.get` on whatever `response.json()` returned. An error response with a non-object JSON body (`"oops"`, `[...]`, `null`, for example from a proxy) raised `AttributeError` instead of an `ElevenLabsError`. That broke the protocol's "raises an ElevenLabsError" contract, so cycle 3 would have answered 500 instead of mapping to 502. | fixed by the reviewer; committed as FIX-004 in `51df4fa` |
| 2 | P2 | C. Correctness / defence in depth | backend/app/eleven.py:132 | `spec.voice_id` is put into the URL path unescaped, and httpx removes dot segments: voice_id `../../user` sends a POST to `https://api.elevenlabs.io/user/stream` carrying the key. Today nothing untrusted reaches it. In cycle 3, `voice_id` comes from the `POST /v1/documents` body. | fixed as FIX-005 in `998f3f3` (voice id validated, not quoted) |
| 3 | P3 | C. Latent invariant | backend/app/store.py:51, 58-65 | `ChunkSpec` coerces int settings to float (`{"stability": 1}` becomes `1.0`), so `spec.key` (`249724d6…`) differs from `chunk_key(...)` called with the same raw dict (`7504f447…`). This is harmless while the spec is the only caller. If cycle 3 builds the manifest hash with `chunk_key(raw_settings)` and stores the spec with `put_spec` (which uses `spec.key`), every chunk GET would 404. | fixed as FIX-006 in `f17628a` (option b: `chunk_key` normalises numbers) |
| 4 | P3 | G. Words that no longer fit | backend/app/store.py:93 | The DiskStore docstring says file work "never blocks the event loop". The failure path of `write_audio` (lines 132-133) closes and unlinks synchronously. That is a reasonable choice, because awaiting during cancellation is unreliable, but "never" overclaims. | fixed as FIX-006 in `f17628a` |

### 1 (P2, fixed): non-object JSON error bodies escaped the typed errors
I reproduced it before the fix: `_error_for(httpx.Response(502, content=b'"oops"'))` raised `AttributeError: 'str' object has no attribute 'get'`, and the same happened for `[1]` and `null`. The fix parses the body once and reads `detail` only when the body is a dict. I added the test case `test_upstream_errors_become_typed_errors[502-non-object-body]`. It failed before the fix (`AttributeError` at eleven.py:171) and passes after it.

### 2 (P2, suggested; resolved differently in FIX-005): escape voice_id in the request path
Evidence: `httpx.URL("https://api.elevenlabs.io/v1/text-to-speech/../../user/stream")` gives `https://api.elevenlabs.io/user/stream`. Most of the exposure is to the caller's own key. With the local `ELEVENLABS_KEY` fallback, though, the request would carry the server's key to an arbitrary ElevenLabs path. Where to validate is a cycle-3 design call, so I did not auto-fix it. Suggested fix, ideally both:
```python
# eleven.py
from urllib.parse import quote
f"{self.base_url}/v1/text-to-speech/{quote(spec.voice_id, safe='')}/stream"
```
(verified: this gives `.../text-to-speech/..%2F..%2Fuser/stream`, a single segment), and in cycle 3, validate `voice_id` in the request model (for example `^[A-Za-z0-9]{1,64}$`) so a bad ID gets a 422.

### 3 (P3, maintainer decision; resolved with option (b) in FIX-006): one source of truth for the hash
Options: (a) in cycle 3, compute manifest hashes only through `ChunkSpec(...).key` (simplest; add a test that the manifest hash equals the stored spec's key), or (b) make `chunk_key` normalise numbers itself (for example, coerce non-bool numbers to float). Option (b) changes the pinned key only for integer settings; the pinned test uses floats, so it would still pass. I recommend (a) plus a note in progress.md.

### 4 (P3, suggested wording; applied in FIX-006)
`"""... File work runs in a worker thread so it does not block the event loop (only the cleanup after a failed write is done inline)."""`

## Auto-fixes applied (by the reviewer; committed as FIX-004 in `51df4fa`)
- `backend/app/eleven.py`: `_error_code` handles a JSON body that is not an object (finding 1).
- `backend/tests/test_eleven_http.py`: new parametrised case `502-non-object-body`. The `body` parameter annotation changed from `dict` to `object` to match.

## Left for the maintainer (all resolved: see Resolution above)
- Finding 2: quote `voice_id` in the URL and/or validate it at the API boundary in cycle 3.
- Finding 3: decide whether hashes come only from `ChunkSpec.key` or `chunk_key` normalises numbers.
- Finding 4: docstring wording.

## Hard-rule and contract check (no violations)
- No key in the repo: the key grep found no matches, `.env` is not tracked, and `backend/.env` and `backend/.audio-cache/` are gitignored. `Settings.elevenlabs_key` is a `SecretStr`, and a test asserts it is hidden in repr, str and model_dump_json. Error messages carry only the status, the code and the exception class name (`from None` drops the httpx cause). Nothing in this cycle logs anything.
- Fake by default: `elevenlabs_fake=True`, tested and mutation-checked. `.env.example` sets `ELEVENLABS_FAKE=1`.
- Cache key: `[spoken_text, voice_id, model_id, voice_settings, prep_version]`, which matches design doc line 97. Neighbour text and speed are excluded, and the parameter set is asserted. `upstream_normalization` is not in the key, but it is implied by the variant, which is part of `prep_version` (design line 204). This is acceptable.
- Atomic writes: audio goes to a uniquely named `.part` file, is renamed with `os.replace` only after the last piece, and the partial file is deleted on any `BaseException`, cancellation included. The test that a reader mid-write sees no audio covers the rename guarantee. Spec files are atomic too. The key guard blocks path traversal.
- Event loop: all happy-path file I/O runs through `asyncio.to_thread`, and httpx is async.
- Scope: `AudioStore` and `ElevenLabsClient` are the two protocols the design names. No extra layers.
- Known decisions (`audio_size`, async piece stream, self-frozen pinned key, status-first error mapping with labelled precautions, legacy `status` read only when `code` is missing): all reviewed and sound as recorded. I am not re-flagging them.

## Checks run
- `cd backend && uv run ruff check`: all checks passed. `uv run ruff format --check`: 13 files already formatted.
- `uv run pytest -q`: 151 passed before the fix and 152 passed after it.
- Probe script (scratchpad): confirmed findings 1, 2 and 3 with the outputs quoted above.
- `python3 -I .claude/scripts/mutate.py .claude/features/backend-core/mutations/TASK-014.json`: 11 of 11 killed after the fix, and every file was restored byte for byte.
- `git grep -nE 'sk_[A-Za-z0-9]{20,}'`: no matches. `git ls-files | grep .env$`: none. `git check-ignore`: `.env` and `.audio-cache/` are ignored.
