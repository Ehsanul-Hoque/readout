# foundation — Review Report
2026-12-17 · Base ref: `bf9c5d0` (main before the cycle) · Covered: `bf9c5d0..b45a0de` (11 commits, 54 files, +3449/−736, most of the deletions are kanban reformatting) plus the working tree (only the kanban bookkeeping for FIX-001 when the review started).

## Verdict: BLOCKED (at review time)

## Resolution
All findings are resolved (2026-12-17). The maintainer accepted every recommendation: FIX-002 (key header, P1), FIX-003 (re-post status from the server, P1), FIX-004 (amber contrast, P2), FIX-005 (wording: #5, #6, #8, and #7 kept with a comment), FIX-006 (one transaction for a new document), FIX-007 (Keystore work off the main thread). Each fix is its own commit; every mutation spec was re-run and is fully KILLED. The cycle is unblocked. The note on the Home key field (trim and check the key's shape on save) and the cold-start `apiKey` null are carried into the screens cycle (TASK-012).

One P1 is still open and needs a maintainer decision (finding 2: a re-post keeps "cached" or "fresh" on chunks the server says are no longer cached). The other P1 (finding 1: the key leaking into a crash) is fixed in the working tree. Both P1s can be closed quickly. Finding 2 closes with the patch below, or with a PRD note that the playback item asks for consent again after a re-post.

## Findings
| # | Severity | Category | Location (file:line) | Finding | Fix status |
|---|----------|----------|----------------------|---------|------------|
| 1 | P1 | A2 keys / C | `android/app/src/main/java/dev/ehsanfahad/readout/data/Api.kt:97` | A stored key containing a newline, a space at either end or a non-ASCII character makes OkHttp throw `IllegalArgumentException` on the dispatcher thread, and **the exception message contains the full key**. The exception is uncaught, so the app crashes and the key ends up in logcat and in any crash report. | fixed as FIX-002 in 3914357 |
| 2 | P1 | A3 consent / C | `android/app/src/main/java/dev/ehsanfahad/readout/data/Repository.kt:76-81` | `repost` copies the old status onto every unchanged hash even when the new manifest says `cached: false`. After the 90-day expiry the audio is usually gone too, so chunks the app still shows as CACHED or FRESH will be generated again. Play all would then spend credits it never asked consent for. | fixed as FIX-003 in 09767b1 (maintainer decision 2026-12-17: status from the server, credits kept) |
| 3 | P2 | D/E (a11y, comment) | `android/app/src/main/java/dev/ehsanfahad/readout/ui/Theme.kt:17,21` | The comment says every text colour has 4.5:1 contrast. That is false in the light theme: amber `primary` `#B45309` measures 4.42 on `surfaceContainer`, 4.23 on `surfaceContainerHigh`/`surfaceVariant` and 4.05 on `surfaceContainerHighest`. In M3, AlertDialog (High) and filled Card (Highest) both put `primary` text buttons on those surfaces. | fixed as FIX-004 in 948038c (#A34A07) |
| 4 | P3 | C | `android/app/src/main/java/dev/ehsanfahad/readout/data/Repository.kt:27-40` | `createDocument` inserts the document and its chunks as two separate writes. The Library flow can emit the new document with 0 chunks, and if the chunk insert fails the document is left orphaned. `replace` already does the same kind of work in one transaction. | fixed as FIX-006 in 51aaced |
| 5 | P3 | E | `android/app/src/main/java/dev/ehsanfahad/readout/data/Api.kt:127-137` | ktlint had wrapped the `RateLimited` message `if` across 9 lines (`retryAfterSeconds ==` / `null`), which made it hard to read. | fixed as FIX-005 in 245b602 |
| 6 | P3 | G | `android/app/src/main/java/dev/ehsanfahad/readout/data/Credits.kt:3` | The comment said "Estimates are upper bounds". That holds for the manifest (spoken characters) but not for `estimateCredits`, which counts the typed text. Text preparation can make the spoken text longer, for example by reading numbers out as words. | fixed as FIX-005 in 245b602 |
| 7 | P3 | F (minimal tests) | `android/app/src/test/java/dev/ehsanfahad/readout/BuildConfigTest.kt` | This test asserts a literal from `build.gradle.kts`. The PRD's rule ("no test for something the build already guarantees") says not to write tests like this. It only exists as the target for TASK-003's demo of the mutation script. | won't fix (maintainer decision, 2026-12-17): kept as the mutation script's proof fixture, with a comment (FIX-005, 245b602) |
| 8 | P3 | G | `android/app/src/test/java/dev/ehsanfahad/readout/data/RepositoryTest.kt:178` | `deletingADocumentRemovesItAndItsChunks` only checks that the library is empty, so the chunk deletion is never checked. The cascade itself does work: the generated `ReadoutDb_Impl.kt:53` sets `PRAGMA foreign_keys = ON`. | fixed as FIX-005 in 245b602 (renamed deletingADocumentRemovesItFromTheLibrary) |
| 9 | P3 | D | `android/app/src/main/java/dev/ehsanfahad/readout/data/Settings.kt:27-30` | The decryption, and the Keystore key creation on first use (the `lazy vaultKey`), run on the dispatcher of the injected `scope`. If AppContainer passes a Main-bound scope, these Keystore binder calls run on the main thread. | fixed as FIX-007 in e64a61c (reading and saving the key switch to Dispatchers.IO) |

### 1. A malformed stored key crashes the app with the key in the message (P1, fixed)
**Evidence.** Two temporary probe tests ran and were then deleted:
- `Request.Builder().header(KEY_HEADER, "sk_secretvalue123456\n")` throws `Unexpected char 0x0a at 20 in X-ElevenLabs-Key value: sk_secretvalue123456\n`. OkHttp only redacts `Authorization`, `Cookie` and similar headers, not custom ones.
- When `createApi(...) { "sk_secretvalue123456\n" }.voices()` runs, the caller gets `IOException("canceled due to …IllegalArgumentException: … value: sk_secretvalue123456\n")`, which maps to `Unreachable`. The original exception is also rethrown **uncaught on the "OkHttp Dispatcher" thread**, and on Android that crashes the process with a FATAL EXCEPTION line in logcat that shows the key.

**Why it is reachable.** A key pasted from a password manager or an email often ends in a newline or a space. Nothing in the cycle trims it: `Settings.saveApiKey` stores whatever it is given.

**Fix applied.** The interceptor now sends `key()?.trim()`, and only when every character is printable ASCII (`' '..'~'`). A key that can't be a header value is not sent, so the server answers 401 instead of the app crashing. The KDoc explains why. The new test `RepositoryTest.aPastedKeyIsSentTrimmedAndOneThatIsNoValidHeaderIsNotSent` failed before the fix (the IOException above) and passes after it. Both new mutations were KILLED: "not trimmed" and "unsendable key still sent". TASK-009's spec still kills its interceptor mutations (see Checks run).

**Still to do (screens cycle).** The Home key field should also trim on save and reject anything outside the backend's shape (`[A-Za-z0-9_-]{16,128}`, `backend/app/keys.py:15`). The user then gets "That doesn't look like an ElevenLabs key" instead of a 401 that reads "ElevenLabs rejected this key".

### 2. A re-post keeps "cached" or "fresh" on chunks the server says are not cached (P1, open)
**Code.** `known[chunk.hash]?.let { chunk.copy(status = it.status, credits = it.credits) } ?: chunk` throws away the server's current `cached` flag for every hash the app already knew.

**When it happens.** The re-post runs after a 404, which means the chunk's spec expired (R2 lifecycle, 90 days; design doc line 107). `put_spec` rewrites a spec on every POST, but a chunk's audio is written only once, at its first miss. So by the time a spec has expired, the audio has usually expired too, and the new manifest says `cached: false`. The app still holds `CACHED` or `FRESH`. Then:
- `consentForPlayAll()` counts only `NOT_FETCHED` chunks, so it finds nothing to confirm (or less than the real cost);
- playback continues after the re-post, as PRD story 42 says it should, and every one of those chunks is a paid miss.

That breaks hard rule 3: credits spent without consent. The PRD says "a chunk whose hash is unchanged keeps its status and credits", so the code follows its spec. The problem is in the spec, which is why this needs a decision and was not auto-fixed. The repost test (`RepositoryTest.kt:135`) also locks in the current behaviour (`"aaaa" to false` stays FRESH).

**Suggested patch (option A, keeps the spent history).** Trust the server for the status and keep what was paid:
```kotlin
// Repository.repost
known[chunk.hash]?.let { old ->
    if (fresh.cached) chunk.copy(status = old.status, credits = old.credits) else chunk.copy(credits = old.credits)
} ?: chunk
// Credits.kt: spent no longer depends on status
val DocumentWithChunks.spentCredits: Int get() = chunks.sumOf { it.credits }
```
`CACHED` chunks always hold 0 credits (`recordCached` sets 0), so `spentCredits` gives the same totals as today. In the repost test, `"aaaa"` should be expected to become `NOT_FETCHED` with 100 credits, or the manifest should mark it `cached`.

**Option B.** Keep the code and record in the PRD that the playback item's 404 handler runs `consentForPlayAll()` again after the re-post and asks before continuing. That alone is not enough: the stale statuses would still hide the cost from that check. So option A is needed either way. Option B is about when the question is asked.

### 3. The theme's contrast claim fails on M3's container surfaces (P2)
Measured with the WCAG formula:
- `#B45309` scores 4.42 on `#F6F0E3`, 4.23 on `#F3EBDA` and 4.05 on `#EFE6D3`;
- every dark pair and every `error` pair passes (the lowest is `#B91C1C` on `#EFE6D3` at 5.22).

progress.md (TASK-005) checks the cream and white backgrounds only. Two ways to fix it:
- change light `primary` to `#A34A07`, which measures 4.78 on Highest, 5.00 on High and 5.93 on white and keeps the amber look;
- or keep the colour and change the comment to name the surfaces it holds on, and avoid filled Cards and AlertDialogs.

This is a visual choice, so it is left to you.

## Auto-fixes applied (working tree at review time; committed as FIX-002 and FIX-005)
- `android/app/src/main/java/dev/ehsanfahad/readout/data/Api.kt`: the interceptor trims the key and skips keys that can't be header values (finding 1), with an updated KDoc. The `RateLimited` message is now on one line: `"Too many requests; try again ${retryAfterSeconds?.let { "in $it s" } ?: "shortly"}."`. The output is the same text as before (finding 5).
- `android/app/src/test/java/dev/ehsanfahad/readout/data/RepositoryTest.kt`: new test `aPastedKeyIsSentTrimmedAndOneThatIsNoValidHeaderIsNotSent` (finding 1).
- `android/app/src/main/java/dev/ehsanfahad/readout/data/Credits.kt`: corrected the header comment and the `estimateCredits` KDoc (finding 6).
- Mutation specs are unchanged. The anchors that moved (TASK-006 lines 178/179 → 171/172, TASK-009 line 98 → 99, TASK-010 lines 26/27 → 29/30) are followed automatically. Run `--update` when you commit if you want the specs to record the new lines.

## Left for the maintainer
- **#2:** option A above, plus updating the PRD's re-post sentence and the repost test.
- **#3:** pick the new primary colour, or correct the comment.
- **#4:** one transaction for creating a document, the same pattern as `replace`:
  ```kotlin
  @Transaction
  suspend fun insert(document: Document, chunks: (Long) -> List<Chunk>): Long = insert(document).also { insert(chunks(it)) }
  // Repository: val id = dao.insert(Document(...)) { id -> manifest.chunks.map { it.toChunk(id) } }
  ```
- **#7:** delete `BuildConfigTest.kt`. Either keep `mutations/TASK-003.json` as a historical record, noting that its target is gone, or point it at `ApiErrorTest`.
- **#8:** rename the test to `deletingADocumentRemovesItFromTheLibrary`, which is what it checks. Deleted chunks can't reach the UI, so a test for them isn't needed.
- **#9:** `store.data.map { … }.flowOn(Dispatchers.IO).stateIn(scope, SharingStarted.Eagerly, null)`, or state in the `Settings` KDoc that `scope` must not be Main-bound.
- **Note for the screens and playback items (not a finding):** the backend sends 401 for a missing key, a malformed key and a rejected key. `ApiError.KeyRejected` reads "ElevenLabs rejected this key." So the UI has to check whether a key is stored before it shows that message (PRD stories 16 and 40). Also, `Settings.apiKey` starts as `null` until DataStore's first read, so a request sent right at cold start could go out without the key.

## Checks run
- `./gradlew testDebugUnitTest lintDebug spotlessCheck assembleDebug` (JDK 17) on HEAD: BUILD SUCCESSFUL, 22 tests passing.
- After the fixes: `./gradlew clean testDebugUnitTest lintDebug spotlessCheck assembleDebug`: BUILD SUCCESSFUL in 38 s. 23 tests (BuildConfig 1, ApiError 5, Credits 5, KeyVault 5, Repository 7), 0 failures. Lint: 0 errors and 10 warnings, the same 10 that progress.md lists (newer versions available, `OldTargetApi`, `MissingApplicationIcon`). Spotless is clean.
- The new test failed before the fix (`IOException … Caused by IllegalArgumentException at -HeadersCommon.kt:157`) and passes after it.
- `mutate-android.py` with a scratch spec for the fix: 2/2 KILLED, every file restored byte for byte.
- `mutate-android.py --dry-run` on TASK-006/007/009/010 and FIX-001: every mutation placed (10/5/16/6/1), and the moved anchors were followed.
- `mutate-android.py` on TASK-009 after the fix: 16/16 KILLED, every file restored byte for byte. Both interceptor mutations are now also killed by the new test.
- Probe tests showing the OkHttp header exception and the uncaught dispatcher rethrow, with the key in the message. They were temporary and have been deleted.
- `git grep -nE 'sk_[A-Za-z0-9]{20,}|xi-api-key'`: the only new match is the dummy `sk_0123456789abcdef…` in `KeyVaultTest.kt:14`, a test fixture. The other matches are earlier docs and history. `git ls-files` shows no `.env`, `local.properties` or keystore. The CI workflow has `permissions: contents: read` and no secrets.
- `git grep -nE "Log\.|println|printStackTrace" -- android/app/src/main`: no matches, so nothing is logged.
- Contract check against `backend/app/documents.py`, `main.py`, `keys.py` and `eleven.py`: the DTOs match the manifest, voices, `/v1/config` and `/v1/me` (`remaining_credits` and `resets_at` can be null). Status mapping covers 400/401/402/404/413/422/429 (with `Retry-After` in whole seconds, `math.ceil`)/502. A 416 falls through to `Unexpected`, which is fine because Media3 handles Range.
- Contrast: WCAG ratios computed for every colour pair in `Theme.kt` that finding 3 discusses.
