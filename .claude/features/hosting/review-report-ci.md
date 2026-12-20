# ci — Review Report
2026-12-20 · Base ref: `f9f5092` (main after the deploy cycle, given by the caller) · Branch `hosting/ci`

Covered: 5 commits `3e514a1..466b807` (TASK-010 to TASK-013, FIX-008). 9 files, +271/-17: `.github/workflows/deploy.yml` (new), `docs/deploy.md` (steps 8 to 11), `backend/app/store.py`, `backend/tests/test_store.py`, `backend/README.md`, `ui/AboutScreen.kt`, `ui/HomeScreen.kt`, `hosting/mutations/FIX-008.json` (new) and `TASK-001.json` (re-anchored). Working tree: kanban.json and progress.md (statuses, actual steps and the TASK-014 real-API record), read as records. The stash "signing setup" was not touched. After the review, the working tree also holds the one spec fix below.

## Verdict: BLOCKED

One P0 is still open. The new retention copy promises that text and audio go 90 days after anyone last taps Generate. That isn't true for audio created by a later play: audio is written on its first play, and it lives 90 days from then (finding 1). The copy is user-facing wording that the PRD decided, so the fix is the maintainer's call. Everything else holds:
- deploy.yml is safe against fork PRs and against runs from branches other than main.
- The federation and IAM setup matches the docs and is narrow.
- FIX-008 is correct and its mutations are killed.
- No key, personal detail or private identifier is in the diff.

## Resolution
No longer blocked. The maintainer took every recommendation on 2026-12-20.
- **#1 (P0)** FIX-009 (`1a20495`): the Home warning, the About screen, the backend's privacy note and docs/deploy.md step 11 now say text and audio stay "until 90 days after anyone last generates the same text or first plays its audio", and explain which writes reset the age. The PRD's retention decision is amended with an Update Log entry; checked on the Pixel.
- **#2 (P2)** the reviewer's spec fix committed as FIX-010 (`5fbc8b2`).
- **#3 (P3)** FIX-011 (`99a7073`): the provider's condition also requires `workflow_ref` to be deploy.yml on main; docs/deploy.md step 9 matches.
- **#4 (P3)** the local design doc's two retention quotes updated (gitignored, no commit).
- Still to prove after the merge, with one manual run of deploy.yml on main: the federation token (ref and workflow_ref claims) and whether `run.developer` on the service alone is enough (TASK-011, FIX-011).

## Findings
| # | Severity | Category | Location (file:line) | Finding | Fix status |
|---|---|---|---|---|---|
| 1 | P0 | A7 privacy copy | `HomeScreen.kt:244-245`, `AboutScreen.kt:76-77`, `backend/README.md:157-160`, `docs/deploy.md:317-320` (and `prd.md:87`) | "until 90 days after anyone last generates the same text" (Generate is the free document post) overclaims. A chunk's audio is first written when it first plays, which can be up to 88 days after the last Generate. It then lives 90 days from that play, so up to about 178 days after the last Generate. | fixed as FIX-009 in 1a20495 (wording (a), maintainer decision 2026-12-20) |
| 2 | P2 | F test evidence | `.claude/features/hosting/mutations/FIX-004.json:11` | After FIX-008 added a `content_type` parameter to `_put`, the mutant's injected `self._put(..., spec.model_dump_json().encode())` call raised `TypeError`, so the mutant was killed for the wrong reason (by 3 tests, including the new content-type test) and no longer tested the refresh order | fixed by the reviewer; committed as FIX-010 in 5fbc8b2 |
| 3 | P3 | A / hardening | `docs/deploy.md:222`, `:248-250` | The provider condition trusts any workflow in the repo that runs with `ref == refs/heads/main`. A `workflow_run` started by a PR run, or a future `pull_request_target` workflow, also runs with ref main. Today only deploy.yml asks for `id-token: write`, and its `if` (`event == 'push'`) is what keeps PRs out. The claim "never a pull request" depends on that `if`. | fixed as FIX-011 in 99a7073 (provider condition updated by the maintainer) |
| 4 | P3 | B doc drift | `docs/plans/2026-12-13-readout-v1-design.md:107`, `:163` | The design doc still quotes "cached on the server for up to 90 days" as the copy and says the README uses the same words. The PRD says its wording wins, but the design doc was never updated. | fixed: the local design doc (gitignored) updated with FIX-009 |

### 1 (P0): the retention copy leaves out audio written by a play
**What happens.** "Generate is free: it prepares the text without making audio" (`AboutScreen.kt:69`). `POST /v1/documents` writes the specs (`documents.py:75`) and refreshes only audio that already exists (`store.py:190-191`). A chunk's audio is first written on its first play, by the miss path's `write_audio` (`chunks.py:237`). That write starts the `audio/` rule's 90-day clock. No Generate is involved.

**Example.** A user taps Generate on day 0 and first plays chunk 2 on day 80, while the spec (88 days) is still there. The audio stays until about day 170. It replays free for anyone who posts the same text, because `get` checks `audio_size` before the spec. All four texts promise day 90. The PRD's "Plays don't count" (`prd.md:87`) holds for hits, but a miss is a write. Hard rule 7 says copy that overclaims is a violation. Plays days after Generate are a normal use of the Library.

**Suggested wording.** "Generates" already means two things in the app: Generate, and "a chunk is generated" when played. The fix is to name both:
- `HomeScreen.kt:244-245`: "Don't paste personal or sensitive information. Text and generated audio stay on the server until 90 days after anyone last generates the same text or its audio, and replay for anyone who submits it."
- `AboutScreen.kt:76-77`: "…keeps your text and its generated audio until 90 days after anyone last generates the same text or its audio, and replays…"
- `backend/README.md:157-160`: "…keeps them until 90 days after anyone last generates the same text or its audio: R2 lifecycle rules delete a chunk's text 88 days and its audio 90 days after their last write. Generating the same text again rewrites both, and a chunk's first play writes its audio; later plays write nothing."
- `docs/deploy.md:317-320` ("What it promises"): the same sentence. Replace "a play keeps nothing alive but a new Generate does" with "a replay keeps nothing alive; a new Generate, or a chunk's first play, does".
- Add a PRD Update Log entry that amends the "What 90 days really means" decision.

**Optional.** Cloudflare deletes "typically within 24 hours" of expiry, so the literal "until 90 days" can run about a day late. "about 90 days" would cover that, but it is a smaller point and the maintainer's choice.

No code change can make the current wording true. Shortening the audio rule would break the specs-first expiry order.

### 2 (P2): FIX-004's mutant no longer tested what it claims (fixed)
Evidence: before the fix, `mutate-python.py FIX-004.json` reported the mutant killed by `test_a_failed_audio_refresh_writes_no_spec`, `test_objects_carry_their_content_type_through_a_refresh` and `test_writing_a_spec_refreshes_the_age_of_its_existing_audio`. The content-type test has nothing to do with write order, and the injected `_put` call missed the new third argument. With `, _JSON` added, the mutant is killed by `test_a_failed_audio_refresh_writes_no_spec` alone, the test the spec was written for.

## Auto-fixes applied (committed as FIX-010 in 5fbc8b2)
- `.claude/features/hosting/mutations/FIX-004.json`: the mutant's injected `_put` call now passes `_JSON`, so it still type-checks and is killed by the ordering test, not by a `TypeError`.

## Left for the maintainer
- **#1:** the wording above, in all four places plus the PRD Update Log, changed together. Check the Android texts on a device, as before.
- **#3 (optional hardening, a cloud change):** pin the trusted workflow as well. Either add `&& assertion.workflow_ref == '<owner>/readout/.github/workflows/deploy.yml@refs/heads/main'` to the provider's `--attribute-condition`, or map `attribute.workflow_ref=assertion.workflow_ref` and bind the `principalSet` to that attribute. Then reword `docs/deploy.md:248-250` to say that only deploy.yml on main can deploy. This needs `gcloud iam workload-identity-pools providers update-oidc`, which the maintainer runs.
- **#4:** once #1's wording is settled, update the design doc's lines 107 and 163 to the same sentence (or add a pointer to the hosting PRD).
- **First deploy.yml run (TASK-011 to-be-tested):** two things can only be shown live:
  - that `run.developer` on the service alone is enough for `gcloud run deploy --image` plus `services describe`;
  - that the token's `ref` claim is `refs/heads/main` for `workflow_run`. GitHub's events reference gives `GITHUB_REF` = default branch for `workflow_run`, and the dispatched branch for `workflow_dispatch`, which supports it.

  If the run fails on a permission, widen only that grant, as kanban already notes.

## Security analysis of deploy.yml (no finding beyond #3)
- **Forks:** a fork PR, even from a branch named `main`, starts `backend` as a `pull_request` run. `branches: [main]` matches its `head_branch`, but the job's `if` requires `workflow_run.event == 'push'`, and only pushes to this repo produce that. So `head_sha` is always a commit pushed to main here. The workflow file and secrets come from the default branch, and the job is skipped before checkout, so a PR's code never runs with the token.
- **`id-token: write`:** set on the deploy job only. The workflow-level permission is `contents: read`.
- **workflow_dispatch:** a run from another branch gets `ref=refs/heads/<branch>`, and the provider condition rejects it. A manual run on main deploys main's HEAD even if `backend` failed on it. The docs state this ("redeploys main"), and only users with write access can start it.
- **Concurrency:** `backend` cancels an older in-progress run on main (`cancel-in-progress: true`). The cancelled run's `conclusion` is `cancelled`, so it doesn't deploy, and an older commit can't overtake a newer one. Deploys queue without being cancelled midway.
- **Action pinning:** major tags (`checkout@v7`, `auth@v3`, `setup-gcloud@v3`, `setup-buildx-action@v4`, `build-push-action@v7`), the same as `android.yml` and `backend.yml`. Kanban records that the tags exist.
- **Secrets:** project id, deployer and provider are secrets and masked in logs (the project id also sits in `IMAGE`). The region is a variable. No ElevenLabs key appears anywhere in CI.
- **Docker:** the build context `backend` excludes the checkout's `.git`, which holds the persisted token. The build cache is the gha cache, and only this workflow writes it.
- **Health check:** `/health` is called on the service URL, with `--fail` and 3 retries. Traffic stays on the latest revision.
- **IAM docs:**
  - The condition compares `assertion.repository_id` with a quoted string.
  - The principalSet uses the pool's full name and `attribute.repository_id/<id>`.
  - Each role is scoped: `artifactregistry.writer` on the repository, `run.developer` on the service, `serviceAccountUser` on `readout-run`, `workloadIdentityUser` on the deployer.
  - The cleanup-policy JSON matches Artifact Registry's format (Keep with `mostRecentVersions.keepCount`, Delete with `condition.tagState: any`).
- **Public docs:** the project id is a placeholder, and the repository id is public. The measured times (2.8 s, 0.96 s, 7.7 s, about +6.7 s cold) and the disconnect timing (0.3 s, then 1.8 s) match progress.md. No balance, location or ISP appears. The records show credits spent on the test (245 of a 500 budget), not an account balance.

## Checks run
- `cd backend && uv run ruff check && uv run ruff format --check && uv run pytest -q`: all checks passed, 34 files formatted, 291 passed.
- `python3 -I .claude/scripts/mutate-python.py`:
  - FIX-008: 3/3 killed.
  - TASK-001: 14/14 killed.
  - TASK-002: 4/4 killed.
  - FIX-004: killed, but for the wrong reason before the fix; killed by the intended test after it.
  - Dry runs of every spec anchored on `store.py`: all placed.
- `uvx --from actionlint-py actionlint`: clean.
- `cd android && ./gradlew spotlessCheck testDebugUnitTest`: passed.
- `git grep -nE 'sk_[A-Za-z0-9]{20,}|xi-api-key'`: only the header name, docs, specs and the `KeyVaultTest` fixture. No key literal.
- GitHub docs (events reference): `workflow_run` runs with `GITHUB_REF` = default branch, and its `branches` filter matches the triggering run's branch.
- Not done, as instructed: no reads of `.env`, `local.properties` or `secrets/`; no calls to ElevenLabs, the service, R2 or GitHub's secrets API; no commit; the stash was not touched.
