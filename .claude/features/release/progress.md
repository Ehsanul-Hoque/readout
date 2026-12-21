## Progress log

## [2026-12-21 16:10] TASK-001: signing with the author's keys
- What changed: the stashed signing setup landed with its three fixes. `build.gradle.kts` now has one rule for where keys come from: environment variables (`READOUT_KEYSTORE_PATH`, `READOUT_KEYSTORE_PASSWORD`, `READOUT_KEY_ALIAS`, `READOUT_KEY_PASSWORD`) for CI, else the prod set in `local.properties`, else the dev set; debug builds use the dev set when present. A half-set key fails the build naming the missing settings, never their values.
- New prod key: the first prod certificate's subject included a city and country. A signed APK carries its certificate, and a later release can't change key without breaking upgrades, so the author made a new prod keystore with only their name as the subject before anything was published. Release certificate SHA-256 (public, CI will print it): 8324bce7c0766a0bb5ee83dba9d9ff8f9ffd90be3046141fbc220b45727cceb6.
- Devices: the old debug app was uninstalled on all three devices (new debug key); the new debug build is on the Pixel. The release build was checked on the emulator (installs, launches, loads voices from the hosted server).
- Files modified: android/app/build.gradle.kts.
- Notes for next developer: TASK-003's workflow must set the four `READOUT_*` variables from secrets and print only the certificate SHA-256, not the subject. Switching a device between debug and release builds needs an uninstall (different keys).

## [2026-12-21 16:40] TASK-002: version from the tag
- What changed: `-Preadout.version=X.Y.Z[-suffix]` sets versionName to that string and versionCode to X·10000 + Y·100 + Z; local builds without it stay 0.1.0 / 1. A malformed value fails the build at configuration.
- Checked with aapt2: 1.2.3 → 10203, 1.0.0-rc.1 → 10000 (name keeps the suffix), none → 1 / 0.1.0; 1.2, 1.100.0, v1.0.0 and 1.0.0+x fail.
- Files modified: android/app/build.gradle.kts.
- Notes for next developer: release.yml must strip the tag's leading "v" (v1.0.0 → 1.0.0). An rc and its final release share a versionCode, which Android accepts as an update.

## [2026-12-21 17:10] TASK-003: release.yml
- What changed: a tag-triggered workflow. Job build (read-only): Android checks, keystore decoded from a secret into the runner's temporary folder, release build with the tag's version, signature and version check, APK and .sha256 uploaded as an artifact. Job publish (the only one allowed to write): creates the GitHub Release with both files, generated notes plus the checksum, and pre-release for suffixed tags.
- Secrets it expects (TASK-004 adds them): READOUT_KEYSTORE_BASE64, READOUT_KEYSTORE_PASSWORD, READOUT_KEY_ALIAS, READOUT_KEY_PASSWORD.
- Local proof: actionlint; the check step run against a local 1.0.0-rc.1 release build passes, a wrong version fails. A first version of the check failed on a correct APK: `aapt2 … | head -1` ends aapt2 early, which pipefail treats as failure.
- Files modified: .github/workflows/release.yml.
- Notes for next developer: only the v1.0.0-rc.1 run (TASK-005) proves the runner has build-tools with apksigner/aapt2 and that the secrets decode.

## [2026-12-21 17:30] TASK-004: signing secrets on GitHub
- What changed: the author added the four release secrets for the prod key (READOUT_KEYSTORE_BASE64, READOUT_KEYSTORE_PASSWORD, READOUT_KEY_ALIAS, READOUT_KEY_PASSWORD) with `gh secret set`, values from the keystore file and gh's hidden prompt; `gh secret list` confirms the names.
- Notes for next developer: whether they decode and sign correctly is proven only by the v1.0.0-rc.1 run (TASK-005): its log must print the digest 8324bce7…ceb6. The author keeps a backup of the prod keystore and passwords outside the repository.

## [2026-12-21 19:40] TASK-005: v1.0.0-rc.1 trial
- Release path: tag v1.0.0-rc.1 → release.yml run 50802715692 passed; pre-release with readout-1.0.0-rc.1.apk and .sha256. Downloaded copy: checksum matches, certificate SHA-256 8324bce7c0766a0bb5ee83dba9d9ff8f9ffd90be3046141fbc220b45727cceb6 (prod), versionName 1.0.0-rc.1, versionCode 10000. The log printed the same digest and no other certificate field.
- Log readability: the key alias secret's value is "readout", so GitHub masked every "readout" in the log (46 lines, e.g. the repository name). The alias isn't secret; it is now a repository variable (FIX-001).
- Real-API check (budget 400 credits, agreed 2026-12-21): the rc on the Pixel 7 Pro against the hosted server, variant api. Sample 1 generated (3 new chunks); chunk 2 (266 characters) played fresh: 106 credits charged (below one per character on the account's plan). Nothing else spent.
- Time to first audio, release build, hosted server: fresh 2,613 ms; cached 1,074 / 1,012 ms; cached after 21 minutes idle 7,863 ms (cold start). Close to hosting's debug-build numbers (2,808 / 959 / 7,680 ms).
- Pitfall: tapping a paused chunk resumes it from the phone's buffer, which neither makes a request nor records a reading; stop the player first.
- Notes for next developer: the Pixel now has the rc (prod key) with sample 1 in its Library; going back to a debug build needs an uninstall. The rc release and tag are deleted next, so the Releases page will show only v1.0.0.

## [2026-12-21 21:00] REVIEW-001: signing cycle review
- Verdict PASS-WITH-FIXES (no P0/P1). Fixed: the build job ran without pipefail (a job's defaults.run replaces the workflow's; FIX-002), the encoded keystore was in Gradle's environment (FIX-003), the check didn't pin the production certificate (FIX-004: RELEASE_CERT_SHA256), and the signing helper's name (FIX-005). The PRD now says the alias is a repository variable. Not done: pinning actions by commit SHA or a tag ruleset (consistent with the other workflows; only the maintainer can push tags).
- FIX-004 tested locally: the check step passes a prod-signed APK and fails a dev-signed one.
- Notes for next developer: FIX-001 to FIX-004 are proven on GitHub only by the v1.0.0 run in the launch cycle; check that run's step shells show -o pipefail and its log prints the pinned digest.

## [2026-12-21 21:30] TASK-006: MIT license
- What changed: LICENSE in the repository root, standard MIT text, copyright 2026 Ehsanul Hoque. GitHub will show it in the repository sidebar once merged.
- Files modified: LICENSE.

## [2026-12-21 21:50] TASK-007: demo GIF
- What changed: docs/media/readout-demo.gif (14.7 s, 2.6 MB, 360 px): Home → Load sample 1 → Generate → Library with one cached and two uncached chunks → consent sheet → Play all with the mini player → speed 1.25×. Debug build against the local fake backend, so no credits; a GIF has no sound, so the fake one-second clips don't show.
- How: adb screenrecord, then ffmpeg (cut pauses, append a still of the final screen, crop the status bar, 12 fps palette GIF). The shared paragraph was cached beforehand with curl under both variants, so the app recorded no time-to-first-audio reading that would show fake numbers on Home.
- Pitfalls: SystemUI demo mode on this Android version kept notification icons, so crop the status bar; reading the screen with uiautomator between taps adds ~2 s pauses, so precompute tap positions; tapping menu items by text failed, by position worked.
- Files modified: docs/media/readout-demo.gif.

## [2026-12-21 22:20] TASK-008: top-level README
- What changed: README.md with the demo GIF, try-it steps, a Mermaid architecture diagram and the main decisions, the measured time to first audio (release build v1.0.0-rc.1: 2.6 s fresh, 1.0 s cached, 7.9 s with a cold server), privacy, local runs and links.
- Found while checking: the design doc defines listen-through at ≥90%, but the app logs a chunk heard to its end without a seek; the README follows the code.
- Files modified: README.md.
- Notes for next developer: the latest-release link 404s until v1.0.0 exists. GitHub renders the Mermaid block; check it in the draft PR.

## [2026-12-21 22:40] TASK-009: README link on About
- What changed: About's More detail lists "Readout README" first (the repository's README on main), then the Android and backend READMEs.
- Device check on the Pixel 7 Pro, Poco X3 and HONOR Pad X9 (landscape): the links show in order and the README link opens Chrome; light and dark checked on the Pixel.
- Pitfalls: `./gradlew installDebug` installs on every connected device, and MIUI asks before each install; my tap helper's zsh-only splitting broke under bash (fixed); the tablet in landscape needs swapped coordinates.
- Files modified: android/app/src/main/java/dev/ehsanfahad/readout/ui/AboutScreen.kt.
- Notes for next developer: the link 404s until README.md is on main (this cycle's merge).

## [2026-12-21 23:10] REVIEW-002: readme cycle review
- Verdict PASS-WITH-FIXES, five P3s. Fixed: GIF alt text, cached chunks shared per voice and variant, chunk size as an aim (FIX-006, the reviewer's edits plus a rewrap); the diagram arrow to ElevenLabs also covers the credit check (FIX-007). Not changed: the private design doc's 90% listen-through definition (the README follows the code).
- Maintainer findings before the close: FIX-008 centres the GIF (GitHub strips the CSS that would clear a float, so a heading underline crossed it); FIX-009 drops "(draft)" from the backend README's Privacy heading, a leftover from before hosting settled retention.

## [2026-12-21 23:40] TASK-010: v1.0.0 released
- Tag v1.0.0 on main (6e7236a) → release.yml run 50854524743 passed. The GitHub Release v1.0.0 is the latest, not a pre-release, with readout-1.0.0.apk and readout-1.0.0.apk.sha256; the downloaded APK matches its checksum, is signed with the production certificate (8324bce7…ceb6) and is version 1.0.0 / 10000.
- The run proves the signing cycle's workflow fixes on GitHub: the alias variable (the log now shows the repository name; only the passwords, keystore and GitHub tokens are masked), pipefail in every step, the keystore written in its own step, and the pinned certificate check.

## [2026-12-21 23:55] TASK-011: installed from the Release like a reviewer
- The author installed readout-1.0.0.apk on the Pixel 7 Pro from the Releases page in the phone's browser (package installer; 1.0.0 / 10000; production signature) and typed their key.
- Following the README: Load sample 1 → Generate → Library "Sample 1 · …", variant rules. The rc's cached audio was under "api", so nothing was cached for this install; with the author's approval one chunk was played: 106 credits (estimate ~266), first audio 2,611 ms; a cached replay 919 ms, free. Total spent in the release feature: 212 credits.
- Notes for next developer: a reviewer's install may draw either variant, so "cached" samples depend on what others played with the same voice and variant, as the About screen and README say.

## [2026-12-22 00:10] REVIEW-003: closing review
- Verdict PASS, one P3 (the signing report still called FIX-001 to FIX-004 unproven; one sentence added). The reviewer re-verified the published v1.0.0 Release, the records and all 23 user stories. The release feature is complete; qa.md is written next by /feature release.
