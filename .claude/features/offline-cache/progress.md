## Progress log

## [2026-12-24 19:30] TASK-001: replay baseline on v1.0.1
- What changed: branch offline-cache/cache created; planning commit f75c52e (idea, PRD, kanban). Baseline measured on the Pixel 7 Pro with the published v1.0.1 against the hosted server.
- Setup: R2 had been emptied (2026-12-22), so nothing was cached on the server. With a 120-credit budget agreed, a one-chunk document was typed in with adb ("Readout keeps the audio of each chunk on the phone, so a replay starts without the network.", 91 characters, variant api) and played once: **36 credits spent** (ElevenLabs' reported cost, below the 91-credit estimate).
- Time to first audio (TTFA log), same chunk:
  - fresh (first play): 2,421 ms
  - server cache hit, five replays: 903, 902, 896, 805, 886 ms (median 896 ms)
- Every replay logged "first chunk hit": v1.0.1 downloads the chunk from the server on every play. Earlier cached readings for comparison: v1.0.0 919 / 1,183 ms; v1.0.1 (R8) 1,132–1,746 ms over five plays and 1,074 / 1,012 ms in the release feature. Today's are lower, on the same phone and network type, so the baseline for TASK-011 is this run's median, 896 ms.
- Files modified: progress.md only.
- Notes for next developer: the document stays in the Pixel's Library (label "fresh · 36 cr · 91 ch") and is cached on the server, so the after-measurement in TASK-011 can replay the same chunk for free.

## [2026-12-24 20:05] TASK-002: the local audio module
- What changed: new `LocalAudio` (playback package) owns the phone's chunk cache: one `SimpleCache` with LRU eviction, keyed by chunk hash through its `keyFactory`, exposing `complete` (hashes whose whole audio is on disk) as a StateFlow, `refresh()`, `remove(hash)` and `remove(hashes)`. The app container creates it once in `cacheDir/audio` with a 200 MB limit and a `StandaloneDatabaseProvider`.
- "Complete" means the cache knows the content length and holds every byte. A fresh chunk is streamed with no Content-Length; `CacheDataSource` stores the length only when the read reaches the end, so a chunk stopped part-way stays incomplete either way. A test covers both the known-length and the streamed case.
- Tests: `LocalAudioTest`, 6 Robolectric tests on a real SimpleCache in a temporary folder, reading through `CacheDataSource` with a byte-array upstream. Mutations 8 of 8 killed.
- Files modified: playback/LocalAudio.kt (new), ReadoutApp.kt, test playback/LocalAudioTest.kt (new), mutations/TASK-002.json.
- Notes for next developer: the player doesn't use the cache yet. TASK-003 wraps `ChunkSource`'s OkHttp factory in a `CacheDataSource.Factory` with `LocalAudio.cache` and `LocalAudio.keyFactory`, for chunk URLs only, and calls `refresh()` when a chunk's read ends. Creating `SimpleCache` reads its index from disk; it happens on the container's first use, small at this size.

## [2026-12-24 21:10] TASK-003: the player reads chunks from the phone first
- What changed: `ChunkSource.dataSourceFactory()` now returns `ChunkOrSample`, a small data source that sends chunk URLs through a `CacheDataSource` (the `LocalAudio` cache, keyed by hash) over the existing OkHttp source, and voice samples straight to OkHttp. A chunk on the phone makes no request; anything that reaches the server passes the same key and recording interceptors as before, so credits are still recorded once, on the first response for a chunk.
- After each chunk read the set of complete hashes is refreshed; if the open or a read threw, the chunk's cached bytes are removed instead, so a later generation is never joined onto a failed one.
- Partial chunks: a read stopped part-way keeps its bytes and finishes later with a Range request (the server answers a stored chunk as a hit and honours Range). A cancel that the player delivers as an interrupt counts as an error and drops the bytes; that only costs a re-download.
- Tests: 5 added to `ChunkSourceTest` (15 in all): replay without a request and with credits unchanged; part-way then finished by a range request; a download cut mid-body leaves nothing; a voice sample isn't kept; a failed load then a good one on the same data source is kept. The mock server streams fresh chunks chunked with no Content-Length, as the backend does. Mutations 8 of 8 killed (the last needed the same-source test).
- Files modified: playback/ChunkSource.kt, ReadoutApp.kt, test playback/ChunkSourceTest.kt, mutations/TASK-003.json.
- Notes for next developer: device proof is in TASK-010. Until TASK-008, a replay from the phone logs TTFA as a miss (no response was served), so ignore its tag on a device. The Library labels don't show the cache yet (TASK-004/005).

## [2026-12-24 21:40] TASK-004: chunk labels say where the audio is
- What changed: `statusLine(local)` replaces the `statusLine` property. Rows read "Cached locally · 102 cr · 266 ch", "Cached in server · 0 cr · 465 ch" or "Not fetched · ~437 cr" ("fresh" dropped: the credits show whether the chunk was paid for). The length suffix moved into the function from the Library screen.
- Tests: two new `CreditsTest` cases (the old wording had none). Mutations 6 of 6 killed.
- Files modified: data/Credits.kt, ui/LibraryScreen.kt, test data/CreditsTest.kt, mutations/TASK-004.json.
- Notes for next developer: the Library still passes `local = false`; TASK-005 collects `LocalAudio.complete` in the view model and passes `chunk.hash in complete`.

## [2026-12-24 22:30] FIX-001: fresh chunks weren't cached (found in TASK-005)
- What happened: on the emulator a played fresh chunk stayed "Cached in server" and `cache/audio` held no audio. ExoPlayer's progressive loader opens every request with `FLAG_DONT_CACHE_IF_LENGTH_UNKNOWN`, and `CacheDataSource` honours it by not caching responses without a length. Fresh chunks stream with no Content-Length, so none were kept; only server hits (which carry a length) would have been. TASK-003's tests opened plain `DataSpec`s and so never saw the flag.
- Fix: the tests now read with the player's flags (three went RED); `ChunkOrSample.open` clears that flag for chunk URLs, since a chunk always ends (the flag exists for endless live streams). Mutations 3 of 3 killed; TASK-003's spec re-anchored and still 8 of 8.
- Files modified: playback/ChunkSource.kt, test playback/ChunkSourceTest.kt, mutations/FIX-001.json, mutations/TASK-003.json.
- Lesson for later tests here: build `DataSpec`s the way the player does.

## [2026-12-24 22:35] TASK-005: live labels and Remove from phone
- What changed: the view model exposes `localChunks` (the cache's complete set) and `removeFromPhone(hash)`. Each chunk row's status line uses it, so rows update as soon as a download finishes or audio is removed. Long-pressing a "Cached locally" row (not the chunk in the player) opens a menu: "Remove from phone" / "Playing it again downloads it again."
- Emulator check (fake backend, debug build): fresh and shared chunks turned "Cached locally" live, including the other sample's row with the same paragraph; a replay sent no request; Remove from phone turned both shared rows to "Cached in server" and left the spent credits alone; no menu on the playing chunk or on rows not on the phone; tap still shows the spoken text.
- Files modified: ui/ReadoutViewModel.kt, ui/LibraryScreen.kt.
- Notes for next developer: rows without the menu treat a long press as a tap (Compose's default), as before. The emulator now has the debug build with a fake key and two samples.

## [2026-12-24 23:00] TASK-006: deleting a document frees its audio on the phone
- What changed: `LibraryDao.deleteFreeing(id)` deletes a document in one transaction and returns its hashes that no remaining chunk uses (the samples share paragraphs, so a hash can belong to several documents). `Repository.delete` returns that list, and the view model removes those hashes from `LocalAudio`, off the main thread.
- Tests: one `RepositoryTest` case with two documents sharing a hash, deleted in turn. Mutations 4 of 4 killed; two planned mutants were equivalent (no change in behaviour) and were replaced.
- Files modified: data/Db.kt, data/Repository.kt, ui/ReadoutViewModel.kt, test data/RepositoryTest.kt, mutations/TASK-006.json.
- Notes for next developer: the delete-then-remove wiring in the view model is untested on the JVM; TASK-010 checks it on a device (delete a sample sharing a paragraph with another, and the other's row stays "Cached locally").

## [2026-12-24 23:30] TASK-007: labels follow eviction and a cleared cache
- What changed: `LocalAudio.refresh()` now drops any key whose span files are gone before recomputing the set, and the Library calls it (off the main thread) every time it resumes. So after Android's "Clear cache", even with the app still running, returning to the Library shows "Cached in server". After a restart `SimpleCache` already rebuilds from the files present.
- Eviction needed no callback: the evictor only runs while a chunk is being written, and every chunk read ends with a refresh. A test proves the limit and the least-recently-played order.
- Playback was already safe with missing files: `SimpleCache` removes stale spans when a read finds a file gone, then downloads again.
- Tests: two `LocalAudioTest` cases (8 in all). Mutations 4 of 4 killed; TASK-002's spec re-anchored, still 8 of 8.
- Files modified: playback/LocalAudio.kt, ui/ReadoutViewModel.kt, ui/LibraryScreen.kt, test playback/LocalAudioTest.kt, mutations/TASK-007.json, mutations/TASK-002.json.
- Notes for next developer: TASK-010 checks Clear cache from Android's settings with the app in the background and after a force-stop, and eviction with a small limit in a scratch build (change `LOCAL_AUDIO_BYTES` locally, don't commit).

## [2026-12-24 23:59] TASK-008: time replays from the phone
- What changed: time to first audio now says where the first chunk came from: fresh, server or phone. `FirstAudio` notes each chunk response by hash since the tap, and when audio starts it looks up the chunk that started: no response means it was read from the phone. Home shows "fresh · server · phone" readings; the TTFA log says "first chunk phone".
- Why per hash: tagging by the first response after the tap (as before) would have called a phone replay "server" whenever the player fetched the next chunk before the first one started. Same fix makes the old fetched-ahead case exact rather than order-dependent.
- Settings: the phone reading is a new key; the server reading keeps the old `first_audio_cached_ms` key so an updated app keeps its last value.
- Tests: `FirstAudioTest` rewritten (7). Mutations 5 of 5 killed; one guard removed as redundant.
- Files modified: playback/FirstAudio.kt, playback/Measurements.kt, playback/ChunkSource.kt, playback/PlaybackService.kt, data/Settings.kt, ui/HomeScreen.kt, ui/ReadoutViewModel.kt, tests FirstAudioTest.kt and ChunkSourceTest.kt, mutations/TASK-008.json.
- Notes for next developer: the Home line and the log are checked on a device in TASK-010.

## [2026-12-25 10:35] TASK-009: About explains the phone cache
- What changed: the About screen's "Cache" section is now "Cache on the server", followed by a new "Cache on this phone" section: replays at once, even offline or after the server forgets; the three chunk labels; long-press "Remove from phone"; the 200 MB limit and which audio goes first; deleting a document (shared chunks stay); Android's "Clear cache"; the audio stays in Readout's private storage, not encrypted beyond that. Credits and Sample documents use the new wording.
- Checked on the emulator at font scale 1.5; "200 MB" now uses a non-breaking space so it doesn't split.
- Files modified: ui/AboutScreen.kt.
- Notes for next developer: the READMEs' privacy and cache text is updated in TASK-011 (launch cycle).

## [2026-12-25 13:20] TASK-010: device run of the cache cycle
- Budget 300 credits, **95 spent**: one fresh chunk ("Three habits…", shared by samples 2 and 3, estimate 237).
- Builds: the Pixel got a local release build 1.0.2 signed with the prod key (certificate matching the pin) over v1.0.1, so the key and Library stayed; the Poco and HONOR got the same build over 1.0.1. Offline on the Pixel used Android's per-app network block (`cmd connectivity set-chain3-enabled true` + `set-package-networking-enabled false dev.ehsanfahad.readout`), since airplane mode would cut wireless adb; Home showed "Can't reach the Readout server." while it was on. Both settings restored afterwards.
- **Pixel 7 Pro, hosted server** (time to first audio, TTFA log):
  - TASK-001's chunk, first play after the update: 1,953 ms, server; then five replays from the phone: 790, 590, 536, 545, 617 ms (median 590 ms, against the server baseline median of 896 ms in TASK-001); offline replay 576 ms. Most of the remaining time is the player starting, not the network.
  - Labels changed live. The shared chunk turned "Cached locally" in both samples; deleting sample 3 kept sample 2's shared row local; Remove from phone turned it to "Cached in server", and the replay came from the server (1,411 ms) and turned it local again, credits unchanged at 95.
  - Android's Clear cache (done by the maintainer with the app in the background): back in the Library the row read "Cached in server"; still so after a force-stop and relaunch.
  - Screen-off playback continued (media session PLAYING, phone dozing); headphone pause/play worked twice; resume after a force-stop picked up at 3.2 s after pausing at 2.8 s.
- **Poco X3**: shared chunk from the server 1,624 ms, then from the phone 335 ms; label "Cached locally". No offline check (Android 12 has no per-app block; proven on the Pixel).
- **HONOR Pad X9**: data kept, new labels correct in landscape. Playback skipped by the maintainer: the install is on variant "rules" with a fake key, so its chunks would need real credits.
- **Emulator, fake backend**, scratch debug build with a 40 KB limit (not committed): three 16.7 KB chunks played in turn; the third evicted the first, whose row turned "Cached in server" at once.
- Not checked: the notification's own buttons (same media session as the headphone buttons), and the expired path for a chunk not on the phone (unchanged code; can't be staged against the hosted server).
- Device state now: Pixel, Poco and HONOR run 1.0.2 (prod key); the emulator runs the debug build with a fake key.

## [2026-12-26 01:20] TASK-011: replay times from the phone, and the READMEs
- Build: branch offline-cache/launch from main (11668db); a local release build of main as 1.0.3 (prod key, certificate matching the pin) installed over 1.0.2 on the Pixel 7 Pro, key and Library kept. No credits spent (TASK-001's chunk, already on the phone).
- Time to first audio, the same 91-character chunk, from the phone: 476, 241, 234, 229, 256 ms (median 241 ms); with Readout's network blocked (per-app block, restored after): 234 ms. Baseline from the server's cache on v1.0.1 (TASK-001): median 896 ms. The 1.0.2 test build in TASK-010 measured 536-790 ms; the likely difference is FIX-004 (the per-read file sweep), not measured separately.
- README.md: "Cached on the phone too" under How it works; the phone replay numbers under Measured; a privacy bullet for played audio on the phone; "Cache audio on the phone" removed from What I'd do next, and a "cached audio only" server request added there. android/README.md: the labels and the phone cache under What it does, the three-way time-to-first-audio, a "Replays from the phone" table, LocalAudio in the file map, two known limitations (a stale "Cached in server", a chunk refused mid-play).
- Files modified: README.md, android/README.md, progress.md.

## [2026-12-26 01:45] FIX-010: a Pause button always pauses (found by the maintainer)
- The bug (in every release so far): the document's Pause while a single chunk played, or a chunk's Pause during Play all, called play with the other kind of queue; the player only toggles for the same queue, so it started again from the chunk's beginning.
- Fix: in the Library, the document's button pauses when that document is playing, and a chunk's button pauses when that chunk is playing. Other taps are unchanged.
- Pixel, local release build 1.0.4, sample 2 (all three chunks on the phone, no credits): both cross cases paused at the current position (6.3 s and 15.2 s) and stayed paused.
- Plan change (maintainer, 2026-12-26): v1.1.0 includes this fix, so REVIEW-002 and the merge come before the tag; TASK-012 and TASK-013 moved to a new "release" cycle with REVIEW-003, for a small records PR after the release.
- Files modified: ui/LibraryScreen.kt, kanban.json, progress.md.

## [2026-12-26 02:20] Found by the maintainer: a chunk generated without consent (FIX-013, FIX-014)
- Test: a ten-chunk document all on the phone; chunk 5 played alone; chunks 6-10 removed from the phone (so "Cached in server"); chunk 7's audio (not its spec) deleted from R2 by hand. Play all from chunk 5: chunk 7 was generated with the maintainer's key, **95 credits**, without a consent sheet.
- Cause (in every release so far): the app only asks for a chunk; the server generates whenever a spec exists without audio. The R2 rules (specs 88 days, audio 90) keep that state from arising on its own, but a hand deletion or a failed audio write after ElevenLabs was paid would still charge without consent.
- Decision (maintainer, 2026-12-26): a server-side guard in this release. The app marks every chunk request "cached only" unless the play's consent covered it; the server answers such a request 404 instead of generating; the app's existing 404 → re-post → cost path then stops playback with the cost. Backend first (FIX-013, deployed before the v1.1.0 tag), then the app (FIX-014). Older apps send no header and are unaffected.

## [2026-12-27 12:50] TASK-012: v1.1.0 released
- Launch cycle merged as PR 25 (main 1a1bbe5); the backend deploy run on that commit succeeded. A live check against the hosted server: a new one-line document posted (free), then its chunk asked for with X-Readout-Cached-Only: 1 and no key: 404 "Not cached: generating it needs the listener's consent.", nothing generated.
- The maintainer tagged v1.1.0 on main (1a1bbe5) after its android, backend and deploy runs passed; release.yml run 52070245906 succeeded.
- The Release: latest, not a pre-release; readout-1.1.0.apk (3.3 MB) with a matching .sha256, readout-1.1.0-mapping.txt.gz (intact); certificate SHA-256 8324bce7…ceb6 (the pinned prod key); version 1.1.0 / 10100.

## [2026-12-27 12:55] TASK-013: v1.1.0 installed from the Releases page
- The maintainer downloaded readout-1.1.0.apk from the Releases page on the Pixel 7 Pro and installed it over the 1.0.5 test build (same prod key): version 1.1.0 / 10100, key and Library kept, labels shown.
- TASK-001's chunk read "Cached in server" (no longer on the phone after the maintainer's own testing); played once from the server (1,420 ms, tagged server), it turned "Cached locally"; replayed with Readout's network blocked: 313 ms, tagged phone. Per-app network block restored.
