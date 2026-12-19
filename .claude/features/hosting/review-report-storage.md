# storage — Review Report
2026-12-19 · Base ref: `e6b80c6` (main before this cycle, given by the caller) · Branch `hosting/storage`

Covered: 4 commits `72e7fae..fb2e042` (plan, then TASK-001 to TASK-003). 28 files, +1438/-56: `backend/app/{store,config,main}.py`, `tests/test_{store,config,api_basics}.py`, `pyproject.toml`/`uv.lock` (boto3; dev: moto[s3], freezegun), README and `.env.example`, the hosting feature docs and mutation specs, and 12 re-anchored backend-core mutation specs. Working tree at the start: kanban status changes, `progress.md` and an empty `qa.md` (read, not reviewed as code). After the review it also holds the auto-fixes below.

## Verdict: BLOCKED

One open P1 (finding 1). It isn't a code bug in this cycle. The expiry-order rule this cycle implements is needed, but it can't keep its promise by itself. The other half is the lifecycle rule TASK-012 will create. To unblock, decide on the rule shape in the PRD and in TASK-012 (no code change here), then re-check. Everything else passes. The R2Store matches DiskStore's semantics on every path ChunkService uses, every boto3 call runs in a worker thread, and the secret is a `SecretStr` that is never printed.

## Resolution
The cycle is no longer blocked. The maintainer took every recommendation on 2026-12-19.
- **#1 (P1)** is resolved in the plan, not the code: the PRD's retention decision now uses two lifecycle rules, `specs/` after 88 days and `audio/` after 90, so a chunk's text is always deleted before its audio even though Cloudflare deletes within about a day in no set order. TASK-012 sets them up; TASK-008 also confirms on the real bucket that a copy onto the same key resets an object's age (otherwise the refresh re-uploads instead).
- **#2, #3** (the reviewer's fixes) committed as FIX-001 (`f06a461`) and FIX-002 (`45c0fb6`); #8's header rename went into FIX-002.
- **#4** FIX-003 (`8b4bffc`): `R2Store.read_audio` raises when the object has gone, as DiskStore does.
- **#6** FIX-004 (`58369cc`): the audio is refreshed before the spec is written.
- **#7** FIX-005 (`fa481d9`): 5 s connect and 15 s read timeouts, standard retries with 3 attempts in all.
- **#5** won't fix: one extra HEAD per chunk on a post is cheap and inside R2's free tier.
- While fixing, four mutation anchors were found on the wrong copy of a repeated line (one already wrong since TASK-002's re-anchor); all were repointed and every anchor was read against its line text. After the fixes: ruff clean, 287 tests, every hosting spec and the re-anchored backend-core specs kill every mutation.

## Findings
| # | Severity | Category | Location (file:line) | Finding | Fix status |
|---|---|---|---|---|---|
| 1 | P1 | A3 / C | `.claude/features/hosting/prd.md` (Storage › Expiry order; Retention), `kanban.json` TASK-012; `backend/app/store.py:180-193` | "Audio never older than its spec" doesn't make expiry safe when both objects carry the same 90-day rule. They expire within milliseconds of each other, R2 deletes "typically within 24 hours" with no ordering guarantee, so the audio can go first while the spec lives on. A play in that window generates and charges for a chunk the app shows as cached. | resolved in the plan: two lifecycle rules, specs/ 88 days and audio/ 90 (PRD Update Log 2026-12-19, maintainer decision); set up in TASK-012 |
| 2 | P2 | C | `backend/app/config.py:36-41` | `STORE=r2` with empty values (`R2_BUCKET=` uncommented from `.env.example`, an empty secret) passed the startup check (`is None`), giving the endpoint `https://.r2.cloudflarestorage.com` and a failure on the first request instead of at startup | fixed by the reviewer; committed as FIX-001 in f06a461 |
| 3 | P2 | F | `backend/tests/test_store.py` (end), `backend/app/store.py:249-250` | No test pinned that an S3 error other than not-found propagates. Widening `_missing` (e.g. `return True`) survived every test. That is the money path: a transient HEAD failure read as "no audio", with the spec present, starts a paid regeneration of a cached chunk. | fixed by the reviewer; committed as FIX-002 in 45c0fb6 |
| 4 | P3 | C | `backend/app/store.py:217` | `read_audio` returns `b""` when the object is missing (`data or b""`). Between `_hit`'s HEAD and the GET (an expiry landing in that gap), the response promises `Content-Length: N` and sends 0 bytes. DiskStore raises `FileNotFoundError` there. | fixed as FIX-003 in 8b4bffc |
| 5 | P3 | D | `backend/app/documents.py:75-76`, `backend/app/store.py:192` | With R2, a POST does put + HEAD (+ copy) per chunk in `put_spec`, then a second HEAD per chunk for `audio_size`: up to 50 puts, 100 HEADs and 50 copies for a 10,000-character document, all through the default thread pool shared with chunk reads | won't fix (maintainer decision, 2026-12-19) |
| 6 | P3 | C | `backend/app/store.py:188-193` | If the copy fails after the spec write, the spec is newer than its audio until the next post (the POST returns 500). Touching the audio before writing the spec closes that gap. It only matters together with finding 1's margin. | fixed as FIX-004 in 58369cc |
| 7 | P3 | D | `backend/app/main.py:84-90` | The boto3 client uses the default timeouts (60 s connect/read) and legacy retries (up to 5 attempts). A stalled R2 can hold a hit's HEAD for minutes on a server whose headline metric is time to first audio. | fixed as FIX-005 in fa481d9 |
| 8 | P3 | G | `backend/tests/test_store.py:77` | The section header `# --- ChunkSpec and DiskStore ---` now heads tests that run against both stores | fixed in FIX-002 (45c0fb6) |

### 1 (P1): the expiry order needs a margin in the lifecycle rule, not only a refresh

**Why it matters.** The PRD says the refresh "makes every expiry safe" and that a spec "always expires first" (progress.md, TASK-002). With one rule of 90 days on the whole bucket (TASK-012), a spec and its refreshed audio are written milliseconds apart and reach expiry at practically the same moment. Cloudflare's lifecycle page (checked 2026-12-19) says objects are "typically removed within 24 hours" of expiry and gives no deletion order. So for up to a day, the bucket can hold the spec without its audio. `ChunkService.serve` (chunks.py) then sees `audio_size` None, then a spec, then generates. A caller with a key, such as the app playing from a manifest that showed the chunk as cached, is charged without the confirm sheet. Rare (it needs a play inside that window), but this is hard rule 3, and the cycle's stated purpose is to close exactly this path.

**Evidence.** `store.py:188-193` makes audio's last write ≥ the spec's. Nothing makes the spec *expire* first. The code is correct and still needed: without it, audio could be months older than the spec.

**Suggested approach (TASK-012 and the PRD, no code in this cycle):** two prefix rules with a margin longer than R2's deletion lag. For example:
- `specs/` expires after 88 days and `audio/` after 90 days. The copy stays "until 90 days after anyone last generates the same text", which stays true and doesn't overclaim, since the text goes earlier.
- Or `specs/` 90 and `audio/` 92, with the copy adjusted to the audio's age.

Then a spec always disappears well before its audio: the next play is still a free hit, and after both are gone it's a 404 and the app's free re-post. Update the PRD's Expiry-order and Retention bullets, TASK-012's description and the TASK-008/012 checks, so they state the margin as the guarantee and the refresh as what keeps the margin meaningful.

### 2 (P2): empty R2 settings now fail at startup (fixed)
`missing = [... if not getattr(self, name)]`, with a comment. `SecretStr("")` is falsy, so an empty secret counts as missing too (checked: env `R2_BUCKET=` yields `''`). New test `test_r2_store_treats_empty_settings_as_missing`. TASK-003's spec was re-anchored ("present settings reported as missing", now line 39) and gained "empty settings accepted" (`if getattr(self, name) is None]`): 8 killed, 1 COMPILE as before.

### 3 (P2): non-not-found S3 errors propagate (test added)
`_missing` itself is correct. Only `404`/`NoSuchKey`/`NotFound` read as missing, so 403, 5xx and SlowDown propagate as a 500 rather than a regeneration. A HEAD on a missing bucket also says `404`, but the following `get_spec` raises `NoSuchBucket`, so a misnamed bucket fails loudly and never generates. The gap was only that no test held this. New test `test_s3_errors_other_than_not_found_are_not_read_as_missing` uses botocore's public `Stubber` (HEAD 403, GET 500 → `ClientError`). TASK-001's spec gained "any S3 error read as missing" (`return True`), killed: 14/14.

## Auto-fixes applied (committed as FIX-001 in f06a461 and FIX-002 in 45c0fb6)
- `backend/app/config.py`: empty R2 settings count as missing (finding 2).
- `backend/tests/test_config.py`: `test_r2_store_treats_empty_settings_as_missing`.
- `backend/tests/test_store.py`: `test_s3_errors_other_than_not_found_are_not_read_as_missing`, plus imports `ClientError` and `Stubber` (finding 3).
- `.claude/features/hosting/mutations/TASK-001.json`: + "any S3 error read as missing".
- `.claude/features/hosting/mutations/TASK-003.json`: one anchor moved for the new condition, + "empty settings accepted".

## Left for the maintainer
- **1:** see above.
- **4:** make a missing object an error, as on disk:
  ```python
  data = await asyncio.to_thread(self._get, f"audio/{_checked(key)}.mp3", byte_range)
  if data is None:
      raise FileNotFoundError(key)  # expired between the size check and the read
  return data
  ```
- **5:** optional. Either let `build_manifest` skip the second HEAD (have `put_spec` return the audio size it already looked up; that changes the Protocol and DiskStore), or accept it: it's free-tier Class B traffic and about a second on a large post. At minimum, note the cost. If you keep it, consider a dedicated `ThreadPoolExecutor` for R2 so a big post can't queue a hit's read behind 200 store calls.
- **6:** in `put_spec`, look up the audio and touch it before writing the spec. A failed spec write then leaves the audio newer, never older.
- **7:** `botocore.config.Config(connect_timeout=5, read_timeout=15, retries={"mode": "standard", "max_attempts": 3})` in `_open_store`.
- **8:** `# --- ChunkSpec and the stores (each test runs on DiskStore and R2Store) ---`.
- **Noted, no change needed:**
  - Copy-onto-self with `MetadataDirective=REPLACE` is the standard S3 idiom, and AWS refuses a same-key copy without a change. Its only side effect is that Content-Type resets to the default. The default is the same as the original's, since `put_object` sets none, and the server always answers with `media_type="audio/mpeg"`, so it doesn't matter. R2's same-key behaviour is unverified, and TASK-008's check stays as planned.
  - `test_r2_settings_give_the_app_an_r2_store…` reads `client._request_signer._credentials`, which is private botocore. It's commented and acceptable, and could break on a botocore upgrade.
  - Thread safety: one client from `boto3.client` built at startup, used from worker threads. Clients are thread-safe, and no session is shared.
  - `write_audio` is only ever called by ChunkService with `_replay(generation.pieces)` after the stream completed, so collecting in memory adds nothing to time to first byte.

## Checks run
- `uv run ruff check` and `ruff format --check`: clean (before and after the fixes).
- `uv run pytest -q`: 281 passed at HEAD, 283 with the two new tests.
- Mutation specs:
  - `mutate-python.py` hosting TASK-001: 14/14 killed (13 + new).
  - TASK-002: 4/4 killed.
  - TASK-003: 8 killed + 1 COMPILE (the new mutation is killed; the COMPILE is "default store is r2", which fails at import as before).
  - backend-core TASK-011: 4/4 killed.
- Re-anchored backend-core specs: `--dry-run` on all 12 (FIX-009/013/015, TASK-011/015/016/017/018/021/022/023/026). No mutation reported "moved". The three hand-fixed anchors land on the intended lines: TASK-011's `PositiveInt` on `misses_per_minute`, `SecretStr | None` on `elevenlabs_key`, and TASK-021's `except ElevenLabsError` at main.py:186, which is `/v1/me`'s handler.
- Env check: `STORE=r2` with empty R2 values → `''` and `SecretStr('')` were accepted before the fix.
- Key and secret scan:
  - `git grep -nE 'sk_[A-Za-z0-9]{20,}|xi-api-key'`: only docs, kanban and this agent's file match.
  - `git ls-files`: no `.env` tracked.
  - `.env.example` and the README hold only blank R2 placeholders.
  - The settings-print test covers `r2_secret_access_key`.
  - No logging in `store.py`.
- Docs: Cloudflare R2 boto3 example (endpoint and `region_name="auto"` match `_open_store`) and R2 object lifecycles (deletion within 24 h, no order guarantee, per-prefix rules supported).
- Not done, per constraints: `backend/.env` not read; no ElevenLabs, R2 or cloud calls; no commits.
