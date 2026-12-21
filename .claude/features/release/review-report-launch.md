# launch — Review Report
2026-12-21 · Base ref `6e7236a` (main after the readme cycle, also the commit tagged `v1.0.0`) · Commits `8b17bc6`, `fcea699` on release/launch (draft PR 18) plus the working tree (kanban.json: TASK-011 to done with commit `fcea699`).
Stat: `.claude/features/release/kanban.json` +25/−13 committed, +4/−3 uncommitted; `.claude/features/release/progress.md` +9. Records only, no code. This is also the closing review of the release feature.

## Verdict: PASS

The published Release matches the PRD, the records are accurate and consistent, every user story is met, and no committed file of the feature carries personal details. One P3 suggestion; nothing was changed in the working tree.

## Resolution
The maintainer took the recommendation (2026-12-21): finding 1 is fixed in the review-close commit with one sentence in review-report-signing.md's Resolution. The finding below is the reviewer's, as written; only its fix status was updated.

## Findings
| # | Severity | Category | Location (file:line) | Finding | Fix status |
|---|---|---|---|---|---|
| 1 | P3 | records | `.claude/features/release/review-report-signing.md:10` | The Resolution still says FIX-001 to FIX-004 "are proven on GitHub only by the v1.0.0 run (launch cycle)". That run now exists and proves them (see Checks), and the kanban already marks them done with "Proven by the v1.0.0 run 50854524743 (TASK-010)". A reader of the signing report alone can't tell the proof happened. | fixed in the review-close commit (maintainer decision, 2026-12-21) |

No P0, P1 or P2 findings.

### 1: suggested patch
Append one sentence to the signing report's Resolution: "The v1.0.0 run 50854524743 (launch cycle, TASK-010) proved them: every build and publish step ran with `-o pipefail`, the alias printed as a variable, the keystore was written in its own step, and the pinned-digest check passed." The kanban already says this, so the change is optional.

## Auto-fixes applied (working tree, uncommitted)
- None.

## Left for the maintainer
- #1: the sentence above, if wanted.
- Note, not a finding: `.claude/features/release/qa.md` is still the empty template. The PRD plans no QA cycle for this feature (as for charge-reconciliation), so this is consistent. Fill it or delete it only if the release feature should have QA instructions like android-app and hosting.

## Feature definition of done (PRD user stories 1–23)
All 23 met:
- 1–5, 8–12: README.md has the title, the centred demo GIF, what and why, Try it (download, allow install, restricted key with Text to Speech required and User optional, credit limit, paste, load sample, generate, Play all with consent), a Mermaid diagram and the main decisions, the measured table (2.6 s / 1.0 s / 7.9 s, release build v1.0.0-rc.1), privacy, local runs, and further reading. Relative links and anchors resolve (`android/README.md#measured-on-real-phones`, `#run-it`, `backend/README.md#run-it-locally`, `docs/deploy.md`, `LICENSE`).
- 6, 7: Release v1.0.0 with the signed APK; SHA-256 in the notes and in the `.sha256` asset.
- 13: LICENSE is MIT; GitHub detects `MIT`.
- 14: `AboutScreen.kt:104` opens `$REPO/README.md` first; the URL answers 200.
- 15–18: the tag push built, signed, checked and published (run 50854524743); keystore and passwords only in secrets (masked), alias a variable; 1.0.0 / 10000 from the tag; the check step pinned the production digest.
- 19, 22, 23: TASK-001 and REVIEW-001 (no change since); `android.yml` and `backend.yml` passed on main at `6e7236a`.
- 20, 21: rc trial run 50802715692 passed, rc release and tag deleted (`gh release view v1.0.0-rc.1`: not found; no rc tag on origin); measurements on the rc release build are in progress.md and README.

## Records
- Kanban: 23 items, all done except REVIEW-003 (this review). TASK-010 → `8b17bc6`, TASK-011 → `fcea699` (uncommitted record), FIX-001 to FIX-004 moved from to-be-tested to done with the run as proof. Validator: 0 errors, 0 warnings.
- Every SHA in progress.md and both earlier review reports exists and is an ancestor of HEAD.
- Credits: 106 (TASK-005, rc, variant api) + 106 (TASK-011, v1.0.0, variant rules) = 212, matching progress.md's total. Spend in TASK-011 went beyond the planned "cached chunk only"; actual_steps record it as amended, with the maintainer's approval on 2026-12-21 and the reason (the install drew the other variant). Hard rule 3 holds.
- Numbers: TASK-010's durations (build 2m9s, publish 7s) match job times; "6 steps with pipefail" and "8 masked lines" match the log exactly. The README's 2.6 / 1.0 / 7.9 s match TASK-005's 2,613 / 1,074 and 1,012 / 7,863 ms; TASK-011's 2,611 / 919 ms agree.

## Checks run
- `gh release view v1.0.0`: not draft, not prerelease, Latest (`/releases/latest` redirects to `tag/v1.0.0`; `gh release list` shows only v1.0.0); tag on `6e7236a`; assets `readout-1.0.0.apk` (14,083,068 B) and `readout-1.0.0.apk.sha256`; notes open with `SHA-256 of readout-1.0.0.apk: 00d1c32b…eaf0` followed by GitHub's generated notes.
- Assets downloaded into a scratch folder: `shasum -a 256 -c` OK; asset digest from the API matches. `apksigner verify --print-certs` (build-tools 37.0.0): `V2 Signer: certificate SHA-256 digest: 8324bce7c0766a0bb5ee83dba9d9ff8f9ffd90be3046141fbc220b45727cceb6` (prod, as pinned). `aapt2 dump badging`: versionCode 10000, versionName 1.0.0, minSdk 26 (README says Android 8.0+), not debuggable.
- `gh run view 50854524743 --log` (863 lines): success, push of tag v1.0.0 at `6e7236a`; six `shell:` lines all `bash --noprofile --norc -e -o pipefail`; 8 `***` lines (checkout/setup tokens, KEYSTORE_BASE64, the two passwords, GH_TOKEN); `READOUT_KEY_ALIAS: readout` and the repository name print in full; only the digest line of the certificate printed, no subject or DN.
- `gh run list --commit 6e7236a`: android, backend, deploy and release all success.
- `python3 -I .claude/scripts/validate_kanban.py .claude/features/release/kanban.json --repo .`: 23 items, 0 errors, 0 warnings.
- Personal details: grep of the feature folder and README for balances, location, account or project ids and `CN=|OU=`: none. `git grep -nE 'sk_[A-Za-z0-9]{20,}|CN=|OU='`: only the known fake test keys and the signing report's description of the grep. `git ls-files` lists no keystore, `local.properties`, `secrets/` or `.env`.
- Live links (curl, follow redirects): README, Android README, backend README, LICENSE, the GIF on main, `/releases/latest`: all 200.
- PR 18: draft, open; no checks ran, as expected (only `.claude/` changed and the workflows filter on `android/**` and `backend/**`).
- Not read: `android/local.properties`, `android/secrets/`, `backend/.env`. No ElevenLabs calls.
