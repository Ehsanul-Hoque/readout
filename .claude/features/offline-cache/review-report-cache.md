# cache — Review Report
2026-12-25 · Base ref reviewed: `94295a4` (main before the cycle) · Branch `offline-cache/cache` (draft PR 24)

Covered: 12 commits `f75c52e..9ee1c6a` (31 files, +1853 / -90; Android main: ReadoutApp, Credits, Db, Repository, Settings, ChunkSource, FirstAudio, LocalAudio (new), Measurements, PlaybackService, AboutScreen, HomeScreen, LibraryScreen, ReadoutViewModel; tests: CreditsTest, RepositoryTest, ChunkSourceTest, FirstAudioTest, LocalAudioTest (new); feature docs). Working tree at review start: `kanban.json` only (TASK-010 commit SHA). No backend, Docker or CI changes.

## Verdict: PASS-WITH-FIXES

No P0 or P1 findings. The hard rules hold: no key in the diff, nothing new logged, no new spending path, and the server cache is untouched. One race was fixed in the working tree. Two P2s are left for the maintainer.

## Findings
| # | Severity | Category | Location (file:line) | Finding | Fix status |
|---|---|---|---|---|---|
| 1 | P2 | C (credits/consent) | data/Repository.kt:111, data/Credits.kt:15,29; prd.md:82 | After a re-post, a chunk the phone still holds goes back to `NOT_FETCHED`. Play all's consent, the card's "~N to play" and `costAfterRepost` then count it. Playing it from the phone makes no request, so the status never changes back and every later Play all asks again. The estimate is too high, never too low. The PRD claim "which a played chunk never is again" is not true on the expired path. | fixed as FIX-008 in 009a3df (consent guard, maintainer's choice 2026-12-25); PRD corrected as FIX-007 in 5e79b47 |
| 2 | P2 | C (threads) | playback/LocalAudio.kt:36-56 | `refresh()` / `remove()` ran unsynchronized from loader threads (`ChunkOrSample.close`) and `Dispatchers.IO` (view model). A set computed earlier could overwrite a newer one, for example a removed chunk showing "Cached locally" again until the next refresh. | fixed by the reviewer; committed as FIX-002 in 2ad701b |
| 3 | P2 | D (main thread) | ReadoutApp.kt:42, LocalAudio.kt:29; MainActivity.kt:38 | `AppContainer` is first built in `MainActivity.onCreate`. `LocalAudio`'s initializer calls `cache.keys`, which blocks until `SimpleCache` finishes initializing (opens its SQLite index, lists the cache folder). That is disk I/O on the main thread at launch, and it grows with the cache (up to ~650 files). | fixed as FIX-003 in a0df3f0 |
| 4 | P3 | D | LocalAudio.kt:37-39, ChunkSource.kt:180 | Every chunk close (including each seek) runs the missing-file sweep: one `File.exists()` per span of every key in the cache, on the loader thread. The sweep is only needed after a "Clear cache", which the Library's resume check already covers. | fixed as FIX-004 in 40941e1 |
| 5 | P3 | C | ChunkSource.kt:180,187-193 | Drop-on-failure also drops a chunk that is already complete if an `IOException` reaches a cache-only read. The likely case is an `InterruptedIOException` when a cancel interrupts `startReadWrite` waiting on the key's lock (the same hash loaded twice). Once the server has forgotten it, this loses the free replay. A complete entry is always one whole recording, so it never needs dropping. | fixed as FIX-005 in a6b78be |
| 6 | P3 | E (duplication) | LocalAudio.kt:61-66, ChunkSource.kt:85,95-98,153-155, Measurements.kt:33-38 | "hash = last path segment without `.mp3`" is written three times, and the `/v1/chunks/` prefix twice. If one copy changes alone, the cache key, the credits record and the TTFA tag stop agreeing. | fixed as FIX-006 in 60f8525 |
| 7 | P3 | F | ChunkSourceTest.kt, CreditsTest.kt | Two missing cases. (a) Continuing a part-way chunk while the server is still generating: the server returns a 200 miss from byte 0 with 0 credits, the app must skip to the cached offset, and credits must stay unchanged. This is the one continuation sequence that goes through `recordFresh`. (b) The status line for `NOT_FETCHED` + local, the combination the PRD lists and finding 1 makes reachable. | fixed by the reviewer; committed as FIX-002 in 2ad701b |
| 8 | P3 | F (hygiene) | LocalAudioTest.kt:36, ChunkSourceTest.kt:64,81 | The `StandaloneDatabaseProvider` opened in each test was never closed. The test run logged 26 "resource acquired but never released" warnings with SQLite stacks from `SimpleCache.initialize`. | fixed by the reviewer; committed as FIX-002 in 2ad701b |
| 9 | P3 | G | LocalAudioTest.kt:38 | The KDoc "Reads [bytes] of a chunk's audio…" refers to a parameter that doesn't exist. | fixed by the reviewer; committed as FIX-002 in 2ad701b |
| 10 | P3 | A7 (copy, timing) | README.md:95-101, android/README.md | The README privacy notes don't mention the phone cache yet. That is planned for the launch cycle (TASK-011). They don't overclaim, but if this cycle merges to main first, main's README is incomplete until launch. | won't fix in this cycle (maintainer decision, 2026-12-25): done in the launch cycle, TASK-011 |

### 1: re-posted chunks that are still on the phone count as unpaid (P2)
- **Trace.** Chunks 1–3 of a document are FRESH and on the phone, and the server forgets the document after 90 days. Chunk 3 is evicted, Play all reaches it, and the server returns 404. `queueAfterRepost` calls `repost`, and the new manifest marks all three `cached=false`, so they become `NOT_FETCHED` with their credits kept (`Repository.kt:85,111`). `costAfterRepost(null)` then stops with "~(1+2+3) credits", although only chunk 3 can spend. After the user accepts, chunks 1–2 play from the phone with no request, so `recordChunkResult` never runs for them. They stay `NOT_FETCHED`: they show "Cached locally" but still count in "~N to play" and in every later consent sheet.
- **Why only P2.** The overcount is the true worst case. The server has no audio for those chunks, so if the phone evicts one before it plays, playing it does spend. Excluding local chunks from consent would make it possible to spend without consent (hard rule 3). This is a judgement call, not an auto-fix.
- **Options.** (a) Accept it, and fix the PRD sentence and the About wording to say that a chunk the server forgot still asks, as a worst case, even while it is on the phone. (b) Show two numbers: "~N credits, ~M if the phone's copy is gone". (c) Pin chunks against eviction for the length of a consented Play all, then exclude them. That one is heavy.

### 2: unsynchronized refresh and remove (P2, fixed)
`_complete.value = completeHashes()` is a read-then-write over the cache without a lock. Interleaving: a loader closes chunk X and computes {X, Y}. The user removes Y, and that refresh sets {X}. The loader then sets {X, Y}. Fixed with `@Synchronized` on `refresh()` and `remove(hashes)`. No deadlock: `SimpleCache` never calls back into `LocalAudio` (no listeners), and its blocking `startReadWrite` waits on its own monitor.

## Auto-fixes applied (committed as FIX-002 in 2ad701b)
- `android/app/src/main/java/dev/ehsanfahad/readout/playback/LocalAudio.kt`: `@Synchronized` on `refresh()` and `remove(hashes)`, plus one KDoc sentence saying why (finding 2).
- `android/app/src/test/java/dev/ehsanfahad/readout/playback/ChunkSourceTest.kt`: new test `aChunkStoppedPartWayWhileStillGeneratingFinishesFromTheSameStreamWithoutCountingCreditsAgain`. A part-way fresh read, then a 200 miss with 0 credits from byte 0: the read returns the exact audio, `FRESH to 253` is unchanged, and the chunk is complete (finding 7a). The shared `StandaloneDatabaseProvider` is now closed in `tearDown` (finding 8).
- `android/app/src/test/java/dev/ehsanfahad/readout/data/CreditsTest.kt`: one assertion for `NOT_FETCHED` + local → "Cached locally · 50 cr · 300 ch" (finding 7b).
- `android/app/src/test/java/dev/ehsanfahad/readout/playback/LocalAudioTest.kt`: KDoc fix (finding 9); the database provider is closed in `tearDown` (finding 8).

## Resolution
All ten findings are closed (2026-12-25); verdict unchanged, PASS-WITH-FIXES, with every fix committed on the branch.
- **1** went further than option (a): the maintainer chose an app-only guard (FIX-008). Play all's consent, the card's estimate and the re-post cost skip `NOT_FETCHED` chunks that are on the phone, and the download step refuses, with no request, a skipped chunk that has left the phone by its turn (checked against the cache's files, not the in-memory set). Checked on the emulator with a staged re-post and the phone's files deleted mid-play: the refused chunk sent no request. The PRD sentence was corrected and the decision logged (FIX-007).
- **3–6** fixed as suggested (FIX-003 to FIX-006); 6 put `chunkUrl`/`chunkHash` beside the queue that builds the URLs.
- **5's related risk** (a part-way chunk stopped without an error, whose server generation then fails, continued from a new generation) stays accepted as rare.
- **10** is TASK-011 in the launch cycle; main's README is short of the phone cache only between the two merges.
- Found while fixing: the eviction test was timing-dependent (FIX-009, 1ce1873).

## Left for the maintainer (at review time)
- **1**: choose option (a), (b) or (c) above. Whichever you choose, correct prd.md:82.
- **3**: start `complete` empty and fill it off the main thread, for example `MutableStateFlow(emptySet())` in `LocalAudio`, with the container calling `scope.launch(Dispatchers.IO) { localAudio.refresh() }`. Creating `SimpleCache` itself also blocks briefly (it waits for its init thread to take the lock), so the container could create `LocalAudio` lazily too. The Library's resume check already refreshes on show.
- **4**: split the work in two. `refresh()` (called from `close`) only recomputes the set. A `sweepMissingFiles()` (or `refresh(checkFiles = true)`) runs from `checkLocalAudio()` on resume.
- **5**: in `ChunkOrSample.close`, drop only when the entry isn't whole, for example `if (failed && hash !in local.complete.value) local.remove(it) else local.refresh()`. This is still safe for failed generations, because a failed upstream read never stores a length, so it never counts as complete. A related accepted risk: a part-way chunk stopped without an error, whose server generation then fails after the disconnect, is continued from a new generation (a 200 miss with the leading bytes skipped), so two recordings are joined. It needs a stop with no `IOException` plus a later upstream failure, so it is rare. To guard it, drop the cached prefix when a ranged request gets a `miss`.
- **6**: add one `internal fun chunkHash(uri: Uri): String?` (null when the path isn't `/v1/chunks/…`) next to `LocalAudio`, and use it in `keyFactory`, `ChunkOrSample.open`, `ChunkSource.record` and `Measurements`.
- **10**: either move the README privacy lines into this cycle or merge this cycle and the launch cycle close together.
- **Untested on the JVM (accepted, checked on a device in TASK-010):** the view model's delete-then-remove wiring and `checkLocalAudio` on resume. Both are thin glue over tested parts.

## Focus areas checked (evidence)
1. **Credits.** A phone hit makes no request (`aChunkPlayedOnceReplays…`: `requestCount == 1` after three reads, `FRESH to 253`). A range continuation gets a hit, and `recordCached`'s `status != 'FRESH'` guard keeps the credits (`aChunkStoppedPartWay…`). A late joiner gets `X-Readout-Credits: 0` from the backend (`backend/app/chunks.py:284`), so `recordFresh` adds 0 (new test). Consent is only affected through finding 1.
2. **One `SimpleCache`.** It is created once, in the lazy `AppContainer`; the manifest has no `android:process`, so the service shares it. `SimpleCache` methods are `synchronized`. Remove-while-reading: the UI hides the menu for the current chunk, and delete stops the player first. A file deleted under an open file descriptor keeps reading on Linux. With the DB-backed index, touches don't rename files (`SimpleCache.touchSpan`, `fileIndex != null`), so the sweep can't mistake a touched span for a missing file.
3. **Source of truth.** `complete` is derived from `ContentMetadata` length plus `isCached(0, length)`. Nothing is stored in Room. Missing files are swept on resume (test `audioClearedFromDiskBehindTheAppsBack…`), and a restart rebuilds from the files present (test `theCompleteSetIsReadFromDisk…`).
4. **`ChunkOrSample`.**
   - Transfer listeners go to two distinct OkHttp instances: the cache's upstream and the sample's source.
   - `getUri` and `getResponseHeaders` delegate to the current source, and `close` always resets in `finally`.
   - Media3 closes after a failed `open`, so open failures drop the bytes (`aFailedLoadDoesNotSpoil…` covers reuse).
   - The flag is cleared only for `/v1/chunks/` paths. `OkHttpDataSource` skips `position` bytes on a 200 to a ranged request (`OkHttpDataSource.java:323`), which the late-join case relies on.
5. **`deleteFreeing`.** Correct in one `@Transaction` (hashes, then delete with cascade, then hashes still in use). Covered by `RepositoryTest`.
6. **FirstAudio.** Tagging per hash is correct; a hash with no response since the tap is PHONE. Measurements takes the hash from the media item URI the same way as the interceptor (finding 6 is about the duplication only).
7. **About copy.** Honest: it names private storage and says it isn't encrypted beyond the sandbox. It also covers eviction, removal, Clear cache and delete with shared chunks.
8. **Tests.** All go through public interfaces (the player-flagged `DataSpec`s through `dataSourceFactory()`, Room through the repository, a real `SimpleCache`). Gaps are listed in finding 7 (fixed) and above.

## Checks run
- `./gradlew testDebugUnitTest lintDebug spotlessCheck` (before the fixes): exit 0, 77 tests, 0 failures. 26 resource-leak warnings from unclosed SQLite in the cache tests.
- The same command after the fixes: exit 0, 78 tests, 0 failures, no leak warnings. Lint: 15 issues, all predating this cycle (dependency versions, target API, `SwitchIntDef` in an unchanged `when` in Measurements, `ObsoleteSdkInt`).
- `git grep -nE 'sk_[A-Za-z0-9]{20,}|xi-api-key' -- android`: one hit, the existing fake literal in `KeyVaultTest.kt`, not in this diff. No `.env`, secrets or `local.properties` in the diff.
- Read the Media3 1.11.1 sources (`SimpleCache`, `CacheDataSource`, `OkHttpDataSource`) and `backend/app/chunks.py` to check behaviour on locking, touches, skip-on-200 and joiner credits.
