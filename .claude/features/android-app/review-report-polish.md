# polish — Review Report
2026-12-19 · Base ref `88be4ce` (main after the playback merge) · `git diff 88be4ce...HEAD` on `android-app/polish` (12 commits, f0aba56..23bb124: 45 files, +1182/-111; app code is `PlaybackService.kt`, `PlayerConnection.kt`, `ChunkSource.kt`, `Measurements.kt`, `Queue.kt`, the new `Speeds.kt`, `Api.kt`, `HomeScreen.kt`, `LibraryScreen.kt`, `ReadoutViewModel.kt`, `Theme.kt`, the manifest, the icon and speed drawables, and 3 test files; backend is `voices.py`, `test_api_basics.py` and the README contract row), plus the working tree (kanban.json and progress.md notes only).

## Verdict: PASS-WITH-FIXES

No P0 or P1. The hard rules hold:
- **Key.** The key never reaches a sample host: `keyInterceptor` (unchanged, FIX-020) adds it only for the server's scheme, host and port. All preview URLs are `https://storage.googleapis.com/…` or `https://api.us.elevenlabs.io/…`, so none of them matches the server origin.
- **Recording.** `ChunkSource.record` passes every non-`/v1/chunks/` request straight through, with no Library write and no `onServed`. `aRequestThatIsNoChunkIsNeitherRecordedNorTimed` covers this.
- **Samples are not chunks.** `ChunkRef.of("sample:…")` is null, so resume saving, the 404 re-create (`onPlayerError` returns early) and the listen-through log all skip samples.
- **Credit rules.** `Db.kt`, `Repository.kt` and `Credits.kt` are not in the diff, so `recordFresh` and `recordCached` are unchanged.
- **Speed.** Speed stays on the phone. The notification's `SPEED` session command goes only to Readout's own controllers. Other apps still get `DEFAULT_PLAYER_COMMANDS` minus `SET_MEDIA_ITEM` and `CHANGE_MEDIA_ITEMS`, and Media3 rejects a custom command that a controller was not granted.
- **Android README.** The file map lists the 19 Kotlin files and the README's test count (53) matches the build's results. The measurements match progress.md TASK-025 (3,410 / 2,781 ms fresh, 650–977 ms cached, 475 credits per phone, 950 in all, first byte 1,998 ms). The trust copy matches the code.

One P2 remains, a corner case in the time-to-first-audio reading. Its fix is a two-line suggested patch below. The only auto-fix is to the local design doc.

## Resolution
All four findings are resolved (maintainer decision, 2026-12-19: take every recommendation).
- **#1** fixed as FIX-025 in `b8a0c57`, with the suggested patch: `Measurements` cancels the clock when audio starts on an item that is not a chunk, and `PlayerConnection.play` calls `onLoad()` for every loading tap again. Device check on the Pixel 7 Pro, through a proxy that held chunk responses for 6 s: chunk, then the sample within about 2 s. A control build of the old code logged `TTFA 3714 ms, first chunk miss, variant null`. The fixed build logged nothing, twice. A chunk on its own still logged its reading.
- **#2** fixed by the reviewer in the gitignored design doc; no commit.
- **#3, #4** fixed as FIX-026 in `d80ec19` (comments only), with the suggested wording adjusted: the `nowPlaying` doc names the Library, its mini player and Home's sample button; the `ChunkSource` doc also says the key goes to the Readout server only.
- After the fixes: `./gradlew testDebugUnitTest spotlessCheck assembleDebug` passes (53 tests).
- Maintainer checks after the review (not reviewer findings): a failed load never leaves the spinner running (an HTTP error is final; a network failure shows the banner during Media3's retries, ~16 s, then stops; kept as is, maintainer decision 2026-12-19). Pause does not cancel a load, which finishes into the player's buffer and is still recorded. The card's Play all/Pause button had no loading sign with the chunk list hidden: fixed as FIX-027 in `dbad65c`, device-checked.

## Findings
| # | Severity | Category | Location (file:line) | Finding | Fix status |
|---|----------|----------|----------------------|---------|------------|
| 1 | P2 | C measurement | `playback/Measurements.kt:25-32`, `playback/PlayerConnection.kt:82` | If a chunk is tapped and a voice sample starts before that chunk's audio does, the sample's first audio is saved as the chunk's time to first audio. The reading runs from the chunk tap to the sample's sound, with the chunk's hit or miss tag (usually none yet, so "fresh") and a null variant. Home then shows that number. | fixed as FIX-025 in b8a0c57 |
| 2 | P3 | B contract docs | `docs/plans/2026-12-13-readout-v1-design.md:78` | The design doc's `GET /v1/voices` row still said "Brian, Eric, Daniel, George … id + name + description". The doc is gitignored (local), so the cycle's update to `backend/README.md` was the only one. | fixed by the reviewer in the local design doc (gitignored, so no commit) |
| 3 | P3 | G names | `ui/ReadoutViewModel.kt:97` | `refresh()`'s doc says "Retry after a failure". It is now also the key's **Refresh** button, run on purpose to re-read credits. | fixed as FIX-026 in d80ec19 |
| 4 | P3 | G names | `playback/PlayerConnection.kt:13`, `ui/ReadoutViewModel.kt:161`, `playback/ChunkSource.kt:29,59` | These docs still describe only chunks, although each now also covers a voice sample: "What the player holds: the chunk…", "The chunk in the player… for the Library and its mini player" (Home's sample button reads it too), "How the player downloads chunk audio" and "Opens chunk URLs" (the same client loads samples). | fixed as FIX-026 in d80ec19 |

### 1 (P2): a voice sample can be timed as a chunk's first audio
**Evidence.** `PlayerConnection.play` skips `onLoad()` for a sample queue (line 82), but nothing cancels a clock that is already running. `FirstAudio.cancel()` runs only when `playWhenReady` turns false (`Measurements.kt` `onPlayWhenReadyChanged`) or when the service stops on a failure. `setMediaItems` + `prepare` + `play` keeps `playWhenReady` true. The sequence:
1. Play a chunk that is not cached (a miss takes about 3 s; the spinner this cycle added shows during that time).
2. Go to Home and tap the voice sample before the chunk's audio starts.

`onAudioPositionAdvancing` then calls `firstAudio.audioStarted()`, which returns a reading. `firstCache` is null unless the chunk's headers already arrived, because samples never call `served`. The reading is saved through `settings.saveFirstAudio` and logged as `TTFA … first chunk miss, variant null`. The brief requires that "samples must not be timed as first audio". This path still times one, though it needs a tap within a few seconds.

**Suggested patch.** Have the measurement decide, in one place (`Measurements.kt`):
```kotlin
override fun onAudioPositionAdvancing(eventTime: AnalyticsListener.EventTime, playoutStartSystemTimeMs: Long) {
    // A voice sample is no chunk: it ends any pending reading instead of taking it.
    if (ChunkRef.of(currentMediaItem?.mediaId) == null) return firstAudio.cancel()
    val reading = firstAudio.audioStarted() ?: return
    ...
```
With this guard in place, the `ChunkRef.of(...) != null` check in `PlayerConnection.play` could go back to a plain `onLoad()`. That way one rule lives in one place, though you might prefer to keep both. Check it on a device (miss, then sample, then Home shows no new reading). There is no unit test, since `Measurements` is ExoPlayer wiring.

### 3 and 4 (P3): suggested wording
- `ReadoutViewModel.kt:97`: `/** Reloads the voices and checks the stored key again: Retry after a failure, and the key's Refresh (credits change as audio is generated). */`
- `PlayerConnection.kt:13`: `/** What the player holds: its media id, the chunk (null for a voice sample), and the lines the notification shows. */`
- `ReadoutViewModel.kt:161`: `/** What is in the player and whether it is playing: for the Library's mini player and Home's sample button. */`
- `ChunkSource.kt:29`: `How the player downloads audio: … A chunk response's success records …` and `:59` `/** Opens audio URLs (chunks and voice samples) through [client]: … */`

## Auto-fixes applied (local design doc, gitignored; nothing to commit)
- `docs/plans/2026-12-13-readout-v1-design.md:78` (gitignored, so it will not show in `git status`): the `GET /v1/voices` row now lists the eight narrators, a woman after each man, and `preview_url`, with an "Amended 2026-12-18" note. It now agrees with `backend/app/voices.py`, `backend/README.md` and the PRD update log.

## Left for the maintainer
- Finding 1: the two-line guard above, plus a device check.
- Findings 3 and 4: doc wording (renames and rewording are your call).
- Not a finding, recorded for context: lint's `ObsoleteSdkInt` on `mipmap-anydpi-v26` stays as documented in TASK-023. I re-checked the reasoning, not the build: AGP fails to link `mipmap/ic_launcher` from `mipmap-anydpi`. I tried the rename and reverted it before building, so nothing changed.

## Checks run
- `cd android && ./gradlew testDebugUnitTest lint` (JDK 17): passed. There are 53 test cases in the result XMLs, matching the README. Lint reported warnings only: version bumps, `OldTargetApi`, `SwitchIntDef` in `Measurements.kt:53` (from an earlier cycle) and the known `ObsoleteSdkInt`.
- `./gradlew spotlessCheck`: passed.
- `cd backend && uv run ruff check && uv run pytest`: "All checks passed!", 265 passed.
- `git grep -nE 'sk_[A-Za-z0-9]{20,}|xi-api-key'`: matches only docs, kanban and mutation specs from earlier cycles, plus this agent's own file. No new key literal, and no `.env` in the diff.
- Preview URLs: decoded the `api.us.elevenlabs.io` `payload` (`{"voice_source":"premade","filename":…,"timestamp":1797609600000000}`), which is unsigned. This matches progress.md's note that the timestamp is not an expiry. No request was made to any ElevenLabs host.
- `backend/.env` was not read. No real or paid API was called. Nothing was committed.
