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
