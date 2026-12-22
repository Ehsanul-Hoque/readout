# launch — Review Report
2026-12-22 · Base ref reviewed: `70c99a9` (main after the shrink cycle, and the commit tagged `v1.0.1`) · Commits `eee0637`, `b5ef9e7` on `minify/launch` (draft PR 21): `kanban.json` +19 −9 and `progress.md` +6. The working tree changes `kanban.json` +4 −3 (TASK-009 closed with `b5ef9e7`). The cycle changes only records. No code, CI or README changed. This report also closes the minify feature.

## Verdict: PASS

No P0, P1 or P2 findings. The published Release v1.0.1 matches the PRD as amended. The records match the Release, the run and each other. The README numbers match the measurements. User stories 1–12 are met. There are two P3 notes about the records. Neither is auto-fixed (see below).

## Resolution
The maintainer took both recommendations (2026-12-22): the progress log's TASK-008 entry is timed 16:05, before the update check, in the review-close commit; qa.md is written by /feature minify after the merge. The notes below are the reviewer's, as written; only their status was updated.

## Findings
| # | Severity | Category | Location (file:line) | Finding | Fix status |
|---|---|---|---|---|---|
| 1 | P3 | records accuracy | `.claude/features/minify/progress.md:43,47` | The TASK-008 entry is dated `16:40` but sits above TASK-009 at `16:20`. TASK-009's own record has the update installed at 16:13–16:17, after the Release was published. So the order in the file is right and the `16:40` timestamp is wrong (or was written at record time). A reader comparing the two would think the update check came before the release. | fixed in the review-close commit (TASK-008's entry now 16:05) |
| 2 | P3 | records completeness | `.claude/features/minify/qa.md` | The feature closes with `qa.md` still the one-line template placeholder. The release, hosting, android-app and backend-core features each have a QA plan. Nothing in the minify PRD asks for one, so this is a note, not a defect. | left for /feature minify's QA step (maintainer decision, 2026-12-22) |

### 1 (P3): suggested patch
Change the TASK-008 heading's time to the moment the Release was checked, which was before 16:13, e.g. `## [2026-12-22 16:10] TASK-008: v1.0.1 released`. Alternatively, swap the two entries and keep `16:40` if that was when the record was written. I didn't auto-fix this because only the maintainer knows the right time.

### 2 (P3): options
Either leave the placeholder, since the PRD's checks live in TASK-005/006/009, or write a short QA plan from those device checks: install over v1.0.0, key and Library kept, cached play, background play, mapping retrace. A third option is to delete the empty file.

## Auto-fixes applied (working tree, uncommitted)
- None.

## Left for the maintainer
- #1: the TASK-008 timestamp in progress.md.
- #2: what to do with the empty qa.md.
- REVIEW-002 is still `todo` in kanban.json. Close it when this report is accepted.

## Checks run
- **Release** (`gh release view v1.0.1`): latest, not a draft or pre-release, tag on `70c99a9`. It has three assets: `readout-1.0.1.apk` (3,316,368 B), `readout-1.0.1.apk.sha256` (84 B) and `readout-1.0.1-mapping.txt.gz` (4,206,037 B). The asset names follow the amended PRD (gzipped mapping).
- **Run 51025543099:** `release`, event push, head `70c99a9`, conclusion success.
- **Downloaded assets** (to `/private/tmp/claude-501/s/443050973353/scratchpad/rel101`, outside the repo):
  - `shasum -a 256 -c readout-1.0.1.apk.sha256`: OK. The local SHA-256 of all three files matches the digests in the GitHub API.
  - `apksigner verify --print-certs` (build-tools 37.0.0): `V2 Signer: certificate SHA-256 digest: 8324bce7c0766a0bb5ee83dba9d9ff8f9ffd90be3046141fbc220b45727cceb6`. This equals `RELEASE_CERT_SHA256` in release.yml and the v1.0.0 digest.
  - `aapt2 dump badging`: `dev.ehsanfahad.readout`, versionCode `10001`, versionName `1.0.1`. Not debuggable.
  - `gunzip -t`: OK. The file unpacks to 56,848,618 B, and its header reads `# compiler: R8`, `# compiler_version: 9.3.28`, `min_api: 26`, followed by `a -> b:` mapping lines.
  - `unzip -l`: one `classes.dex` of 4,469,048 B (4.47 MB). The published APK is 3.32 MB. Both equal the local build that was measured, which closes the shrink review's open note that the launch review should confirm the published size.
- **Records:** `validate_kanban.py --repo .` gave `16 items, 0 errors, 0 warnings`. In the working tree, every TASK and FIX item is `done` with a commit, and only REVIEW-002 is `todo`. TASK-004 and FIX-004 were moved from `to-be-tested` to `done` with the run as proof. TASK-008's record (assets, byte counts, digest, version, R8 9.3.28) matches what I observed.
- **Numbers:** in progress.md and kanban (TASK-002, TASK-007), APK 14.08 → 3.32 MB, DEX 35.3 → 4.47 MB, installed 50.21 → 7.97 MB, and credits 122 + 120 = 242 of 400 (TASK-005). These agree with `README.md:89-90` (14.1 → 3.3 MB, 50.2 → 8.0 MB) and `android/README.md:104-106` (14.1/3.3, 35.3/4.5, 50.2/8.0), with correct rounding. TASK-009 spent no credits.
- **User stories 1–12:**
  - 1 R8 on (build.gradle.kts `isMinifyEnabled`/`isShrinkResources` on release only).
  - 2 and 3 sizes.
  - 4 device checks TASK-005/006. The only unchecked path, the expired-chunk re-post, is named in the README (FIX-003).
  - 5 READMEs.
  - 6 TASK-009: a real update (firstInstallTime kept), with the key, Library and cached play kept.
  - 7 `proguard-rules.pro` holds comments only.
  - 8 `android.yml:56` runs `assembleRelease`.
  - 9 TASK-005.
  - 10 the mapping is on the Release, and release.yml fails without it.
  - 11 same-phone measurements. The fresh-chunk baseline (2,611 ms) was reused from the release feature to save credits, and progress.md says so.
  - 12 the debug block is unchanged.
  - All are met.
- **Privacy:**
  - `git grep -nE 'sk_[A-Za-z0-9]{20,}|xi-api-key'`: no new matches, only the existing fixtures and docs.
  - A grep of `.claude/features/minify/` for `CN=|OU=|O=`, balance or remaining, project or account ids, e-mail addresses, place names and long numeric ids found only run ids, byte counts and the public certificate digest.
  - No certificate subject appears anywhere. The credits are logged without a balance.
  - I didn't read `android/local.properties`, `android/secrets/` or `backend/.env`, and made no ElevenLabs calls.
