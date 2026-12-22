# shrink — Review Report
2026-12-22 · Base ref reviewed: `821bec2` (main) · Commits `23da06f..1688f7e` (8 commits on `minify/shrink`, draft PR 20) plus the working tree (`kanban.json` TASK-007 closed; one README fix from this review). Stat: 11 files, +519 −3; code and CI files: `android/app/build.gradle.kts` (+5 −1), `android/app/proguard-rules.pro` (new, comments only), `.github/workflows/android.yml` (+5), `.github/workflows/release.yml` (+6 −1), `README.md` (+4), `android/README.md` (+17 −1).

## Verdict: PASS-WITH-FIXES

No P0 or P1. The R8 setup is correct and the release build was inspected: everything the app reaches by reflection or by name survives. One small README fix was applied. One P2 needs the maintainer: the time-to-first-audio sentence in the READMEs, which misstates the v1.0.0 baseline.

## Resolution
The maintainer took every recommendation (2026-12-22): the reviewer's auto-fix became FIX-001 (`f3bd7a2`); #1 FIX-002 (`2b7c22e`), #3 FIX-003 (`059b61f`), #4 FIX-004 (`9d7a9a1`), #5 FIX-005 (`08876b5`). The "from v1.0.1" wording in README.md stays: the launch cycle tags v1.0.1 right after the merge. CI on draft PR 20 passed, including the unsigned release build. The findings below are the reviewer's, as written; only their fix status was updated.

## Findings
| # | Severity | Category | Location (file:line) | Finding | Fix status |
|---|---|---|---|---|---|
| 1 | P2 | A7 honest copy / docs accuracy | `android/README.md:109-110`; `kanban.json` TASK-007 `actual_steps[1]` | The README says "cached chunks 1.1–1.7 s either way", but v1.0.0 was measured at 919 ms and 1,183 ms (progress.md TASK-001). The 1,605 ms that TASK-007 puts in "v1.0.0's range (919–1,605 ms)" came from the shrunk build (TASK-005). | fixed as FIX-002 in `2b7c22e` (and TASK-007's record corrected) |
| 2 | P3 | docs accuracy | `android/README.md:110` | "Each GitHub Release carries `readout-<version>-mapping.txt.gz`" was not true of v1.0.0, which has no mapping file. | fixed by the reviewer as FIX-001; committed in `f3bd7a2` |
| 3 | P3 | docs accuracy | `android/README.md:108` | "every screen and playback path was checked on the shrunk build": the expired-chunk re-post was not checked (progress.md TASK-005, "Not checked"). The risk is low (see Checks), but the sentence claims more than was done. | fixed as FIX-003 in `059b61f` |
| 4 | P3 | G names | `.github/workflows/release.yml:3,69,96` | The step "Check the signature and version" now also stages the mapping file (it already copied the APK and its checksum). The artifact is still named `apk`, and the header comment says the workflow publishes "a signed APK". All three now cover more than their names say. | fixed as FIX-004 in `9d7a9a1` |
| 5 | P3 | E dead code (not in this cycle's diff) | `android/app/src/main/java/dev/ehsanfahad/readout/data/Api.kt:27-30,55-58` | R8 removed `ReadoutApi.config()` and `ConfigDto` completely because nothing in `main` or `test` calls them. This is dead code from an earlier cycle, and R8 is what exposed it. | fixed as FIX-005 in `08876b5` |

### 1 (P2): The time-to-first-audio claim
- **Evidence:** progress.md TASK-001 measured v1.0.0 cached at "1,183 ms today (919 ms yesterday)". The shrunk build measured 1,605 (TASK-005), then 1,676, 1,746, 1,279 and 1,132 (TASK-007), plus 1,657 and 1,433 on the other two devices. Fresh chunks: 2,611 ms on v1.0.0 and 2,391 ms on the shrunk build.
- **Why it matters:** this is the project's headline metric, in a public README. "Either way" gives v1.0.0 a range it was never measured at. With two baseline readings, all you can honestly say is that the numbers are network-bound and show no clear change, not that they are the same range.
- **Suggested patch** (android/README.md, replacing "Time to first audio didn't change (cached chunks 1.1–1.7 s either way, mostly network)."):
  > Time to first audio stayed network-bound: a cached chunk took 0.9–1.2 s before (two readings) and 1.1–1.7 s after, a fresh one 2.6 s before and 2.4 s after.
  
  Also correct TASK-007's `actual_steps[1]` in kanban.json: v1.0.0's readings were 919 and 1,183 ms. 1,605 ms was the shrunk build.

### 3 (P3): Suggested wording
"every screen and playback path except the expired-chunk re-post (no way to stage a server 404 on a release build; it uses the same network and database code as Generate) was checked on the shrunk build". Or more simply: "every screen and the main playback paths were checked".

### 4 (P3): Suggested names
Rename the step to "Check the signature and version, and stage the release files". Rename the artifact `apk` to `release` in both `upload-artifact` and `download-artifact`. Change the header comment to "…to publish a signed APK, its checksum and R8's mapping file on a GitHub Release." These are optional; they are your call.

## Auto-fixes applied (committed as FIX-001)
- `android/README.md:110-111`: "Each GitHub Release carries" → "Each GitHub Release from v1.0.1 on carries", and the line is rewrapped. Why: v1.0.0's Release has no mapping file.

## Left for the maintainer
- #1: correct the time-to-first-audio sentence and the TASK-007 note (patch above). README.md's Size paragraph makes no time-to-first-audio claim, so only android/README.md changes.
- #3, #4: wording and names (above).
- #5: delete `config()` and `ConfigDto` in a later cycle, or leave them if a planned feature will use the endpoint. This is out of this cycle's scope.
- README.md says "from v1.0.1 the APK is 3.3 MB". That only becomes true once the launch cycle tags v1.0.1, so tag soon after the merge. The numbers come from a local 1.0.1 build signed with the prod key. The CI build uses the same R8 inputs, so it should be within a few kB, and the launch review can confirm the published APK's size.

## Checks run
- **Diff and context:** `git log 821bec2..HEAD`, `git diff 821bec2..HEAD`, `git status`. I read all of `build.gradle.kts`, `gradle.properties`, the manifest, `Api.kt`, both workflows, the PRD (and its Update Log), progress.md and the kanban items TASK-001, 005 and 007.
- **R8 config (AGP 9):** `isMinifyEnabled`, `isShrinkResources` and `proguardFiles(getDefaultProguardFile("proguard-android-optimize.txt"), "proguard-rules.pro")` are set only on `release`. The `debug` block is untouched, so debug builds and unit tests are unchanged. Full mode is the default, with no `android.enableR8.fullMode` override.
- **`./gradlew assembleRelease -Preadout.version=1.0.1`:** succeeded. APK 3,316,368 B, `mapping.txt` 56.8 MB, gzip -9 4.20 MB. The numbers match progress.md.
- **seeds.txt and mapping.txt:**
  - All `@Serializable` DTOs that are used (`VoiceDto`, `AccountDto`, `DocumentRequest`, `ManifestDto`, `ManifestChunkDto`) keep their `Companion.serializer()` and `$$serializer` through kotlinx.serialization's consumer rules.
  - The navigation routes `Home`, `About` and `Library` keep their serializers.
  - `ReadoutApi.createDocument(..., Continuation)` is kept. The expired-chunk re-post uses this same method and DTOs, which Generate exercised on the device.
  - `ChunkStatus.valueOf` and `values` are kept anyway, and Room's KSP output (`LibraryDao_Impl`) converts the enum with string `when` branches, so the obfuscated constant names cannot break the `'FRESH'`/`'CACHED'` SQL.
  - Media3's `SessionCommand("dev.ehsanfahad.readout.SPEED")` is string-keyed, so obfuscation cannot break it. It was checked on the device.
- **Resource shrinking:** `grep getIdentifier` found nothing in `src/main`. Each of the 23 drawables, 2 nodpi images and 4 fonts is referenced through `R.*` or `@drawable/@font`. `network_security_config`, `data_extraction_rules` and the launcher icons are referenced from the manifest, so they are kept.
- **Mapping privacy:** no `/Users/` paths or user names in `mapping.txt`. It holds class and member names only, with no BuildConfig values, keystore data or keys.
- **release.yml:**
  - The mapping is staged in the build job, after the signature and version checks. The path `app/build/outputs/mapping/release/mapping.txt` is correct against `working-directory: android`.
  - `[[ -s ]]` stops the release if the file is missing or empty, under bash with pipefail.
  - The `.gz` goes to `dist/`, which `upload-artifact` uploads (`if-no-files-found: error`) and `gh release create` publishes. The publish job's path `dist/readout-$VERSION-mapping.txt.gz` matches what `download-artifact` writes.
  - The mapping step receives no secrets. actionlint isn't installed locally, so the YAML was reviewed by hand.
- **android.yml:** PR 20 run 51018544621 passed every step, including "Build release APK (R8)", unsigned with no secrets. The whole job took 2 min 25 s against the 20-minute timeout.
- **Keys and privacy:** `git grep -nE 'sk_[A-Za-z0-9]{20,}'` found only the existing fake test keys. A grep of the cycle's diff and feature files for balances, IPs, e-mail addresses and locations found nothing. The Cloud Run URL in `gradle.properties` predates this cycle and is unchanged.
