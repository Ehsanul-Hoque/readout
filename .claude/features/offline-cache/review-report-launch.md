# launch — Review Report
2026-12-27 · Base ref reviewed: `11668db` (main after the cache cycle merged) · `11668db...6aef163` (7 commits: 52be3ef, eae98f6, 8febd4b, e3ff427, 4a82d51, b2739b6, 6aef163; 27 files, +643 / -78) plus the working tree (kanban.json: FIX-014 marked done with its commits)

## Verdict: PASS-WITH-FIXES

No P0 or P1. One stale README line fixed in the working tree; the rest are P2/P3 suggestions.

## Findings
| # | Severity | Category | Location (file:line) | Finding | Fix status |
|---|---|---|---|---|---|
| 1 | P2 | A7 / docs | README.md:156 (before the fix) | "What I'd do next" still listed "Let the server refuse to generate: a cached audio only request", which FIX-013/FIX-014 ship in this cycle. The README sold a shipped guard as future work and didn't mention it under How it works. | fixed by the reviewer; committed as FIX-015 in 2a9e396 |
| 2 | P2 | B contract | docs/plans/2026-12-13-readout-v1-design.md:77 | The design's `GET /v1/chunks/{hash}.mp3` row doesn't mention the new `X-Readout-Cached-Only` request header. backend/README.md and the PRD do. Checklist B wants the design doc updated in the same cycle. | fixed as FIX-016 (docs/plans/ is gitignored: local edit, no commit) |
| 3 | P3 | C correctness | backend/app/chunks.py:174-177 | `cached_only` is checked before the second `_in_flight` lookup. A cached-only request whose chunk starts generating while this request reads the store gets 404 instead of joining. backend/README.md says joining works "as usual", which holds only for the first lookup. The only cost is a spurious stop (re-post, then "Expired ... (~N credits)"), and nothing is charged. The new concurrency test passes only because its 10 ms sleep lands in the first lookup. | fixed as FIX-017 in 4706ce8 |
| 4 | P3 | G names | backend/app/main.py:166-167 | A cached-only refusal reuses `ChunkNotFound`, so its 404 body says "Unknown chunk: post the document again." The hash is known; only its audio is missing. The app ignores 404 bodies, but anyone reading the API with curl is misled. | fixed as FIX-018 in b61d6ed |
| 5 | P3 | G names | android/.../playback/PlaybackService.kt:83-87, :102 | The re-post comment says "The server forgot this chunk (its spec expired)", and the stop message says "Expired on the server". Both now also cover a cached-only refusal, where the spec still exists and only the audio is gone. | fixed as FIX-019 in 701d3d1 (comment; the user-facing message kept, maintainer decision) |
| 6 | P3 | G names | android/.../playback/ChunkSource.kt:66, :71, :75 | The parameter is now `skippedOnPhone`, but the field it fills is still `expected` (its first-cycle name). With `mayGenerate` next to it, `expected` no longer says what it holds. | fixed as FIX-020 in 27c2ca3 |

### Focus areas checked (no finding)
- **Consent end to end.**
  - Play all covers `needsGenerating(local)`. This is the same `toGenerateOnce` set that `consentForPlayAll` counts, over the whole document, so a resume point past some chunks still covers the rest. A repeated hash is covered once and its repeat goes header-free (hit or join).
  - A tapped NOT_FETCHED chunk covers itself. A tapped FRESH or CACHED chunk covers nothing, so a lost server copy gives 404, then a re-post, then `costAfterRepost(onlyChunk)` stops with the cost.
  - The re-post path covers nothing, and it only goes on when `costAfterRepost` is null, which leaves nothing to generate.
  - Resuming from the notification, headphones, mini player or ENDED replays the same queue under the consent that built it.
  - Prefetch reads through the same factory, so the same rule applies.
  - A Range continuation of a part-way chunk keeps the header: `buildUpon` in CacheDataSource carries `httpRequestHeaders`, and the server honours Range on hits.
  - The 404 loop is still bounded by `reposted`.
  - Samples never carry the header.
  - After process death `mayGenerate` resets to empty, so the app blocks rather than spends.
  - Old app with new server: no header, behaviour unchanged (`== "1"` only). New app with old server: the header is ignored and the app behaves as before.
- **serve().** The header only acts after the hit check and after the spec check (unknown hash is still 404 first), and before the key check. A request without the header follows the same path as before. Hits and ranges are unaffected (tested).
- **Deploy order.** `deploy.yml` runs on `workflow_run` of `backend` on main, so the server deploys on merge. `release.yml` is tag-driven. Confirm the deploy run passed before pushing `v1.1.0`.
- **Repeated-chunk counting.** `recordFresh` updates every row with the hash (`WHERE hash = :hash`), and `repost` copies credits by hash. So within a document, rows with the same hash always hold equal credits, and `distinctBy { hash }` counts each charge once, including a hash charged twice. The repository sequence test covers a miss followed by a hit.
- **Pause fix.** `docPlaying` and the row's `isCurrent && playing` both imply `playWhenReady && ACTIVE`, so `toggle()` always pauses. Other taps are unchanged.
- **README numbers.** 0.24 s, 0.23 s and 0.9 s, the 229–476 ms range with its 241 ms median, Poco 335 ms and 536–790 ms all match progress.md (TASK-001, TASK-010, TASK-011). No personal details. The privacy bullet matches LocalAudio (app cache folder, 200 MB LRU).
- **Mutation specs.** Every anchor in `mutations/*.json` for this feature matches its stated line in the current code, checked by script.

### 2. Design doc: suggested patch
Append to the `GET /v1/chunks/{hash}.mp3` row (line 77): "With `X-Readout-Cached-Only: 1`, a miss that would start a generation returns `404` instead (hits, ranges and joining a running generation unchanged; amended 2026-12-26, offline-cache FIX-013)."

### 3. serve(): suggested patch
Move the check below the second lookup so a request that can join always does:
```python
running = self._in_flight.get(key)   # the existing second lookup
if running is not None and api_key is not None:
    return await self._listen(running, starter=False)
if cached_only:
    raise ChunkNotFound(key)
if api_key is None:
    raise KeyRequired(key)
```
(The order needs to stay "no await between the lookup and `_start`".) The concurrency test then no longer depends on its sleep.

### 4. 404 body: suggested approach
Raise a `NotCached(ChunkNotFound)` subclass, or pass a message, so the 404 detail reads "Not cached, and generating it wasn't asked for." Status and app behaviour stay the same.

### 5. PlaybackService wording
Comment: "The server has no audio for this chunk (its spec expired, or the app asked for cached audio only): post the document again ...". For the user-facing message, "Not on the server any more. Play again to generate it (~N credits)." would fit both cases. This is optional, since "Expired" is close enough for users.

### 6. ChunkSource field name
Rename `expected` to `skippedOnPhone` (field and its use in `refuse`). If you do, re-anchor any mutation spec that names `expected`.

## Auto-fixes applied (committed as FIX-015 in 2a9e396)
- README.md: removed the "Let the server refuse to generate" bullet from What I'd do next, because it shipped in this cycle. Added one sentence to "Cached on the phone too": every chunk request the consent didn't cover is sent as cached only (`X-Readout-Cached-Only`), so the server answers 404 instead of generating it. This matches `ChunkSource.kt:201` and `chunks.py:176`.

## Resolution
All six findings closed (2026-12-27), every recommendation accepted by the maintainer; verdict unchanged, PASS-WITH-FIXES.
- 3 was the join check the first FIX-013 version had and dropped when no test could reach it; it is back with a deterministic test that holds the store read until the other generation starts.
- 5 changed only the comment: "Expired on the server" stays as the stop message, since the server has lost the audio in both cases.
- The deploy check before the tag is part of TASK-012.

## Left for the maintainer (at review time)
- Findings 2-6 above (design-doc amendment, serve() ordering, 404 detail, comment and message wording, field rename).
- Before tagging v1.1.0, confirm the merge's `deploy` run succeeded.

## Checks run
- `cd backend && uv run ruff check && uv run ruff format --check && uv run pytest -q`: all checks passed, 294 passed.
- `cd android && ./gradlew testDebugUnitTest lintDebug spotlessCheck`: exit 0, 90 tests, 0 failures.
- Mutation-anchor script over `.claude/features/offline-cache/mutations/*.json`: every `old` string found at its `line`.
- `git grep -nE 'sk_[A-Za-z0-9]{20,}'`: only pre-existing placeholders (test fixture, mutation spec, docs curl example). The cycle diff has no key or personal-detail matches.
- Read in full: ChunkSource.kt, Credits.kt, the PlaybackService re-post and error path, PlayerConnection.play/toggle, Queue.kt, the LibraryScreen card and consent sheet, chunks.py serve(), deploy.yml and release.yml triggers.
