# screens — Review Report
2026-12-17 · Base ref `4c01f37` (main after the foundation merge) · `git diff 4c01f37..HEAD` on `android-app/screens` (commits ce68a5a, 090743c, 83dffbf, e8210a1: 26 files, +993/-30, of which 5 Kotlin files, 13 vector drawables, 1 WebP, build.gradle.kts, Theme.kt, doc wording) plus the working tree (TASK-015's kanban/progress notes only).

## Verdict: PASS-WITH-FIXES

## Resolution
All eight findings are fixed (2026-12-17); the maintainer accepted every recommendation. FIX-008 (key out of saved state), FIX-009 (tidy-ups), FIX-010 (navigation from state, rotation-safe), FIX-011 (Retry re-checks the key), FIX-012 (eager Library), FIX-013 (blank-text hint), FIX-014 (no backup or device transfer), one commit each, each checked on the Pixel 7 Pro. After the review the maintainer found one more issue on a phone (typing made Home jump between the field and the top); fixed as FIX-015 in 87c41ee.

No P0 or P1. Hard rules hold: the trust copy, the permissions list and the privacy warning match the PRD word for word and match what the code does; Generate only calls `POST /v1/documents`; the key is never logged and never shown except through the show toggle; all three REVIEW-001 hand-off items are handled (trim and shape check in `saveKey`; Generate is blocked while no key is stored, so a 401 from it can't mean "missing"; the key check only runs once `storedKey` turns non-null). One P2 fixed in the working tree (the key sat in the saved-state Bundle in plaintext), one P2 and four P3s left for the maintainer.

## Findings
| # | Severity | Category | Location (file:line) | Finding | Fix status |
|---|----------|----------|----------------------|---------|------------|
| 1 | P2 | A2 keys / C | `ui/HomeScreen.kt:237` (was `:241`) | The key field's text used `rememberSaveable`, so the decrypted key went into the Activity's saved-state Bundle in plaintext, which leaves the process for system_server. It also did nothing: `LaunchedEffect(storedKey)` overwrites the field from the stored key whenever the screen is recreated. | fixed as FIX-008 in bbdcef4 |
| 2 | P2 | C correctness | `ui/ReadoutViewModel.kt:101-118`, `MainActivity.kt:43` | `generate()` passes a UI callback (`onOpenDocument`, which holds the Activity's `NavController`) into a `viewModelScope` coroutine. If the device rotates while the POST is in flight (a Cloud Run cold start can take seconds), the callback navigates the destroyed Activity's controller. The new screen stays on Home, and the old Activity is leaked until the call returns. The document is still created. | fixed as FIX-010 in 10e1283 (the created id is state the screen opens) |
| 3 | P3 | E readability | `ui/HomeScreen.kt:141-148`, `ui/LibraryScreen.kt:88-91, 137-140` | ktlint wrapped three expressions into hard-to-scan shapes (`if (error !=\n null\n)`, a lambda split over three lines, a string template broken inside `format(...)`). | fixed as FIX-009 in 0cb8d92 |
| 4 | P3 | E readability | `ui/HomeScreen.kt:203` | There was no comment explaining why `DropdownMenu` + `exposedDropdownSize()` is used instead of `ExposedDropdownMenu`. A reader would take it for a mistake. The choice itself is sound: same behaviour, and the reason is recorded in progress.md. | fixed as FIX-009 in 0cb8d92 |
| 5 | P3 | C / UX | `ui/ReadoutViewModel.kt:62-64` | The key is checked only when it changes. If `/v1/me` fails transiently (backend unreachable at launch), the status keeps saying "Can't reach the Readout server." for the rest of the session. Save is disabled because the input equals the stored key, and Retry only reloads voices. | fixed as FIX-011 in 312c710 (Retry re-checks the key) |
| 6 | P3 | D / UX | `ui/ReadoutViewModel.kt:37-38` | `library` uses `WhileSubscribed` starting from `emptyList()`. Opening the Library for the first time renders the empty state ("Nothing here yet") until Room's first emission. After Generate, the first frame can show the old list without the new card. | fixed as FIX-012 in 42d11b2 |
| 7 | P3 | E dead copy | `ui/HomeScreen.kt:109-111, 136` | "Paste some text to narrate." is never shown, because `blocker.takeIf { text.isNotBlank() }` drops it. The branch only serves to disable the button. | fixed as FIX-013 in 9382a73 |
| 8 | P3 | A7 copy (outside the diff) | `AndroidManifest.xml` | `allowBackup` defaults to true, so the DataStore file with the sealed key goes into Android Auto Backup. This is harmless: the Keystore key never leaves the device, so a restore decrypts to null and reads as "No key saved". Excluding the settings file from backup would make "Stored only on this device" literally true of the ciphertext too. | fixed as FIX-014 in 45bd751 (allowBackup off plus data extraction rules for Android 12+) |

### 1 (P2, fixed): key in the saved-state Bundle
`var input by rememberSaveable { mutableStateOf("") }` in `KeySection`, followed by `LaunchedEffect(storedKey) { input = storedKey.orEmpty() }`. When the field held the decrypted key (whenever one is stored), `rememberSaveable` wrote it into `onSaveInstanceState`. That Bundle is sent over binder to the ActivityManager and kept there across process death. This conflicts with hard rule 2 and with the copy "Stored only on this device, encrypted with Android Keystore". The saveable state also had no effect: on any recreation (rotation, coming back from Library, process death) the `LaunchedEffect` enters composition again and overwrites `input` with `storedKey.orEmpty()`. Fix: `remember`, with a two-line comment saying why. The behaviour is unchanged.

### 2 (P2, suggested): Generate's navigation callback outlives the Activity
The view model holds a lambda that captures `navController`. After a configuration change, `onCreated(id)` runs against the old `NavHostController`, so the new Activity never navigates. The usual fix is to expose the result as state and have the screen act on it:
```kotlin
// ReadoutViewModel
private val _created = MutableStateFlow<Long?>(null)
val created: StateFlow<Long?> = _created.asStateFlow()
fun generate(text: String, voiceId: String) { /* ... */ _created.value = container.repository.createDocument(text, voiceId) /* ... */ }
fun createdHandled() { _created.value = null }

// HomeScreen
val created by model.created.collectAsStateWithLifecycle()
LaunchedEffect(created) { created?.let { onOpenDocument(it); model.createdHandled() } }
```
This adds about 6 lines. Rotating during Generate is the case to check on a device. It wasn't part of TASK-015's script.

## Auto-fixes applied (working tree at review time; committed as FIX-008 and FIX-009)
- `android/app/src/main/java/dev/ehsanfahad/readout/ui/HomeScreen.kt`: the key field's text uses `remember` instead of `rememberSaveable`, with a comment (finding 1). The message colour is now one line (`color = if (error != null) colors.error else colors.onSurfaceVariant`) (finding 3). A two-line comment explains the `DropdownMenu` + `exposedDropdownSize()` choice (finding 4).
- `android/app/src/main/java/dev/ehsanfahad/readout/ui/LibraryScreen.kt`: `onDelete = { deleting = id }` is now on one line, and the card's summary is built from `chunks`/`toPlay`/`spent` locals into `"$chunks · ~$toPlay cr to play · $spent spent"` (finding 3). The text shown is identical, including "1 chunk".
- After the fixes: `spotlessCheck`, `assembleDebug`, `lintDebug` and `testDebugUnitTest` all pass. These edits are UI only, so a quick device look at Home and the Library is enough (no test covers them, per the PRD).

## Left for the maintainer
- **#2**: the state-based navigation patch above.
- **#5**: also re-check the key from the Retry path. For example, `fun retry() { loadVoices(); storedKey.value?.let { viewModelScope.launch { checkKey() } } }`, with the Retry button shown when `voices.isEmpty() && error != null || keyStatus is KeyStatus.Problem`. Alternatively, re-check in `saveKey` even when the key is unchanged, and enable Save while the status is a Problem.
- **#6**: `stateIn(viewModelScope, SharingStarted.Eagerly, emptyList())`. The view model already lives as long as the Activity, and the Room observation is cheap. The list is then loaded before the Library opens and already contains the document Generate just made. Alternatively, start from `null` and show nothing until the first emission.
- **#7**: either show the blank-text reason (drop the `takeIf`, so "Paste some text to narrate." shows on a fresh screen), or return a plain marker for the blank case. The PRD's edge cases say "Generate is disabled with the reason shown".
- **#8**: `android:dataExtractionRules`/`fullBackupContent` excluding `datastore/settings.preferences_pb` (or `allowBackup="false"`). This is optional, since the copy is already true in substance.
- Not findings, judged as asked: (a) screens taking the view model directly is fine at this size. Only the two screen composables see it, and every child composable is stateless. (b) Swapping `ExposedDropdownMenu` for `DropdownMenu` + `exposedDropdownSize()` keeps the anchor sizing and the read-only anchor type, so it's acceptable and now has a comment. (c) Tests: the PRD keeps the view model and composables untested. The only logic here that could fail silently is `KEY_SHAPE` mirroring `backend/app/keys.py`. A mismatch would either refuse real keys (visible at once) or let a malformed key through, which the server would then report as "rejected". The device run's "abc is refused" check plus the comment pointing at keys.py are enough, so no test is requested. (d) Lint's `UnusedResources` for `ic_close`, `ic_pause` and `ic_graphic_eq` is expected: they are for the playback cycle.

## Checks run
- `./gradlew testDebugUnitTest lintDebug spotlessCheck assembleDebug` (JDK 17) before and after the fixes passed both times. Unit tests: 23/23 (ApiError 5, Credits 5, KeyVault 5, Repository 7, BuildConfig 1). Lint: no errors. The warnings are only version-update notices, `OldTargetApi`, `MissingApplicationIcon` (polish cycle) and the 3 unused playback icons.
- `git grep -nE 'sk_[A-Za-z0-9]{20,}' -- android`: one hit, the fake fixture key in `KeyVaultTest.kt`. `git grep -n 'Log\.|println' -- android/app/src/main`: no hits, so the app logs nothing.
- Copy checked against the PRD "Copy" section: the key trust copy, the permissions list ("Text to Speech: Access (required)", "Administration → User: Access (optional; ...)", "Nothing else is needed", credit-limit suggestion) and the privacy warning all match word for word. Leftover "User read" wording appears only in historical kanban text and in the quoted ElevenLabs API message (`user_read`), which is correct.
- Backend cross-check: `textprep.py` caps `len(text)` (code points) at 10,000 on the raw text, which matches `codePointCount` in the Generate blocker. `keys.py` returns 401 for a missing or malformed header, and the app sends neither (shape-checked on save, Generate blocked without a key).
