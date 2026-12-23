## Progress log

## [2026-12-22 09:00] TASK-001: v1.0.0 baseline
- APK: 14.1 MB file; 35.3 MB DEX uncompressed (≈95% of the contents), ≈1.6 MB resources, 0.1 MB native libraries.
- Installed on the Pixel 7 Pro (Settings → Apps → Readout → Storage): app size 50.21 MB (the APK plus the runtime's uncompressed, verified copy of the DEX and compiled code), user data 205 kB, cache 1.59 MB.
- Time to first audio against the hosted server: cached 1,183 ms today (919 ms yesterday); fresh 2,611 ms from the release feature's install check.
- Notes for next developer: measure the shrunk build the same way, on the same phone: Settings' "App size" (dumpsys diskstats had no entry for a fresh install, and the oat folder needs root).

## [2026-12-22 09:30] TASK-002: R8 on for release builds
- What changed: release builds shrink, optimise and obfuscate with R8 and drop unused resources; app/proguard-rules.pro exists with no rules yet (the libraries' own rules were enough to build).
- Result (local release build, 1.0.1): APK 14.08 MB → 3.32 MB; DEX 35.3 MB → 4.47 MB; resources 1.6 MB → 1.15 MB. Signed with the prod key.
- Files modified: android/app/build.gradle.kts, android/app/proguard-rules.pro (new).
- Notes for next developer: R8 produced mapping.txt of 56.8 MB in app/build/outputs/mapping/release/; consider compressing it in release.yml (TASK-004). A build that passes R8 can still fail at runtime: TASK-005's device check is the real test.

## [2026-12-22 09:50] TASK-003: release build in CI
- What changed: android.yml builds the release variant after the debug one, so an R8 error fails a pull request rather than a release tag. Unsigned in CI (no secrets).
- Files modified: .github/workflows/android.yml.
- Notes for next developer: proven by the draft PR's android run; watch how much time it adds.

## [2026-12-22 10:10] TASK-004: mapping file on each release
- What changed: release.yml publishes readout-<version>-mapping.txt.gz (R8's 56.8 MB mapping gzipped to 4.2 MB) with every release, and fails if R8 wrote none. To retrace a crash: zcat readout-<version>-mapping.txt.gz > mapping.txt, then retrace with it.
- Files modified: .github/workflows/release.yml, .claude/features/minify/prd.md (Update Log).
- Notes for next developer: proven on GitHub by the v1.0.1 run.

## [2026-12-22 14:50] TASK-005: the shrunk build on devices
- Release build 1.0.1 (R8) installed over v1.0.0 on the Pixel 7 Pro, data and key kept. Checked against the hosted server: key check, voices, Library, cached play (1,605 ms), media session and notification with the speed action, speed 1.25×, spoken text, voice sample, consent sheet, a fresh chunk (122 credits, 2,391 ms), Load sample + Generate + delete, resume after force-stop, About links, Bluetooth pause/play and disconnect (becoming noisy → pause), screen-off playback.
- Emulator: wrong-key error text, server unreachable with Retry by the Voice field.
- Not checked: the expired-chunk re-post (no way to stage a 404 on the hosted server from a release build); same network and database code as Generate.
- Result: no crash anywhere, so no keep rules: the libraries' consumer rules cover the app.
- Credits: 242 of the agreed 400 (122 + 120; the second chunk was fetched ahead by the player after the Play all consent).

## [2026-12-22 15:00] TASK-006: quick checks on the Poco and the HONOR Pad
- Shrunk release build on the Poco X3 (Android 12, MIUI) and the HONOR Pad X9 (landscape): installs, voices load, Generate works, a cached chunk plays (1,657 / 1,433 ms) and keeps playing with the screen off; no crash; no credits.
- Both had the debug build, which was uninstalled first (different signing key); a fake key was enough for these checks.

## [2026-12-22 15:20] TASK-007: sizes after R8
- Pixel 7 Pro: installed app size 50.21 MB → 7.97 MB (−84%); APK 14.08 → 3.32 MB (−76%); DEX 35.3 → 4.47 MB (−87%). Cached first audio 1.1–1.7 s, the same range as before (network-bound).
- Files modified: README.md (Size under Measured), android/README.md (Size table; the CI command line).

## [2026-12-22 16:00] REVIEW-001: shrink cycle review
- Verdict PASS-WITH-FIXES. Fixed: mapping file "from v1.0.1 on" (FIX-001), honest cached-timing comparison (FIX-002, and TASK-007's record), the one unchecked path named (FIX-003), release.yml step/artifact names (FIX-004, proven by the v1.0.1 run), the dead config() call removed (FIX-005).

## [2026-12-22 16:05] TASK-008: v1.0.1 released
- Tag v1.0.1 on main (70c99a9) → release.yml run 51025543099 passed. Release v1.0.1 (latest): readout-1.0.1.apk (3.32 MB), .sha256, readout-1.0.1-mapping.txt.gz (4.2 MB). Checksum OK, production certificate, version 1.0.1 / 10001; the mapping file unpacks to R8's output. Proves TASK-004 and FIX-004 on GitHub.

## [2026-12-22 16:20] TASK-009: updating v1.0.0 to v1.0.1
- The published v1.0.0 on the Pixel 7 Pro, with the author's key and a sample document, was updated to v1.0.1 from the Releases page in the browser (Android kept the first-install time, so a real update). The key, the Library and cached playback all survived; no crash; no credits spent.

## [2026-12-22 16:40] REVIEW-002: closing review
- Verdict PASS, two P3 notes (a progress timestamp, now fixed; qa.md, written next by /feature minify). The minify feature is complete: v1.0.1 ships R8-shrunk (3.3 MB APK, 8.0 MB installed) with its mapping file.

## [2026-12-22 18:00] Note: the expired-chunk path on v1.0.1
- After the merge the author emptied the R2 cache (specs and audio). On the Pixel with v1.0.1, playing a chunk the Library still showed as cached got a 404, the app re-posted the document, and it stopped with "Expired on the server. Play again to generate it (~266 credits)." That is the one path TASK-005 couldn't stage, now confirmed on the R8 build. No credits spent.
