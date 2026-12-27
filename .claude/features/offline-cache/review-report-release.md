# release — Review Report
2026-12-27 · Base ref 1a1bbe5 (main after the launch cycle merged) · Commits 27daab6, 0e9a176, be384ea (kanban.json +14/-6, progress.md +9, qa.md +60/-1) plus the reviewer's working-tree edit to qa.md (4 lines)

## Verdict: PASS-WITH-FIXES

Docs only. The published Release matches what progress.md and kanban.json record. The records hold no personal details, and the kanban validates. qa.md matches the shipped code except for one test case that could not be run as written (finding 1, fixed in the working tree).

## Findings
| # | Severity | Category | Location (file:line) | Finding | Fix status |
|---|---|---|---|---|---|
| 1 | P2 | C (QA accuracy) | qa.md:41 (case 13) | "After a re-post (case 15's setup, before deleting anything)": there is no re-post unless something is deleted. Case 15's re-post only marks the chunk whose audio was deleted as not fetched, because `Repository.repost` takes each status from the server, which still has the other chunks. So no chunk on the phone is ever `NOT_FETCHED` there, and the case cannot exercise `consentForPlayAll`'s skip of local chunks (user story 38). User story 3 (plays after the server forgot it) also had no QA case. | fixed by the reviewer; committed as FIX-021 in 1946643 |
| 2 | P3 | C (QA runnable) | qa.md:50 (edge "Part-way chunk") | "Stop a chunk a second in" rarely leaves a chunk part-way. A pause doesn't stop loading (the player buffers about 50 s ahead), and a server hit of about 300 KB downloads in well under a second. So the case usually passes without sending the Range request it describes. | fixed as FIX-022 in 795256e |
| 3 | P3 | F (QA coverage) | qa.md | User story 25 (a download that fails part-way leaves no bytes) and user story 29 (privacy copy) have no QA case. Story 25 is covered on the JVM (`ChunkSourceTest`, a download cut mid-body). Story 29 is only partly covered, by the Large-font check of About. | fixed as FIX-023 in 56250a6 (privacy case added; the failed-download story left to its unit test, maintainer decision 2026-12-27) |

### 1: case 13 couldn't reach the state it tests
- Evidence: `PlaybackService.queueAfterRepost` re-posts only after a chunk 404. `Repository.repost` (Repository.kt:77-100) keeps credits but takes the status from the new manifest. Case 15 deletes only chunk 2's `.mp3`, so after the re-post the other chunks are still cached on the server and come back CACHED, not `NOT_FETCHED`. `notFetchedOnPhone` and `toGenerate(local)` (Credits.kt) only matter for chunks that are `NOT_FETCHED` and on the phone, which needs the server to have forgotten chunks that the phone still holds.
- Fix applied: case 13 now uses a local backend. Play a short document to the end, remove chunk 2 from the phone, then delete the whole `.audio-cache` folder (DiskStore recreates its folders on write: `_write_atomically` and `write_audio` both mkdir). Then Play all. Expected: chunk 1 plays from the phone (story 3). Chunk 2 gets a 404 (no spec), and the app re-posts and stops with chunk 2's estimate alone. The card and the next sheet count only chunk 2, the other rows stay "Cached locally", and accepting generates one chunk. Setup now lists case 13 among the local-backend cases. The "Chunk gone between consent and its turn" edge case now points to this setup, which is the only way to get chunks that Play all skips because they are on the phone.

## Auto-fixes applied (committed as FIX-021 in 1946643)
- `.claude/features/offline-cache/qa.md`: case 13 rewritten as above (finding 1). The Setup's server-side bullet now covers cases 13, 15 and 16. The edge case "Chunk gone between consent and its turn" names case 13's setup. Case 6 quotes the menu's note "Playing it again downloads it again." (LibraryScreen.kt:360, user story 12).

## Resolution
All three findings closed (2026-12-27), every recommendation accepted by the maintainer; verdict unchanged, PASS-WITH-FIXES. This closes the offline-cache feature: v1.1.0 is published and checked, and qa.md covers the PRD's user stories (story 25 by its unit test).

## Left for the maintainer (at review time)
- **2:** suggested wording: "**Part-way chunk:** with the debug build behind a slow proxy (for example one that forwards about 20 KB/s), play a server-cached chunk and tap another chunk a second in, then play the first again. *Expected:* the backend log shows a ranged GET for it (206), credits unchanged, and only then it reads 'Cached locally'."
- **3:** add, if wanted: "Privacy copy: About's 'Cache on this phone' and the README privacy note say played audio stays unencrypted in the app's private storage until evicted, removed, cleared or its document deleted." Story 25 can stay JVM-only.

## Checks run
- `gh release view v1.1.0` and `gh release list`: v1.1.0 is Latest, not a draft or a pre-release, published 2026-12-27, tag at 1a1bbe5afbb8. Assets: `readout-1.1.0.apk` (3,349,132 bytes), `readout-1.1.0.apk.sha256`, `readout-1.1.0-mapping.txt.gz` (4,247,854 bytes). The release body's SHA-256 matches.
- `gh run view 52070245906`: workflow release, push of v1.1.0, head 1a1bbe5, conclusion success.
- Assets downloaded to the scratchpad. `shasum -a 256` of the APK gives cb0f99ae…0ee868, which equals the `.sha256` file and the asset digest. `gzip -t` on the mapping passed.
- `apksigner verify --print-certs` (build-tools 37.0.0; I printed only the digest line, not the certificate subject): V2 signer SHA-256 8324bce7c0766a0bb5ee83dba9d9ff8f9ffd90be3046141fbc220b45727cceb6. `aapt2 dump badging`: versionCode 10100, versionName 1.1.0, minSdk 26 (qa.md's "Android 8.0+" is right).
- qa.md against the code. Checked as accurate: `LOCAL_AUDIO_BYTES` = 200 MB with LRU eviction (ReadoutApp.kt:61); the three status lines (Credits.kt `statusLine`); the remove menu only for a local row that isn't current (LibraryScreen.kt:277); the Library resume recheck, so case 8 holds (LibraryScreen.kt:89); the log format `TTFA … first chunk phone` (Measurements.kt:36); and the error texts "Expired on the server…", "No longer on this phone…", "Can't reach the Readout server.", "ElevenLabs rejected this key.". On the backend: the cached-only 404 detail text, checked before the key (main.py:165, chunks.py:176); the `first byte chunk=` log line; DiskStore `audio/<hash>.mp3`; and `ELEVENLABS_FAKE` defaulting to on. The repeated-chunk and Pause cases match the FIX-010 to FIX-012 code. Every PRD Update Log item has a case (10-16).
- Personal details: grep of progress.md, kanban.json, review-report-*.md and qa.md for location, balance, ISP, project or account ids and certificate subject fields (CN=, O=, L=) found nothing. The only certificate mentions are the shortened SHA-256. The PR 26 body is clean too.
- `python3 -I .claude/scripts/validate_kanban.py .claude/features/offline-cache/kanban.json --repo .`: 36 items, 0 errors, 0 warnings. TASK-012 (27daab6) and TASK-013 (0e9a176) are done, and REVIEW-003 is todo.
- I didn't read backend/.env, android/local.properties or android/secrets/, didn't call ElevenLabs or the hosted server, made no tag or release changes and made no commits.
