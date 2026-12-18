# about — Review Report
2026-12-19 · Base ref `d86c631` (main after the polish merge) · `git diff d86c631...HEAD` on `android-app/about` (2 commits, 5bb90cf plan + 9e63afe feature: 7 files, +207/-2; app code is the new `ui/AboutScreen.kt` and `res/drawable/ic_info.xml`, plus `MainActivity.kt`, `ui/HomeScreen.kt`, `android/README.md`, and the PRD and kanban), plus the working tree (kanban.json and progress.md notes only).

## Verdict: PASS-WITH-FIXES

No P0 or P1. The privacy claims hold against the code. Three P2s are copy accuracy: the credit rate, text being stored as well as audio, and the 90-day retention, which is a hosting plan that no code enforces yet. Three P3s are wording. The only auto-fix joins a string literal that had been split in an odd place; the text is unchanged.

**Claims checked and true:**
- **Key stored encrypted on this phone.** `data/KeyVault.kt:13-40` uses AES-256-GCM with a non-exportable Android Keystore key, and only the ciphertext is written.
- **Sent only to the Readout server.** `data/Api.kt:106-119` adds `X-ElevenLabs-Key` only when the scheme, host and port match the server's.
- **The server never saves or logs the key.** `backend/app/keys.py` reads it from the header and keeps nothing. Logs carry `key_fingerprint` only (`chunks.py:224-273`, 8 hex characters). `ChunkSpec` (`store.py:49-61`) has no key field. Error messages never contain the key (`eleven.py:258`).
- **Home lists the permissions the key needs.** `ui/HomeScreen.kt:441-451`.
- **Generate spends no credits.** `documents.py:build_manifest` never calls ElevenLabs.
- **Replaying is free, and Play all asks first.** Cache hits report 0 credits. Play all asks first: `LibraryScreen.kt:135-151, 223` (`consentForPlayAll`).
- **Each document shows what it has cost.** `LibraryScreen.kt:205-208` ("… spent").
- **The cache key.** It is spoken text, voice, model, voice settings and `prep_version`. Neighbouring text and speed are left out on purpose (`store.py:18-46`).
- **The variant split.** Each install gets one variant, stable for that install and 50/50 overall (`experiments.py`). `rules` turns ElevenLabs normalization off and `api` turns it on (`textprep.py:226-247, 398`, `eleven.py:189`).
- **Paragraph-sized chunks.** Chunks follow paragraphs and are split at sentences above 800 characters (`textprep.py:260-310`).
- **The first chunk plays within seconds.** This is fair: time to first audio was 3,410 ms and 2,781 ms on a miss, measured against the real API (README, TASK-025).
- **Where you stopped is remembered.** Resume points exist.
- **Listen-through is logged.** `Measurements.kt`.
- **Links.** Both URLs point at `Ehsanul-Hoque/readout` (the `origin` remote). `android/README.md` and `backend/README.md` both exist on `origin/main`.
- **Navigation, accessibility and Compose.** The About route and the back arrow use `popBackStack`, like Library. The info icon is labelled "About". Every section title has `semantics { heading() }`. The links are `TextButton`s with clear labels. `AboutScreen` takes a `modifier` parameter. The private `Section` doesn't, which is fine for a private composable.
- **Scope.** There is no new abstraction, test or dependency.
- **README.** The "About" bullet, "Three screens" and the file map row are all accurate.

## Resolution
All findings are resolved (maintainer decision, 2026-12-19: take every recommendation).
- **#1, #2, #4** (and the reviewer's #7) fixed as FIX-028 in `8d2a834`: Credits says at most one credit per character, often less on your plan, and that Generate makes no audio; Cache says the server keeps your text and its generated audio; Rules or api says rules rewrite numbers, maths, links and email addresses, api leaves those to ElevenLabs' normalization, and both drop Markdown, skip code blocks and read code names. Checked on the Pixel 7 Pro.
- **#5** fixed as FIX-029 in `e1b3df9`.
- **#3**: the "up to 90 days" copy on the About screen and Home stays, as it describes the hosted service. The PRD's Further Notes now says no code enforces it yet and that the hosting feature must set the storage lifecycle rule before any release build ships.
- **#6**: the PRD says Home lists the key permissions.
- After the fixes: `./gradlew spotlessCheck assembleDebug` passes, and CI passed on PR 9 (after a rerun: the first run failed at checkout on a GitHub 503).

## Findings
| # | Severity | Category | Location (file:line) | Finding | Fix status |
|---|----------|----------|----------------------|---------|------------|
| 1 | P2 | A7 copy / C | `ui/AboutScreen.kt:70`, `prd.md:194` | "about one credit per character" is the listed upper bound, not what users pay. The project's own real run charged 475 credits for ~1,189 characters, about 0.4 per character. `android/README.md:91,147` says "an upper bound; plans charge less". | fixed as FIX-028 in 8d2a834 |
| 2 | P2 | A7 privacy copy | `ui/AboutScreen.kt:69, 76` | The Cache section says the server keeps "generated audio". Credits says Generate "only prepares the text". In fact Generate already writes every chunk's spoken text and its neighbouring text to the server (`documents.py:69-81` → `store.put_spec`), even if nothing is ever played. Home's warning says "Text and generated audio are cached", but the screen meant to explain "what is stored" (story 62) leaves the text out. | fixed as FIX-028 in 8d2a834 |
| 3 | P2 | A7 / docs | `ui/AboutScreen.kt:76` (and `HomeScreen.kt:244-245`), `prd.md:234` | No code enforces "up to 90 days" today. `DiskStore` never expires anything. There is no `R2Store`, no lifecycle rule, no `docs/deploy.md` and no hosting feature yet. The PRD's new Further Notes bullet claims "90 days today, from the storage lifecycle rule", which is false. The backend README is honest: "will keep … set up with the hosting". The app copy matches the approved design (line 107/163) and Home's existing warning, so changing it is the maintainer's call. | app copy kept; PRD corrected in the review-close commit (maintainer decision, 2026-12-19) |
| 4 | P3 | copy precision | `ui/AboutScreen.kt:84-85` | `rules` "turn[s] … code and Markdown into words": Markdown is removed, not spoken, and fenced code becomes "Code sample skipped." The `api` variant says "only Markdown and code are removed", but both variants read inline identifiers aloud (`speak_inline_code` is in `API_RULES`). This misleads only slightly. | fixed as FIX-028 in 8d2a834 |
| 5 | P3 | G names | `ui/ReadoutViewModel.kt:39` | "One view model for both screens" is wrong now that there are three, and About doesn't use the view model. The README row was updated to "One view model for Home and the Library", but this KDoc wasn't. | fixed as FIX-029 in e1b3df9 |
| 6 | P3 | docs drift | `prd.md:193` | The PRD says the screen points to the README for permissions. The screen says "Home lists the permissions the key needs", which is true and more useful. The PRD should match the code. | fixed in the PRD in the review-close commit |
| 7 | P3 | E readability | `ui/AboutScreen.kt:85-87` | The "Rules or api" string was split mid-phrase (`"ElevenLabs' own " +` on its own line). | fixed by the reviewer; superseded by FIX-028's rewording, committed in 8d2a834 |

### #1 Credit rate
Evidence: `progress.md` TASK-025 recorded 319 credits for an estimate of ~798, and 156 for ~391: 475 for ~1,189 in all. `Credits.kt:3` and the README call one credit per character the upper bound. Suggested patch for `AboutScreen.kt:69-70`:
```
"Generate is free: it never calls ElevenLabs. A chunk spends your credits the first time it plays: " +
    "at most one credit per character, often less, depending on your plan. Replaying a chunk that is " +
    "already on the server is free. ..."
```
The PRD bullet (`prd.md:194`) changes to "at most one per character".

### #2 Text is stored, not only audio
Evidence: `build_manifest` calls `store.put_spec(spec)` for every chunk. `ChunkSpec` holds `spoken_text`, `previous_text` and `next_text` (`store.py:54-61`). Suggested patch for the Cache section:
```
"The server keeps your text and its generated audio for up to 90 days, and replays the audio for " +
    "anyone who sends the same text, so audio someone already paid for plays at once and free. ..."
```
If #1 is taken, its "it never calls ElevenLabs" already stops implying that nothing is stored. The PRD bullet (`prd.md:195`) changes the same way.

### #3 90-day retention is a plan
I recommend keeping the copy, because the release build targets the hosted server and the design fixes 90 days. Make it true before a release build ships:
- Correct the PRD note at `prd.md:234` to read "(90 days, from the R2 lifecycle rule the **hosting** feature sets up; a local server keeps everything until its folder is deleted)".
- When the hosting feature is planned, give it an acceptance step: the R2 lifecycle rule exists and expires both specs and audio after 90 days.

The alternative is to soften the app copy until hosting lands, for example "The hosted server keeps …". That would mean changing Home too.

### #4 Variant wording (suggested)
```
"\"rules\": Readout's own rules remove Markdown, skip code blocks and turn numbers, maths, links and " +
    "email addresses into words. \"api\": Readout only removes Markdown and code, and ElevenLabs' own " +
    "normalization reads the rest. ..."
```

### #5 KDoc (suggested)
`/** One view model for Home and the Library: they share the key, the voice and the documents. */`

### #6 PRD (suggested)
`prd.md:193`: change "which permissions to grant is in the README" to "Home lists the permissions to grant".

## Auto-fixes applied (committed with FIX-028 in 8d2a834)
- `android/app/src/main/java/dev/ehsanfahad/readout/ui/AboutScreen.kt:85-87`: rejoined the "Rules or api" string so that `"ElevenLabs' own normalization reads the rest."` sits on one line. The text is identical, and spotlessCheck and compile pass.

## Left for the maintainer
- #1, #2, #4: copy wording. The patches are above, and the PRD About bullet changes in the same commit.
- #3: keep the 90-day copy and gate the hosting feature on the lifecycle rule (recommended), or soften the copy now. Either way, correct `prd.md:234`.
- #5, #6: one-line doc wording.

## Checks run
- `git diff d86c631...HEAD --stat`, `git status`, `git diff`: as summarised above.
- `git grep -nE 'sk_[A-Za-z0-9]{20,}'`: only the known dummy fixtures (`KeyVaultTest.kt:14`, `docs/elevenlabs-error-responses.md:160`, a mutation spec). No real key.
- `git ls-tree origin/main android/README.md backend/README.md`: both present. The remote is `Ehsanul-Hoque/readout`.
- `JAVA_HOME=$(/usr/libexec/java_home -v 17) ./gradlew testDebugUnitTest lintDebug spotlessCheck` in `android/`: passed. After the auto-fix, `spotlessCheck compileDebugKotlin` passed.
- I did not read `backend/.env` and made no network or ElevenLabs calls.
