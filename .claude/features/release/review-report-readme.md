# readme — Review Report
2026-12-21 · Base ref 16e479c · `git diff 16e479c..HEAD` on release/readme (6d6acea, 592b05a, 223a5e4, 307dd17) plus the working tree (kanban.json record update for TASK-009). Stat: README.md +121, LICENSE +21, docs/media/readout-demo.gif (2.6 MB), AboutScreen.kt +1, kanban.json, progress.md.

## Verdict: PASS-WITH-FIXES

No P0, P1 or P2. Three P3 wording fixes applied to README.md; two P3 suggestions left.

## Resolution
The maintainer took every recommendation (2026-12-21): the reviewer's three README edits became FIX-006 (`faaf760`, with a rewrap), the diagram label FIX-007 (`486b82e`), and #5 is won't-fix. GitHub's Markdown API renders the README's diagram block as Mermaid. The findings below are the reviewer's, as written; only their fix status was updated.

## Findings
| # | Severity | Category | Location (file:line) | Finding | Fix status |
|---|---|---|---|---|---|
| 1 | P3 | G / accuracy | README.md:3 | GIF alt text said "the other two ask before spending credits"; the GIF shows one consent sheet for Play all covering both, then a speed change to 1.25x that the alt text left out. | fixed by the reviewer as FIX-006; committed in `faaf760` |
| 2 | P3 | accuracy | README.md:31-32 (Try it) | "Chunks that anyone has played before, with the same voice, play at once": the variant is part of `prep_version` and so of the cache key (store.py:42, textprep.py:247), so a chunk played under the other variant is not a hit. About says "same voice and variant". | fixed by the reviewer as FIX-006; committed in `faaf760` |
| 3 | P3 | accuracy | README.md:61-62 (How it works) | "to keep chunks between 200 and 800 spoken characters" stated hard bounds. In `_merge_short` (textprep.py:351) a short piece stays short when merging would pass 800, a document under 200 is one short chunk, and a single sentence over 800 can't be split. | fixed by the reviewer as FIX-006 (rewrapped); committed in `faaf760` |
| 4 | P3 | accuracy | README.md:43 (Mermaid edge) | "new chunks only, with your key": the server also calls ElevenLabs with the key for `GET /v1/me` (key check and credit balance, eleven.py:226-232). No credits are spent, but "only" is not literally true. | fixed as FIX-007 in `486b82e` |
| 5 | P3 | docs drift | docs/plans/2026-12-13-readout-v1-design.md:204 (private) | The design doc defines listen-through as played to ≥90%. The code (Measurements.kt) and README use "heard to its end without a seek". The README follows the code (progress TASK-008 already notes this). | won't fix (maintainer decision, 2026-12-21): the design doc is private, and the README describes what the code does |

### Detail
No P0 or P1. Things I checked and found correct:
- **Privacy and retention:** the README's retention sentence matches Home (HomeScreen.kt:263-265) word for word. The key sentence matches the Home key note and About "Your key" in meaning.
- **Key permissions:** the README lists the same two as HomeScreen.kt:487-489 and android/README.md:71-72 (Text to Speech: Access required, Administration → User: Access optional), plus the credit-limit advice.
- **Cache key:** spoken text, voice, model, settings and prep_version (store.py:42). Speed and neighbour text are excluded.
- **Credits:** taken from ElevenLabs' `character-cost` header and sent in `X-Readout-Credits` (chunks.py:285, eleven.py:208). Generate is free. Rows show `not fetched · ~N cr` (Credits.kt).
- **Variants:** the rules lists and the 50/50 assignment (textprep.py:232-247, experiments.py).
- **Rate limits and de-duplication:** in memory (limits.py). Cloud Run runs with `--max-instances=1 --min-instances=0` and deploys use WIF (docs/deploy.md:133, 216).
- **Listen-through:** defined as in Measurements.kt:12-71.
- **Install requirements:** `minSdk = 26` (Android 8.0+). The "Load sample 1 of 10", "Save" and "Generate" labels match the UI.
- **Server wake-up:** `voices()` is requested at ViewModel init, which backs "opening the app usually wakes the server".
- **Local runs:** the local-run commands match backend/README.md and `BASE_URL=http://localhost:8000` for debug builds.
- **Time to first audio:** 2.6 s, 1.0 s and 7.9 s match progress TASK-005 (2,613 ms; 1,074 and 1,012 ms; 7,863 ms).
- **Links:** `android/README.md#measured-on-real-phones`, `#run-it` and `backend/README.md#run-it-locally` match existing headings under GitHub's slug rules. LICENSE, docs/deploy.md and the GIF path exist. `releases/latest` will 404 until v1.0.0 is published (expected). About's `$REPO/README.md` resolves after merge.
- **Mermaid:** the syntax is valid (a cylinder node `[( )]`, a node declared inline on an edge, quoted labels with `<br/>`). It matches the architecture: app → Cloud Run → ElevenLabs/R2, and CI → deploy/Release. It was not rendered locally because mmdc isn't installed, so check it in the PR preview.
- **Personal details:**
  - The GIF shows "10,000 credits left". That is the fake client's fixed value (eleven.py:146), not a real balance, and the key field is masked.
  - No location or account ids appear in the README, LICENSE or records.
  - The run id and the release certificate digest in progress.md are public by design.
- **Copy:** concise, with no marketing fluff. The "Measured" section gives build, device and conditions.

## Auto-fixes applied (committed as FIX-006)
- README.md: alt text now describes the single Play all consent and the speed change (#1). The Try-it cache sentence adds "and text-preparation variant" (#2). The chunk-size sentence now reads "split at sentences, aiming for 200 to 800 spoken characters per chunk" (#3).

## Left for the maintainer
- #4: change the edge label to e.g. `"speech for new chunks,<br/>with your key"`, or keep "only" if the diagram is meant to be about spending.
- #5: update the private design doc's metric definition to match the code (heard to its end without a seek), or leave it, since the doc is not public.

## Checks run
- `git grep -nE 'sk_[A-Za-z0-9]{20,}|xi-api-key' -- README.md LICENSE .claude/features/release/`: only the pattern itself, quoted in review-report-signing.md.
- `cd android && ./gradlew spotlessCheck`: passed.
- `ffprobe` / `ffmpeg` contact sheet of the GIF: 360x745, 14.66 s, 176 frames. Content: Home → Load sample → Generate → Library (1 cache, 2 not fetched) → consent sheet "2 chunks not cached · ~603 credits" → Play all with the mini player → speed 1.25x. `exiftool` and `strings` show no metadata.
- Manually cross-checked against backend/app (textprep, store, chunks, eleven, experiments, limits, voices), the Android UI (Home, About, Library, Credits, Measurements, build.gradle.kts), android/README.md, backend/README.md and docs/deploy.md.
- Backend tests were not run: no backend code changed.
