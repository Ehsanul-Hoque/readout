# minify

A follow-up to the release feature (v1.0.0 shipped 2026-12-21), where R8 was left off on purpose. The release PRD's Out of Scope lists "R8 shrinking and obfuscation (decided above)"; this feature reopens that decision.

## What

Turn on R8 for the Android release build, so the APK and the installed app shrink, without breaking anything:

- `isMinifyEnabled = true` (code shrinking, optimisation and name obfuscation) and `isShrinkResources = true` for the release build type, with the default optimised ProGuard file plus a small project `proguard-rules.pro` only where the libraries' own rules fall short;
- every screen and playback path re-checked on the release build, on a device;
- the R8 mapping file kept with each release, so a crash's stack trace can be read;
- the sizes before and after measured and written into the README and the Android README;
- shipped as the next version through the existing tag-driven `release.yml`.

## Why

- **Size.** The v1.0.0 APK is 14.1 MB and the app takes about 50 MB installed on a Pixel 7 Pro. Almost all of it is code: the APK holds 35.3 MB of uncompressed DEX against about 1.6 MB of resources, and Android keeps a verified uncompressed copy of the DEX next to the APK. Without shrinking, every class of Compose, Material 3, Media3, Kotlin, Retrofit, OkHttp, kotlinx.serialization and Room ships, used or not. Compose apps typically lose well over half their DEX to R8, and the installed size follows the DEX.
- **It's what a reviewer expects.** A release build without R8 stands out to an Android reviewer; one with R8, keep rules that are justified one by one, a kept mapping file and measured numbers shows the release work is finished.
- **Performance.** R8's optimisations (inlining, removing dead branches, class merging) can make startup and scrolling a little faster; the baseline profile the build already ships still applies.

## In scope

- **Build:** R8 on for release only (debug builds stay unshrunk, so tests and debugging are unchanged). AGP 9 runs R8 in full mode by default; keep it.
- **Keep rules, only where needed.** Recent kotlinx.serialization, Retrofit 3, OkHttp 5, Room 2.8 and Media3 ship consumer rules. Add project rules only for what a release build proves missing (for example `@Serializable` DTOs reached through the Retrofit converter, or Room entities), each with a comment saying why.
- **Behaviour check on a device** with the release build against the hosted server: Home (key check, voices, voice samples, sample documents), Generate, the Library (chunk rows, spoken text, delete), Play all and single chunks, the consent sheet, the mini player and speed, the media notification and Bluetooth controls, background playback, resume after a force-stop, an expired chunk's re-post, the About links, and error states (bad key, server unreachable). Most of it can use cached chunks; a small credit budget agreed beforehand for any fresh chunk.
- **Tests:** the JVM unit tests run against debug, so they don't see R8. Decide in the PRD whether a release-build check is worth adding in CI (for example `assembleRelease` on pull requests, unsigned, so a missing rule that breaks the build is caught early).
- **Mapping file:** `release.yml` uploads `mapping.txt` with each release (as a release asset or a workflow artifact) so crashes from a published APK can be retraced.
- **Measurements:** APK size, DEX size and installed size (Settings, or `dumpsys`) before and after, on the same phone; time to first audio and app start checked for regressions.
- **Release:** the next version (v1.0.1 or v1.1.0), through `release.yml`, with the pinned certificate unchanged.

## Out of scope

- App bundles (AAB) and Play delivery, which would shrink downloads further but need a store.
- Removing or replacing libraries to save size.
- Backend changes.
- New baseline profiles or a macrobenchmark module (the existing baseline profile stays as it is).

## Open points for the PRD

- **Version number:** v1.0.1 (no visible change for users) or v1.1.0.
- **Where the mapping file goes:** a release asset (public, easy to find; obfuscated names aren't secret in an open-source app) or a workflow artifact (kept 90 days by default).
- **Obfuscation:** keep R8's renaming (smaller, the default) or turn it off with `-dontobfuscate` (readable traces without a mapping file, somewhat larger).
- **CI check for release builds** on pull requests, and its cost in CI time.
- **How much device checking:** the full list above on the Pixel, plus a smoke test on the Poco (Android 12) and the tablet?
- **Credit budget** for the fresh-chunk checks.
- How to split the work into cycles (it may fit one cycle plus the release).
