# minify — PRD

Source: `idea.md` in this folder; a follow-up to the release feature, whose PRD left R8 off for v1.0.0. Decisions made in the PRD interview on 2026-12-22 are recorded here.

## Problem Statement

Readout v1.0.0 is a 14.1 MB download and takes about 50 MB on a phone, for an app with two screens and an About page. Almost all of that is code the app never runs: the release build ships every class of Compose, Material 3, Media3, Kotlin, Retrofit, OkHttp, kotlinx.serialization and Room, 35.3 MB of DEX, and Android stores a second, uncompressed copy of it beside the APK. An Android reviewer who opens the APK or the build file sees a release build without R8, which reads as unfinished release work.

Turning R8 on is easy; doing it safely is the work. A missing keep rule doesn't fail the build: it fails at runtime, on the one screen or playback path that touches the stripped class. And once names are obfuscated, a crash report from a published APK is unreadable without the mapping file for that build.

## Solution

The release build shrinks, optimises and obfuscates its code with R8 and drops unused resources. The libraries' own consumer rules cover most of the app; project rules are added only where a release build proves them missing, each with a comment. Pull requests build the release variant in CI, so an R8 build failure shows up before a tag. Every screen and playback path is checked on the release build on a Pixel, with a quick check on the Poco and the tablet. Sizes are measured before and after on the same phone and written into the READMEs.

`v1.0.1` ships through the existing `release.yml`, which now also publishes the R8 mapping file next to the APK, so any crash trace from that release can be retraced.

## User Stories

### Reviewer and user

1. As a reviewer, I want the release APK to be built with R8, so that the release setup looks like a finished production one.
2. As a user, I want a smaller download, so that installing the app is quicker and cheaper on mobile data.
3. As a user, I want the app to take less storage once installed, so that it doesn't crowd my phone.
4. As a user, I want the shrunk app to behave exactly like v1.0.0, so that nothing I rely on breaks.
5. As a reviewer, I want the README to show the size before and after, so that I can see what the change achieved.
6. As a user, I want v1.0.1 to install over v1.0.0 and keep my key and Library, so that updating costs me nothing.

### Author

7. As the author, I want keep rules only where a library's own rules fall short, each explained, so that the rules file stays short and defensible in an interview.
8. As the author, I want pull requests to build the release variant, so that an R8 build failure is caught before I tag a release.
9. As the author, I want every screen and playback path checked on the release build on a real phone, so that a missing rule that only fails at runtime is found before reviewers find it.
10. As the author, I want the R8 mapping file published with each release, so that I can retrace any crash from a published APK.
11. As the author, I want the sizes and the time to first audio measured on the same phone before and after, so that the numbers are comparable and I know nothing got slower.
12. As the author, I want debug builds and unit tests to stay unshrunk, so that day-to-day development and debugging don't change.

## Implementation Decisions

### Build

- The release build type enables code shrinking (`isMinifyEnabled`) and resource shrinking (`isShrinkResources`), with the default optimised Android rules file plus a project `proguard-rules.pro`. AGP 9 runs R8 in full mode; that stays. Name obfuscation stays on (author's decision): the mapping file makes traces readable.
- Debug builds are unchanged: no shrinking, so the JVM unit tests and on-device debugging behave as today.
- **Keep rules:** start with none. Build the release variant, read R8's warnings and missing-class errors, then exercise the app on a device; add a rule only for a failure actually seen, with a comment naming the class family and the failure. Likely candidates, to confirm rather than assume: the `@Serializable` DTOs read through the Retrofit converter, and anything Room or Media3 reaches by reflection. kotlinx.serialization 1.13, Retrofit 3, OkHttp 5, Room 2.8 and Media3 1.11 ship consumer rules, so an empty project file is a possible outcome.
- Local release builds for testing use `-Preadout.version=1.0.1`: with the default version code 1 they can't install over the 10000 already on the test phones (Android refuses a downgrade). They are signed with the prod key from `local.properties`, so they install over v1.0.0 and keep its data.

### CI

- `android.yml` also builds the release variant (`assembleRelease`) on pull requests and pushes, unsigned (no secrets there), so R8 errors fail the PR. This adds about one to two minutes a run.

### Release workflow

- `release.yml` also publishes R8's `mapping.txt` as a release asset named `readout-<version>-mapping.txt`, next to the APK and its `.sha256` (amended 2026-12-22: gzipped as `readout-<version>-mapping.txt.gz`, see the Update Log) (author's decision: public is fine for an open-source app, and a release asset doesn't expire like a workflow artifact). The workflow fails if the mapping file is missing, so a release can never ship without it.
- Everything else stays: the signature check against the pinned production certificate, the version check, pre-release for suffixed tags.

### Measurements

- On the Pixel 7 Pro, before (v1.0.0) and after (the shrunk build): the APK file size, the DEX size inside it, the installed app size (Settings → Apps → Readout → Storage, app size only; `dumpsys` as a cross-check), and time to first audio for a cached chunk and a fresh chunk against the hosted server.
- The README gains a short "Size" line under Measured; the Android README gets the before-and-after table. The release feature's README text about R8 being off (if any) changes with it.

### Device checks

- **Full check on the Pixel**, release build against the hosted server: Home (key check and credits, voice list, a voice sample, Load sample, the character and credit line), Generate, the Library (chunk rows and statuses, spoken text, delete), a cached chunk and Play all with the consent sheet, the mini player and speed, the media notification and its speed button, Bluetooth headphone controls, background playback with the screen off, resume after a force-stop, an expired chunk's silent re-post (via a document whose chunk 404s, as in the android-app QA), the About links, and errors (a wrong key, the server unreachable, Retry by the Voice field).
- **Quick check** on the Poco X3 (Android 12, MIUI) and the HONOR Pad X9: install over v1.0.0, voices load, a cached chunk plays, background playback continues.
- **Credits:** up to 400 for one or two fresh chunks (author's decision); everything else uses cached chunks. Credits are logged in `progress.md` without the account's balance.

### Cycles

- **shrink** (branch): R8 and resource shrinking with any needed keep rules, the CI release build, the mapping file in `release.yml`, the device checks and measurements, the README numbers, then the cycle review.
- **launch** (after the merge): tag `v1.0.1` on main, check the Release (APK, checksum, mapping file, certificate, version 1.0.1 / 10001), install it from the Releases page over v1.0.0 on a phone, then the closing review.

## Testing Decisions

- The JVM unit tests run against debug and can't see R8, so they don't change. The proof is the release build itself: CI builds it on every pull request, and the device checks exercise it.
- A good check here is behavioural and on the real artefact: the shrunk release APK on a phone against the hosted server, covering each code path that uses reflection or serialization (network DTOs, Room, the media session, DataStore).
- The `release.yml` changes are proven by `actionlint` and the `v1.0.1` run.
- Prior art: the release feature's device checks and the android-app QA plan's cases, which the full Pixel check follows.

## Out of Scope

- App bundles (AAB) and Play delivery.
- Removing or replacing libraries to save size.
- New baseline profiles or a macrobenchmark module; the existing baseline profile stays.
- Backend changes.
- Turning off obfuscation (decided above).

## Further Notes

- The release feature's PRD lists R8 under Out of Scope "(decided above)"; this feature supersedes that decision, so nothing in the release records changes.
- The measured "before" numbers already known: APK 14.1 MB, DEX 35.3 MB uncompressed, about 50 MB installed (Pixel 7 Pro, v1.0.0). Re-measure them in the same session as the "after" numbers.
- An R8 failure that only shows at runtime is the main risk; the device checks are ordered so the reflection-heavy paths (network parsing, the database, the media session) come first.

## Update Log

### [2026-12-22] Publish the mapping file gzipped
- **Why:** R8's mapping file for this app is 56.8 MB, 17 times the APK; gzip brings it to 4.2 MB, and `zcat` feeds it straight into retrace. The author chose gzip over raw text and xz (TASK-004).
- **What changed:** the Release workflow decision now names the asset `readout-<version>-mapping.txt.gz`.
- **Superseded items:** none.
