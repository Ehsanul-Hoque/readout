# samples — Review Report
2026-12-21 · Base ref `8f6a2e7` (given by the caller) · Commits `005911c`, `ae4bdbc`, `c1109fc` on `android-app/samples` plus the working tree (only `kanban.json` modified: FIX-030 marked done with its commit).
Stat: 13 files, +466 −23 (app: SampleDocuments.kt new, Repository.kt, Settings.kt, ReadoutViewModel.kt, HomeScreen.kt, AboutScreen.kt; tests: SampleDocumentsTest.kt new, RepositoryTest.kt; android/README.md; prd.md, progress.md, kanban.json, mutations/TASK-036.json).

## Verdict: PASS

No P0 or P1 findings. One P2 (a historical claim in one sample paragraph) and five P3s, all left as suggestions. No auto-fixes applied.

## Resolution
The maintainer took every recommendation (2026-12-21). Findings 1 and 2 were fixed together as FIX-031 (`c61a15c`), with the backend chunker check and the TASK-036 mutations rerun; 3 as FIX-032 (`6231a1a`); 4 as FIX-033 (`173edd3`), checked on the Pixel 7 Pro with Retry against a server that never answers. Findings 5 and 6 were fixed in the review-close commit: corrected PRD figures and a QA update section. CI on draft PR 15 passed. The findings below are the reviewer's, as written; only their fix status was updated.

## Findings
| # | Severity | Category | Location (file:line) | Finding | Fix status |
|---|----------|----------|----------------------|---------|------------|
| 1 | P2 | C (copy fact) | android/app/src/main/java/dev/ehsanfahad/readout/data/SampleDocuments.kt:16 | "for the first time a voice outlived the moment it was spoken" is not accurate: Scott de Martinville's phonautograph recorded a voice ("Au clair de la lune") in 1860, 17 years before Edison, and that recording was played back in 2008. What was new in 1877 was hearing a recording played back. | fixed as FIX-031 in `c61a15c` ("it was the first machine to let people hear a recorded voice") |
| 2 | P3 | C (copy fact) | SampleDocuments.kt:57 | Blumlein filed the stereo patent in December 1931; it was granted in 1933 (GB 394,325). "patented in 1931" is a common shorthand, so this is optional. | fixed as FIX-031 in `c61a15c` ("applied for a patent") |
| 3 | P3 | G | android/app/src/test/java/dev/ehsanfahad/readout/data/SampleDocumentsTest.kt:14-16 | The comment says Markdown removal shortens a paragraph "a little" and the rules variant only lengthens it. In fact the rules variant shortens a link to its domain name, which is the biggest drop in the pool (paragraph 5: 270 written, 244 spoken). That is the case the 220 floor has to protect. | fixed as FIX-032 in `6231a1a` |
| 4 | P3 | C (UX) | android/app/src/main/java/dev/ehsanfahad/readout/ui/ReadoutViewModel.kt:108-117 | Retry keeps `voicesError` set while it reloads. If no key is stored and the retry fails with the same message, nothing on screen changes, so Retry looks broken (this was the complaint that led to FIX-030). No stale spinner and no lost Generate error: both checked. | fixed as FIX-033 in `173edd3` (device-checked) |
| 5 | P3 | Docs | .claude/features/android-app/prd.md (Implementation Decisions, "Sample documents") | The PRD says paragraphs are "about 230 characters" and give "about 700 credits" per sample and "3,500" for all ten. The real figures are 243–286 written characters, about 750–830 credits per sample and about 3,900–4,100 for all ten. progress.md records the difference but the PRD does not. | fixed in the review-close commit (PRD figures corrected) |
| 6 | P3 | Docs | .claude/features/android-app/qa.md | The QA plan has no case for "Load sample N of 10" (advance, wrap, kept across restart, "Sample N ·" title, edited sample untitled) or for the voice-list error and Retry under the Voice field. | fixed in the review-close commit (qa.md "Update 2026-12-21", cases 45–51) |

### 1 (P2): the Edison paragraph overclaims
The project is shown to engineers at an audio company, and the 1860 phonautograph is a well-known counterexample to this sentence. Suggested wording, which keeps the paragraph well inside the limits (about 280 written characters):

```kotlin
"times before the foil wore out, but for the first time a recorded voice could be heard again.",
```

Any change to the wording gives the paragraph a new cache key. That is harmless here because the samples have not shipped. Samples 1 and 4 use this paragraph.

## Left for the maintainer
- **#1:** use the wording above, or similar.
- **#2 (optional):** "In 1931, the engineer Alan Blumlein applied for a patent on a way of recording sound on two channels, …". This is about 10 characters longer and still inside the limits.
- **#3:** suggested comment: "The server merges a paragraph under 200 spoken characters into its neighbour and splits one over 800. Removing Markdown and, in the rules variant, reading a link as its domain shorten a paragraph, while spelled-out numbers lengthen it, so the written length keeps a margin on both sides."
- **#4:** in `loadVoices()`, set `_voicesError.value = null` before the `try`. While the reload runs, the Voice field then shows its spinner and the Generate hint reads "Waiting for the voice list."; if the reload fails, the error line comes back. This is a one-line change; check it on a device with the backend stopped.
- **#5:** in the PRD bullet, either change "about 230" to "about 250" and the credit figures to "about 800 / 4,000", or add a short Update Log note.
- **#6:** add the cases to qa.md the next time it is revised.

## Verified clean (checks the caller asked for)
1. **Chunking and shared cache keys.** I ran all ten samples through `app.textprep.prepare_document` under both variants, locally, with no server and no API call:
   - Every sample gives exactly 3 chunks.
   - Spoken lengths are 237–313 (rules) and 237–286 (api), inside the 200–800 limits.
   - Each pool paragraph produces one identical `spoken_text` in every sample that uses it, under each variant. `chunk_key` (store.py) hashes spoken text, voice, model, settings and prep_version, with no neighbour text, so shared paragraphs share a key.
   - Unique spoken text totals 4,084 (rules) and 3,910 (api) characters.
2. **Facts.**
   - Correct: CD figures (44,100 × 16 bits × 2 channels ≈ 1.41 Mbit/s), 343 m/s at 20 °C (about 1 km in 3 s), *War of the Worlds* 1938 and the current view of the "panic", the "podcast" coinage in 2004 (iPod + broadcast), talking books in the 1930s, hearing range 20 Hz–20 kHz, 150 wpm and 300 words in 2 minutes.
   - Match the app and backend: speeds 0.5–2× (`Speeds.ALL`), the URL read as "github dot com" and the email as "listener at example dot com" under rules, the code placeholder "Code sample skipped.", and `play_all()` / `MAX_CHUNK_CHARS` read as words in both variants.
   - About text: "cached and free" and "not fetched yet" match `Chunk.statusLine` ("cache · 0 cr", "not fetched · ~N cr"). "Chunks someone else already played … show as cached" matches the manifest, whose `cached` flag is set only when the audio exists (documents.py:85). "Same voice and variant" matches the key, since prep_version carries the variant.
3. **Title, next number and errors.**
   - Only exact sample text gets a "Sample N · …" title (`numberOf` uses `==`). This is tested, including an edited sample.
   - `next` wraps from 10 to 1. The number is kept in DataStore (`next_sample`). Home's text is `rememberSaveable`.
   - `voicesError` is separate from `homeError`, so a voice reload no longer clears a Generate error.
   - The Voice-field spinner shows only while the list loads and has not failed.
   - The Retry that used to sit under Generate is gone, and a key problem still has Refresh beside the key.
4. **Size and readability.**
   - Tests: 5 in SampleDocumentsTest and 1 in RepositoryTest, matching the PRD's Testing Decisions. The mutation spec has 10 mutations.
   - Split string literals fill their lines evenly (about 110–116 characters, a shorter last line), the same as the existing About sections, and stay under the 120 limit.
5. **Privacy.** The diff contains no personal details. It names `listener@example.com` (a reserved domain), the public repo URL (already in AboutScreen.kt) and the test device models (already in earlier docs). No key literals were added.

## Auto-fixes applied
- None.

## Checks run
- `cd backend && PYTHONPATH=. uv run --no-sync python <scratch script>`: parsed the paragraphs and plan from SampleDocuments.kt and ran all 10 samples through `prepare_document` under RULES and API. All assertions passed (3 chunks each, one spoken text per paragraph); lengths as above. backend/.env was not read and no server was started.
- `cd android && ./gradlew spotlessCheck testDebugUnitTest --tests '*SampleDocumentsTest' --tests '*RepositoryTest'`: passed (SampleDocumentsTest 5/5, RepositoryTest 11/11).
- `git grep -nE 'sk_[A-Za-z0-9]{20,}' HEAD`: only the existing dummy keys in tests and docs. The diff has no new key-like or email literals other than `example.com`.
- Greps: `homeError`/`voicesError` usages; `Chunk.statusLine` labels; `Speeds.ALL`; the manifest's `cached` flag source; qa.md coverage.
