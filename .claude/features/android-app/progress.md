## Progress log

## [2026-12-17 09:00] TASK-001: backend mutation script renamed to mutate-python.py
- What changed: `.claude/scripts/mutate.py` is now `mutate-python.py`. The feature command and the `tdd` skill now name both scripts (`mutate-python.py` for `backend/`, `mutate-android.py` for `android/`, which TASK-003 adds). `backend/README.md` and the backend-core mutations README point at the new name.
- Files modified: `.claude/scripts/mutate-python.py` (renamed), `.claude/commands/feature.md`, `.claude/skills/tdd/SKILL.md`, `backend/README.md`, `.claude/features/backend-core/mutations/README.md`.
- Notes for next developer: backend-core's kanban, progress and review reports still say `mutate.py`; they are history and stay as written. Proof: the TASK-019 spec dry-runs cleanly (10 placed).

## [2026-12-17 00:15] TASK-002: Android project scaffold
- What changed: new `android/` Gradle project, single `:app` module, `dev.ehsanfahad.readout`. Versions: DarkChamber's cached toolchain (AGP 9.3.3, Kotlin 2.4.21, Gradle 9.7.1, Media3 1.11.1, lifecycle 2.11.0, ...) plus the newest stable releases for the rest (Compose BOM 2026.12.00, Navigation 2.10.2, Room 2.8.5, KSP 2.3.15, DataStore 1.3.0, Retrofit 3.0.0 with its kotlinx-serialization converter, OkHttp 5.5.1 and mockwebserver3). Libraries are declared in the catalog now but added to the app only by the items that use them.
- Decisions: AGP 9's built-in Kotlin works with KSP 2.3.15, so there is no Kotlin Android plugin. compileSdk is 37.2 because Compose UI 1.13.1 refuses anything below 37.1 (37.2 is installed; CI's SDK will fetch it). Release base URL comes from the `readout.releaseBaseUrl` Gradle property, a `https://readout.invalid` placeholder until hosting. Release builds allow HTTPS only; the debug build swaps in a network security config allowing cleartext to `localhost` alone.
- Lint: 10 warnings, all expected: newer versions exist than the pinned cached ones (AGP 9.5.3, Gradle 9.9.4, Kotlin 2.5.0, core-ktx 1.20.0, lifecycle 2.11.1, compose-rules 0.7.0), `OldTargetApi` (targetSdk 36 by PRD), `MissingApplicationIcon` (TASK-023).
- Files modified: `android/` (wrapper, `gradle/libs.versions.toml`, `settings.gradle.kts`, `build.gradle.kts`, `gradle.properties`, `.editorconfig`, `app/build.gradle.kts`, manifest, `ReadoutApp.kt`, `MainActivity.kt`, resources, `BuildConfigTest.kt`). `local.properties` is gitignored.
- Notes for next developer: run Gradle with JDK 17 (`JAVA_HOME=$(/usr/libexec/java_home -v 17)`). Installed and opened on the Pixel 7 Pro over wireless adb. TASK-005 needs the Lora and Work Sans font files from the maintainer.

## [2026-12-17 01:10] TASK-003: Kotlin mutation script
- What changed: `.claude/scripts/mutate-android.py`, adapted from DarkChamber's script. It runs `./gradlew :app:testDebugUnitTest -q --tests <pattern>` from `android/`, clears the test-results folder before each run, and judges KILLED (a test failed), COMPILE (no report, an `e: ` compiler line), HUNG (past the timeout, 300 s by default; the client's process group and the daemon's `Gradle Test Executor` are killed) or SURVIVED. It keeps DarkChamber's exact placement and byte-for-byte restore, drops its module/task/gate/command options (one module, no gate checks here), and gains mutate-python.py's drift following and `--update`.
- Proof (`mutations/TASK-003.json`, run against the smoke test): changing the debug base URL was KILLED by `debugBuildTalksToTheLocalBackend`; an unrelated text change SURVIVED, so a pass is reported; `Text(42, ...)` was COMPILE. Every file was restored byte for byte. A copy of the spec with a wrong line moved 20 -> 26 and `--update` wrote 26 back.
- Files modified: `.claude/scripts/mutate-android.py` (new), `.claude/features/android-app/mutations/TASK-003.json`, `.claude/features/android-app/mutations/README.md`.
- Notes for next developer: TASK-003.json exits 1 by design (its second mutation is meant to survive). A warm run is a few seconds per mutation.

## [2026-12-17 01:25] TASK-004: Android CI workflow
- What changed: `.github/workflows/android.yml`, the same shape as `backend.yml`: runs on pull requests and on pushes to main that touch `android/**` or the workflow, with read-only permissions and one run per ref. Steps: checkout, Temurin JDK 25, `gradle/actions/setup-gradle` (Gradle caching), then `testDebugUnitTest`, `lintDebug`, `spotlessCheck` and `assembleDebug` from `android/`, each its own step so a failure names the check.
- Action versions checked against their releases on 2026-12-17: checkout v7.0.1, setup-java v6.3.0, gradle/actions v6.5.0 (major tags v7 and v6 exist).
- JDK 25 instead of the planned 17: Android Studio wrote `gradle/gradle-daemon-jvm.properties` with `toolchainVersion=25` (committed in TASK-002), so the daemon wants 25; providing it saves Gradle a download on every run. compileSdk 37.2 is fetched by AGP from the runner's preinstalled SDK manager.
- Files modified: `.github/workflows/android.yml` (new).
- Notes for next developer: not run yet; the cycle's draft PR proves it. If the runner's SDK can't fetch platform 37.2, add an sdkmanager step.

## [2026-12-17 01:20] TASK-005: Paper and Warm night theme
- What changed: `ui/Theme.kt` with `ReadoutTheme`: the Paper light scheme and the Warm night dark scheme from the PRD palette mapped onto Material 3 roles (amber primary, cream/espresso surfaces, white or brown cards as `surfaceContainerLowest`/`surfaceContainer`, the dark player bar as `inverseSurface` with the amber `tertiary` button), dynamic colour off, following the system setting. Typography: Lora 600 for display, headline and `titleLarge`; Work Sans 400/500/600 for the rest. The window background matches each theme, so dark mode doesn't flash white on launch. MainActivity's placeholder now uses the theme.
- Contrast (WCAG formula, script kept out of the repo): all text pairs pass 4.5:1 in both themes; the tightest is light primary `#B45309` on cream at 4.70 and on white cards at 5.02. Outline and inverse primary (non-text) pass 3:1.
- Fonts: the maintainer downloaded every weight; only the four used are kept. OFL licence texts are in `android/licenses/`.
- Device: Pixel 7 Pro, light and dark (night mode toggled with `adb shell cmd uimode night` and put back). Screenshots looked right: Lora on cream, warm off-white on espresso.
- Files modified: `ui/Theme.kt` (new), `MainActivity.kt`, `res/values/themes.xml`, `res/values-night/themes.xml` (new), `res/font/` (4 files), `android/licenses/` (2 files).
- Notes for next developer: the `.gitignore` gained `.kotlin/` (the maintainer's edit); it goes in with this commit.

## [2026-12-17 01:45] TASK-006: API client and error mapping
- What changed: `data/Api.kt` holds the whole backend client: the Retrofit `ReadoutApi` interface, its DTOs (field names mapped with `@SerialName` to the backend's snake_case; unknown fields ignored), `createApi(baseUrl, key)` with an OkHttp interceptor that adds `X-ElevenLabs-Key` only when `key()` returns one, and `ApiError`.
- `ApiError` is a sealed class whose cases carry the message the app shows, so the screens and playback share one set of wording. `apiError(status, retryAfter)` is also what playback will use for chunk responses. `Retry-After` is read as whole seconds (what the backend sends); an HTTP-date reads as unknown. `toApiError()` maps Retrofit's `HttpException` and `IOException` (unreachable) and rethrows anything else, so a cancellation propagates and a parsing bug surfaces instead of being shown as a vague error.
- Tests: `ApiErrorTest`, 5 tests (status table, Retry-After present and unusable, Retrofit failure with its header, IOException). RED against stubs on assertions, then GREEN. Mutations: 10/10 KILLED (`mutations/TASK-006.json`).
- Files modified: `data/Api.kt` (new), `ApiErrorTest.kt` (new), `app/build.gradle.kts` (Retrofit, converter, OkHttp, serialization JSON).
- Notes for next developer: the key interceptor needs a synchronous `() -> String?`; the key vault (TASK-007) should keep the decrypted key in memory for it. The request shape (path, body with `install_id`, the key header) is tested through the repository in TASK-009.

## [2026-12-17 02:05] TASK-007: settings and the encrypted key vault
- What changed: `data/KeyVault.kt` encrypts the API key with AES-256-GCM. The AES key is created once in the Android Keystore (alias `readout-api-key`, not exportable); only `Base64(IV + ciphertext + tag)` is written to disk. `encrypt`/`decrypt` take the `SecretKey` as a parameter so the JVM tests use a software key. `decrypt` returns null for altered, malformed or foreign ciphertext (GCM's tag check), which the app treats as "no key stored".
- `data/Settings.kt` holds the app's DataStore: the sealed key (decrypted into `apiKey: StateFlow<String?>` so `createApi`'s interceptor can read it synchronously), voice id, speed (default 1.0) and the install id (a random UUID created inside one DataStore edit, so two first calls can't make two ids).
- Tests: `KeyVaultTest`, 5 tests: round trip, stored form doesn't contain the key, a fresh IV each time, altered ciphertext reads as no key, another key or garbage reads as no key. RED on 4 against the stub; "stored form doesn't contain the key" passed against the empty-string stub, and the plain-Base64 mutation breaks it. Mutations: 5/5 KILLED (`mutations/TASK-007.json`).
- Not tested here, by the PRD's rule: the DataStore settings (thin) and the Keystore key creation (needs a device; first used in TASK-012).
- Amended: the TTFA readings will be added to Settings in TASK-021, where they are measured.
- Files modified: `data/KeyVault.kt`, `data/Settings.kt`, `KeyVaultTest.kt` (all new), `app/build.gradle.kts` (DataStore).

## [2026-12-17 02:20] TASK-008: Room database
- What changed: `data/Db.kt` with the two entities, the DAO and the database. A `Document` keeps the original text, so it can be posted again when the server's copy of its chunks expires (404). A `Chunk` is keyed by document and index, deleted with its document, indexed by hash, and has a `ChunkStatus` (`NOT_FETCHED` costs credits, `CACHED` is free, `FRESH` was generated for this device and records what it cost). `recordChunk` updates by hash, so every document holding the same chunk learns that it is now cached or what it cost, matching the server's shared cache.
- `exportSchema = false`: this is the first and only version, so there are no migrations to check.
- Build: Room 2.8.5 compiles through KSP 2.3.15 with AGP 9's built-in Kotlin, with no Room warnings. AGP prints "We recommend using a newer Android Gradle plugin to use compile SDK version 37.2", a consequence of the pinned AGP 9.3.3; harmless.
- Files modified: `data/Db.kt` (new), `app/build.gradle.kts` (Room runtime, ktx, compiler via KSP).
- Notes for next developer: no tests here by plan; TASK-009's repository tests run the DAO on an in-memory database under Robolectric.

## [2026-12-17 02:50] TASK-009: documents repository
- What changed: `data/Repository.kt`, the one place screens and playback go for documents.
  - `createDocument(text, voiceId)` posts with the install id (free; no audio is made), titles the document by its first non-blank line (trimmed, at most 80 characters), and stores the manifest; a chunk the server already has is `CACHED`, the rest `NOT_FETCHED`.
  - `recordChunkResult(hash, cache, credits)` takes the raw `X-Readout-Cache` and `X-Readout-Credits` values: `hit` is cached at 0 credits, `miss` is fresh at what ElevenLabs charged. It updates every document holding the hash.
  - `repost(documentId)` posts the stored text again with the install id after a 404, replaces the chunk list in one transaction (new `LibraryDao.replace`), keeps status and credits for unchanged hashes, takes the new variant, prep version and estimate, and moves a resume point past the end to the last chunk at 0 ms.
  - `library()`, `saveResume`, `delete` pass through to the DAO.
- Tests: `RepositoryTest`, 5 tests, on an in-memory Room database under Robolectric and a MockWebServer standing in for the backend: create sends `install_id`, the voice and the key header and stores the manifest; no key header without a stored key; chunk results update every document with that hash; repost keeps known chunks, sends the install id and clamps the resume point; delete removes the document and its chunks. RED: 4 failed against the stubs because no request was sent; the delete test passed against the stub (an empty library either way) and the "delete does nothing" mutation now breaks it. GREEN after implementing.
- Mutations: 16/16 KILLED (`mutations/TASK-009.json`), including two on TASK-006's key interceptor (header never added; empty header sent without a key), which these tests were planned to cover.
- Hiccups: one command ran from the repository root and wrote the test to `Readout/app/...`; moved into `android/` and the stray folder removed. MockWebServer's `takeRequest()` blocks forever when the stub sends nothing, which hung the first RED run for 10 minutes; the tests use `takeRequest(5, SECONDS)`.
- Files modified: `data/Repository.kt` and `RepositoryTest.kt` (new), `data/Db.kt` (update and replace), `app/build.gradle.kts` (Robolectric, MockWebServer, coroutines-test for tests).
- Notes for next developer: a cold Robolectric test run takes about a minute; the mutation run took about 15 s per mutation.

## [2026-12-17 03:05] TASK-010: credits and consent rules
- What changed: `data/Credits.kt`, pure functions over the Room models. `estimateCredits(text)` is the trimmed length (one credit per character, the listed rate, so an upper bound). `uncachedCredits` sums the characters of `NOT_FETCHED` chunks, the only ones that can still cost credits; `spentCredits` sums what ElevenLabs charged for `FRESH` chunks. `consentForPlayAll()` returns `Consent(chunks, credits)` when any chunk is not yet generated, else null, so a fully cached document plays at once. `Chunk.statusLine` is the row text (*not fetched · ~N cr* / *fresh · N cr* / *cache · 0 cr*), left untested as UI copy.
- Tests: `CreditsTest`, 5 tests. RED on 4; "no confirmation when every chunk is free" passed against the null stub and is broken by the "asked even when free" mutation. Mutations: 6/6 KILLED.
- Found here: FIX-001. The mutation "spent includes cached chunks" survived because a cached chunk always holds 0 credits, which made me check how a chunk becomes cached: `recordChunkResult("hit")` sets any chunk to `CACHED, 0`, including a `FRESH` one. So replaying a chunk you paid for (the server now serves it from cache) would wipe its cost from the document's "spent". The equivalent mutation is dropped from the spec with a note; the bug gets its own item and commit.
- Files modified: `data/Credits.kt`, `CreditsTest.kt` (new), `mutations/TASK-010.json`; kanban gains FIX-001.
- Notes for next developer: Robolectric prints a JDK "restricted method" warning under the JDK 25 daemon; harmless.

## [2026-12-17 03:20] FIX-001: a replayed fresh chunk keeps its credits
- Root cause (found in TASK-010): `recordChunkResult("hit")` set any chunk with that hash to `CACHED, 0`. After you pay for a chunk, the server keeps it, so replaying it is a hit, and the chunk lost both its "fresh" status and its cost; the document's "spent" total dropped.
- Fix: the DAO now has `recordFresh(hash, credits)` and `recordCached(hash)`; the cached update has `AND status != 'FRESH'` in its WHERE clause, so a paid chunk stays fresh with its cost while chunks in other documents with the same hash (never paid on this device) still become cached. A second miss for a fresh chunk (the server cache expired and ElevenLabs charged again) records the new charge.
- Test: `replayingAFreshChunkKeepsWhatItCost`, RED as `(CACHED, 0)`, then GREEN. Mutation: removing the guard is KILLED (`mutations/FIX-001.json`). TASK-009's "miss recorded as cached" mutation now targets the `recordFresh` query; its spec is still 16/16 KILLED.
- Files modified: `data/Db.kt`, `data/Repository.kt`, `RepositoryTest.kt`, `mutations/FIX-001.json` (new), `mutations/TASK-009.json`.

## [2026-12-17 04:10] REVIEW-001 findings; FIX-002: only a valid, trimmed key header is sent
- REVIEW-001 (readout-code-reviewer, base bf9c5d0, report `review-report-foundation.md`): BLOCKED, 0 P0, 2 P1, 1 P2, 6 P3. CI on draft PR 5 passed before the review. Maintainer decisions (2026-12-17, "all recommended"): FIX-002 the key header; FIX-003 re-post takes status from the server and keeps credits; FIX-004 amber `#A34A07`; FIX-005 wording; FIX-006 one transaction for a new document; FIX-007 decrypt off the main thread; keep `BuildConfigTest` (the mutation script's proof fixture) with a comment.
- FIX-002 root cause: a pasted key with a newline, outer space or non-ASCII character made OkHttp's `header()` throw on its dispatcher thread, and the exception message contains the header value: verified, "Unexpected char 0x0a at 23 in X-ElevenLabs-Key value:  sk_test_key_0123456789". Uncaught, it crashes the app and writes the key to logcat and crash reports. Fix (the reviewer's): the interceptor trims the key and sends it only if every character is printable ASCII. Test `aPastedKeyIsSentTrimmedAndOneThatIsNoValidHeaderIsNotSent`; mutations 2/2 KILLED (`mutations/FIX-002.json`).
- Notes for next developer: the Home key field (TASK-012) should still check the key's shape on save, so a bad key is reported instead of silently not sent.

## [2026-12-17 04:30] FIX-003: after a re-post, the server decides each chunk's status
- Root cause (REVIEW-001 P1): `repost` kept each unchanged chunk's old status. A 404 means the server forgot the chunk spec (the 90-day expiry), usually with its audio, yet a chunk stayed `CACHED` or `FRESH`, so `consentForPlayAll()` found nothing to confirm and Play all would spend credits without asking. The PRD's "keeps its status and credits" sentence caused it.
- Fix: a re-posted chunk takes its status from the new manifest (`cached` decides `CACHED` or `NOT_FETCHED`) and keeps only its recorded credits. `spentCredits` now sums credits over every chunk, so money spent on a chunk the server later forgot still counts. PRD amended with the reason.
- Tests: the repost test expects `(aaaa, NOT_FETCHED, 100)`; the credits test adds a not-fetched chunk with 50 credits (spent 152). Both RED first. Mutations 3/3 KILLED (`mutations/FIX-003.json`); earlier specs re-run and still all KILLED.
- Files modified: `data/Repository.kt`, `data/Credits.kt`, `RepositoryTest.kt`, `CreditsTest.kt`, `prd.md`, `mutations/FIX-003.json` (new), `mutations/TASK-009.json`.

## [2026-12-17 04:40] FIX-004: darker amber for contrast on containers
- Root cause (REVIEW-001 P2): TASK-005's contrast check covered the background, white cards and `surfaceContainerHigh` but not `surfaceContainer` or `surfaceContainerHighest`, which Material 3 dialogs and filled cards use. `#B45309` text reached only 4.42 and 4.05 there.
- Fix: the light primary (and the dark scheme's `inversePrimary`) is `#A34A07`: 5.55 on cream, 5.93 on white, 4.78 on the darkest container; white text on it 5.93. Visually a shade deeper. The theme comment now names the tightest pair.
- Files modified: `ui/Theme.kt`. Visual check in TASK-015.

## [2026-12-17 04:55] FIX-005: wording from the foundation review
- REVIEW-001 P3s #5, #6, #8 and the decision on #7. `ApiError.RateLimited` builds its message in one line (ktlint had folded the old `if` over nine lines); the text is unchanged. The `Credits.kt` comment no longer says the typed-text estimate is an upper bound: it counts typed characters, while the manifest counts spoken ones, which text preparation can lengthen. The delete test is renamed to what it checks. `BuildConfigTest` stays, with a comment saying it is the mutation script's proof fixture.
- Mutation specs re-anchored after the line moves (`--update`, then `--dry-run` to check each target): TASK-006 10/10, TASK-010 6/6, FIX-003 3/3 KILLED. `--update` also rewrote TASK-003.json's layout (no content change).
- Files modified: `data/Api.kt`, `data/Credits.kt`, `RepositoryTest.kt`, `BuildConfigTest.kt`, mutation specs.

## [2026-12-17 05:05] FIX-006: a new document and its chunks in one transaction
- REVIEW-001 P3 #4: `createDocument` inserted the document, then its chunks, in two separate writes; a failure between them would leave a document with no chunks in the Library. `LibraryDao.insert(document, chunks)` is now one `@Transaction` that inserts both and returns the id; the repository builds the chunks with document id 0 and the DAO fills in the real one.
- No new test (making Room fail between the two inserts would need a fake that the minimal-tests rule doesn't justify); existing tests pass and the repository specs, re-anchored, are still all KILLED.
- Files modified: `data/Db.kt`, `data/Repository.kt`, mutation specs.

## [2026-12-17 05:15] FIX-007: decrypt the key off the main thread
- REVIEW-001 P3 #9: `Settings.apiKey` mapped the stored ciphertext to the key on whatever dispatcher the injected scope used; the Keystore calls block (binder calls, and the key's creation on first use), so a Main-bound scope would run them on the UI thread. Added `flowOn(Dispatchers.IO)` before `stateIn`. `saveApiKey` now encrypts in `withContext(Dispatchers.IO)` before the DataStore edit, for the same reason.
- Files modified: `data/Settings.kt`.

## [2026-12-17 05:30] REVIEW-001 closed: foundation cycle
- Every finding is resolved: FIX-002 to FIX-007, one commit each; finding 7 is won't-fix by decision. `review-report-foundation.md` has its final fix status per finding and a Resolution section. All mutation specs re-run after the fixes: fully KILLED (TASK-003's proof spec behaves as designed).
- Hand-off to the screens cycle:
  - The Home key field must trim the key and check its shape on save (backend: `[A-Za-z0-9_-]{16,128}`), so a bad key says "That doesn't look like an ElevenLabs key" instead of being silently not sent and then reading as "ElevenLabs rejected this key".
  - The backend answers 401 for a missing, malformed or rejected key alike: the UI should check whether a key is stored before showing "rejected" (PRD stories 16 and 40).
  - `Settings.apiKey` is null until DataStore's first read; anything that calls the API at cold start should wait for the first value.
  - FIX-004's darker amber gets its visual check in TASK-015.

## [2026-12-17 15:20] TASK-011: container, view model and navigation
- What changed: `ReadoutApp` creates one `AppContainer` (a process-long coroutine scope on `Dispatchers.Default`, `Settings`, the API client reading `settings.apiKey` per request, and the `Repository` on the Room DAO). `ui/ReadoutViewModel` is shared by both screens and for now exposes the Library as a `StateFlow`. `MainActivity` hosts Navigation Compose with type-safe `@Serializable` routes: `Home` and `Library(expand: Long?)`, the id being the document to open expanded after Generate. `HomeScreen` and `LibraryScreen` are placeholders with their top bars (Library button; back arrow), to be filled by TASK-012 to TASK-014.
- Assets (requested at the start of this item): 13 Material Symbols Rounded vector drawables (`ic_expand_mode.xml` held the expand-more chevron and was renamed `ic_expand_more.xml`) and the empty-state illustration, downscaled from the generated 3328 px PNG (1.8 MB) to a 720 px WebP with alpha (41 KB) in `drawable-nodpi` (shown at about 180 dp, so 720 px covers xxxhdpi). Its ink outlines may be faint on the dark theme; checked in TASK-014.
- Device: Pixel 7 Pro over wireless adb. Home -> Library -> back works; the Library reads 0 documents from Room. Lora titles and Work Sans text render.
- Lint: new `UnusedResources` warning for icons that TASK-012 to TASK-014 use. The Compose ktlint rules require a `modifier` parameter on screens; added.
- Files modified: `ReadoutApp.kt`, `MainActivity.kt`, `ui/ReadoutViewModel.kt`, `ui/HomeScreen.kt`, `ui/LibraryScreen.kt` (new), `res/drawable/` (13 icons), `res/drawable-nodpi/library_empty.webp`, `app/build.gradle.kts` (lifecycle compose, navigation).

## [2026-12-17 15:30] TASK-012: Home key section
- What changed: `ReadoutViewModel` gains `KeyStatus` and the key flow. `saveKey` trims the paste and checks the backend's key shape (`[A-Za-z0-9_-]{16,128}`) before storing, so a bad paste says "That doesn't look like an ElevenLabs API key" instead of being silently not sent (REVIEW-001 hand-off). The stored key is re-checked with `/v1/me` whenever it changes, which also covers the null-then-loaded value at cold start. `HomeScreen` shows the key field (hidden by default, show/hide), Save and Clear, a status line ("10,000 credits left", "Key works · credits hidden", or the mapped error), the PRD's trust copy, and a collapsible "Which permissions does the key need?" list.
- Device (Pixel 7 Pro, local backend with the fake ElevenLabs client): the server ran from a scratch folder with `ELEVENLABS_FAKE=1 ELEVENLABS_KEY=` so `backend/.env` (with the real key) was never read; `/v1/me` without a header answered 401, proving no fallback. Checked: fresh install shows "No key saved"; "abc" is refused; a fake key saves and shows 10,000 credits; show/hide and the permissions list work; after force-stop the key decrypts from the Keystore and is re-checked; Clear works. `grep` of the server log and logcat: the key appears only in adbd's record of my own `input text` command.
- Not checked: the restricted-key "credits hidden" line (the default fake has no restricted keys).
- Notes for next developer: at cold start the status reads "No key saved" for a moment before the stored key loads; acceptable. The local fake backend is started from `/private/tmp/.../scratchpad/backend-run` (see the command in this session); it may still be running.
- Files modified: `ui/ReadoutViewModel.kt`, `ui/HomeScreen.kt`, `MainActivity.kt`.

## [2026-12-17 15:45] TASK-013: voice, speed, text and Generate on Home
- What changed: the view model loads the voices once (Retry on failure), keeps voice and speed in Settings, and `generate()` posts the text and hands the new id to the screen, which opens `Library(expand = id)`. Home now has Voice and Speed dropdowns (voice descriptions in the menu), the text field with a live "N chars · ~N credits" line, the PRD's privacy warning, and Generate, which says why it's disabled (blank text; over 10,000 characters, counted in code points like the backend's `len()`; no key; no voices yet). Server errors show under the button with the shared `ApiError` wording.
- Decisions: `HomeScreen` takes the view model and collects its own state, instead of a dozen parameters and callbacks; screens are the only composables that see the view model. `ExposedDropdownMenu` (a member of the box scope) is reported unresolved by Kotlin 2.4.21 against material3 1.5.0 even though `javap` shows it in the jar; `DropdownMenu` with `Modifier.exposedDropdownSize()` does the same job.
- Device (Pixel 7 Pro, fake backend): no-key reason shown; estimate updates; Daniel and 1.5× survive a force-stop; Generate opened the Library on the new document ("1 documents (open: 1)" on the placeholder); with `adb reverse` removed, "Can't reach the Readout server." The 10,000-character limit was not typed on the device.
- Files modified: `ui/ReadoutViewModel.kt`, `ui/HomeScreen.kt`, `MainActivity.kt`.

## [2026-12-17 16:05] TASK-014: Library screen
- What changed: `LibraryScreen` lists documents newest first as cards: the Lora title, "N chunks · ~X cr to play · Y spent" (`uncachedCredits`, `spentCredits`), the variant chip, Play all (disabled until the playback cycle), delete behind a confirm dialog ("It is removed from this device. Audio cached on the server is not affected."), and show/hide chunks; the document Generate just made opens expanded. Each chunk row shows its number, first line, status line and a (disabled) play button, and tapping it reveals what text preparation produced ("Spoken as"). The empty state uses the illustration.
- Device (Pixel 7 Pro, fake backend): a four-paragraph text became 3 chunks (the short title merges into the first, as the backend's 200-character minimum intends); the spoken text reads "twenty nineteen", "one thousand", "O of n log n"; deleting the second document left the first; the empty state looks right in both themes, and the illustration's ink outlines read fine on espresso, so no backing circle.
- Fixed while checking: "1 chunks"; a not-fetched row repeated its size (its estimate already is its size); dark-mode cards were darker than the page because Material 3's `surfaceContainerLowest` is the darkest tone in dark schemes, so cards now use `surfaceContainerLow`, set to white in Paper and `#201B16` in Warm night (text on it 8.25:1 to 13.75:1).
- Mishap: one test script pressed Back on Home and closed the app; the maintainer asked whether it crashed. Logcat's crash buffer had nothing from Readout; the close was a normal task close. Scripts now press Back only when the keyboard is showing.
- Files modified: `ui/LibraryScreen.kt`, `ui/ReadoutViewModel.kt` (deleteDocument), `ui/Theme.kt` (surfaceContainerLow), `MainActivity.kt`.

## [2026-12-17 16:40] TASK-015: screens device run
- Setup: the backend ran from a scratch folder with `ELEVENLABS_FAKE=1 ELEVENLABS_KEY=` (so `backend/.env` and its real key were never loaded; no credits); each device used `adb reverse tcp:8000 tcp:8000`. The emulator image (`system-images;android-36;google_apis;arm64-v8a`) was installed with `sdkmanager`, and the AVD `readout-test` (pixel_7 profile) created with `avdmanager`. Its first boot failed: "Not enough space to create userdata partition. Available: 8459 MB, need 12288 MB"; the AVD's `disk.dataPartition.size` is now 4G. The Mac has about 8 GB free.
- A script drove each device through the same ten checks (uiautomator dump + `input`): fresh install shows no key; a malformed key is refused; a fake key saves and `/v1/me` shows 10,000 credits; voice Daniel and speed 1.5×; live estimate; Generate opens the Library on the new document, expanded; tapping a chunk shows its spoken text; screenshots light and dark; after a force-stop the voice, speed and key come back (Keystore decrypt and re-check); delete via the dialog leaves the empty state.
- Results: Pixel 7 Pro (Android 17) 10/10. Poco X3 (Android 12) 10/10. HONOR Pad X9 (Android 13, landscape) 10/10 once the script scrolled from outside the text field (its swipe had scrolled the field itself). Emulator 9/10 scripted; the failing "voice and speed persist" check passed by hand: they appear about 4 s after launch, when the voice list arrives, and the script looked at 4 s.
- Observations: the A/B split shows up across installs (the Poco got `api`, whose spoken text leaves "2024" for ElevenLabs to normalise; the others `rules`); the darker amber (FIX-004) reads well; the tablet layout simply stretches, which the PRD accepts; the HONOR keyboard autocorrected "LazyColumn" to "Last column" while the script typed (keyboard, not app). No crash on any device.
- No FIX items: nothing broken.

## [2026-12-17 17:00] REVIEW-002 findings; FIX-008: the key stays out of saved state
- REVIEW-002 (readout-code-reviewer, base 4c01f37, report `review-report-screens.md`): PASS-WITH-FIXES, 0 P0, 0 P1, 2 P2, 6 P3. CI on draft PR 6 passed. Every claim checked against the code. Maintainer decisions (2026-12-17, "all recommended"): FIX-008 key field (#1), FIX-009 tidy-ups (#3, #4), FIX-010 navigation from state (#2), FIX-011 Retry re-checks the key (#5), FIX-012 eager Library (#6), FIX-013 the blank-text hint (#7), FIX-014 no backup (#8).
- FIX-008 root cause (P2): the key field's text was `rememberSaveable`, so the decrypted key would be written in plaintext into the saved-state Bundle, which Android keeps outside the app process. It bought nothing: `LaunchedEffect(storedKey)` refills the field on every recreation. Now `remember`. Device: masked key present after launch and after a rotation (Pixel 7 Pro).

## [2026-12-17 17:10] FIX-009: tidy-ups from the screens review
- REVIEW-002 #3 and #4: three expressions ktlint had wrapped across several lines (the message colour on Home, the delete lambda and the card summary in the Library) are one line each, building the same text; a comment explains why the voice and speed menus use `DropdownMenu` with `exposedDropdownSize()`. No behaviour change.

## [2026-12-17 17:25] FIX-010: open the new document from state
- Root cause (REVIEW-002 #2, P2): `generate(text, voiceId, onCreated)` ran `onCreated` from a `viewModelScope` coroutine. The callback closed over the Activity's `NavController`; a rotation during the POST (seconds on a Cloud Run cold start) would navigate a dead controller and keep the old Activity alive until the call returned.
- Fix: the view model publishes the new id as `created: StateFlow<Long?>`; `HomeScreen` reacts in a `LaunchedEffect(created)`, clears it with `openedCreated()` and navigates, through `rememberUpdatedState` so the newest callback is used. A recreated screen sees the pending id and navigates once.
- Device: Generate tapped and the Pixel rotated in the same command; the Library opened on the new document, expanded; one Back returned Home.
- Files modified: `ui/ReadoutViewModel.kt`, `ui/HomeScreen.kt`.

## [2026-12-17 17:35] FIX-011: Retry re-checks the key too
- REVIEW-002 #5: a key check that failed at launch (server unreachable) stayed failed for the session: Save was disabled because the key hadn't changed, and Retry only reloaded voices and only showed when the voice list was empty. `refresh()` now reloads the voices and re-checks a stored key, and Retry shows whenever Home has an error or the key status is a problem.
- Device: launched with `adb reverse` removed, both the key line and Home said "Can't reach the Readout server."; after restoring it, Retry brought "10,000 credits left" and the voices.
- Files modified: `ui/ReadoutViewModel.kt`, `ui/HomeScreen.kt`.

## [2026-12-17 17:45] FIX-012: the Library loads before it opens
- REVIEW-002 #6: `library` used `WhileSubscribed`, so its first collector (the Library screen) saw the `emptyList()` initial value and flashed "Nothing here yet" before Room answered. It is now `SharingStarted.Eagerly`: the view model starts with Home, so the list is ready before the Library opens.
- Device: a screenshot taken 150 ms after tapping Library (mid-transition) already shows the document card.
- Files modified: `ui/ReadoutViewModel.kt`.

## [2026-12-17 17:50] FIX-013: the blank-text hint shows
- REVIEW-002 #7: the message under Generate was `error ?: blocker.takeIf { text.isNotBlank() }`, so the "Paste some text to narrate." blocker could never appear; a first-time user saw a disabled button with no reason. Now `error ?: blocker`. Device: the hint shows under Generate with an empty text field (Pixel 7 Pro).
- Files modified: `ui/HomeScreen.kt`.

## [2026-12-17 18:05] FIX-014: app data stays on the device
- REVIEW-002 #8: backups were on by default, so Android Auto Backup (and device-to-device transfer) would copy the DataStore file holding the encrypted key. It can't be decrypted elsewhere, since the Keystore key never leaves the device, but the trust copy says "Stored only on this device". Now `android:allowBackup="false"` for Android 11 and older, plus `dataExtractionRules` that exclude every domain from cloud backup and device transfer for Android 12+, where `allowBackup` alone no longer stops a device transfer. Lint's `DataExtractionRules` suggestion (add `fullBackupContent`) is moot with backup off, so it is ignored with a comment.
- Device: `dumpsys package` on the Pixel no longer lists `ALLOW_BACKUP`; the app opens with its stored key.
- Note: one build failed with "Number of loaded files in snapshots differs" in `kspDebugKotlin`, a stale KSP incremental snapshot; `./gradlew clean` fixed it.
- Files modified: `AndroidManifest.xml`, `res/xml/data_extraction_rules.xml` (new).

## [2026-12-17 18:15] REVIEW-002 closed: screens cycle
- All eight findings fixed (FIX-008 to FIX-014, one commit each); `review-report-screens.md` shows the fix per finding and a Resolution section.
- Hand-off to the playback cycle: the Library's Play all and chunk play buttons are in place but disabled; `consentForPlayAll()`, `statusLine` and `recordChunkResult` are ready to be wired. The fake backend's audio is a bundled one-second MP3, so playback checks will hear short clips. The local fake backend runs from the scratchpad (`ELEVENLABS_FAKE=1 ELEVENLABS_KEY=`), never from `backend/` with its `.env`.

## [2026-12-17 19:40] FIX-015: the text field stays above the keyboard
- Reported by the maintainer: tapping the text field scrolled it above the keyboard, then every keystroke flicked the layout back to the top and back.
- Reproduced on the Pixel by reading the field's bounds: after the tap the whole window panned up about 640 px; after the first keystroke it snapped back, leaving the field's lower part behind the keyboard. Cause: with edge-to-edge drawing and nothing in the layout consuming the IME inset, Compose's scroll area still spanned the whole screen, so bring-into-view saw nothing to do and the system fell back to panning the window, which each recomposition reset.
- Fix: `Modifier.imePadding()` on Home's scrolling column (the keyboard shrinks the scroll area, and the focused field is scrolled into view by Compose) and `windowSoftInputMode="adjustResize"` on `MainActivity` (no window pan). Re-measured: the field stays at y 876-1688 above the keyboard (top at 1772) through five words and line breaks; the top bar stays.
- Files modified: `ui/HomeScreen.kt`, `AndroidManifest.xml`.

## [2026-12-17 20:35] TASK-016: playback service and player connection
- What changed: `PlaybackService` (a `MediaSessionService`) owns one ExoPlayer with speech audio attributes, audio focus handling on, and pause-on-becoming-noisy; its session activity opens the app from the notification. Media3's default notification and foreground handling are used as is. `PlayerConnection` on the UI side connects a `MediaController` and exposes `nowPlaying` (the loaded chunk's hash) and `playing` (wanted and not finished, so buffering shows Pause). `toggle(hash, title)` plays a chunk from `<BASE_URL>/v1/chunks/<hash>.mp3`, or pauses/resumes the one already loaded. The Library's chunk play buttons are now live and show Pause on the playing chunk.
- Why the URL is built from the hash: the manifest's `url` is always `/v1/chunks/<hash>.mp3` (backend `documents.py`), and the Chunk entity stores the hash, so no schema change was needed.
- Device check (Pixel 7 Pro, fake backend): the chunk was warmed in the server cache with curl first (a `rules`-variant install id, since the variant changes the hash), because no key header is sent until TASK-017. Tapping play: BUFFERING, then PLAYING, ended at 1,055 ms. `dumpsys activity services` shows `isForeground=true types=0x2` (mediaPlayback) and a `MediaStyle` notification titled "Playback check one · 1". `cmd media_session dispatch pause` (the same route as the notification and headphone buttons) paused at 87 ms; the row's button read "Play chunk 1" again; `dispatch play` resumed it to the end. No errors in Logcat.
- Not wired yet (later items): playback speed (the session played at 1.0 with 1.5× chosen; TASK-018), the key header and response headers (TASK-017), Play all and the queue (TASK-018/019).
- Files modified: `app/build.gradle.kts`, `AndroidManifest.xml`, `playback/PlaybackService.kt` (new), `playback/PlayerConnection.kt` (new), `ui/ReadoutViewModel.kt`, `ui/LibraryScreen.kt`, `MainActivity.kt`.
