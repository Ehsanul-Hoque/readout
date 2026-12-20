## Progress log

## [2026-12-19 04:10] TASK-001: R2Store
- What changed: `R2Store` (backend/app/store.py) implements the AudioStore protocol over R2's S3 API with boto3, each call in a worker thread: `specs/<key>.json` and `audio/<key>.mp3`, keys checked as 16 lowercase hex before any call, audio collected in memory and uploaded with one put only after the stream completes, `audio_size` by HEAD, ranged reads with an inclusive HTTP Range (an empty span reads as nothing, as on disk), and a missing object read as None.
- Tests: the existing store tests are parametrized over DiskStore and R2Store on moto (`mock_aws`, in memory), so both stores pass the same behaviour tests; no credentials and no network. mutations/TASK-001.json: 13/13 killed.
- Files modified: backend/app/store.py, backend/tests/test_store.py, backend/pyproject.toml, backend/uv.lock, .claude/features/hosting/mutations/TASK-001.json.
- Notes for next developer: the constructor takes a ready boto3 S3 client and a bucket name; TASK-003 builds the client from settings (R2 endpoint `https://<account>.r2.cloudflarestorage.com`, region "auto"). TASK-002 adds the audio refresh to put_spec.

## [2026-12-19 04:40] TASK-002: audio never older than its spec
- What changed: `R2Store.put_spec` writes the spec, then, if the chunk's audio exists, copies the audio onto its own key (`MetadataDirective=REPLACE`), which is a new write with the same bytes and resets its age for R2's lifecycle rule. Spec-only writes create nothing else.
- Why: the server serves audio first and reads the spec only when audio is missing. If audio expired while a newer spec lived on, the next play would generate and charge for a chunk the app shows as cached; with the refresh, a spec always expires first (still served free, or 404 and a free re-post).
- R2 check: Cloudflare's S3 compatibility page lists CopyObject with the metadata directive (REPLACE, MERGE); it doesn't mention same-key copies. Confirm on the real bucket in TASK-008 (put a spec for a cached chunk and see the audio's LastModified move); if R2 refuses, a FIX re-uploads the audio instead (one more read and write).
- Tests: two R2-only tests (age refreshed, using freezegun to move the clock; no audio created when none exists). mutations/TASK-002.json 4/4 killed; TASK-001 re-anchored 13/13.
- Files modified: backend/app/store.py, backend/tests/test_store.py, backend/pyproject.toml, backend/uv.lock, .claude/features/hosting/mutations/TASK-002.json, TASK-001.json (re-anchored).

## [2026-12-19 05:20] TASK-003: choose the store from settings
- What changed: `STORE=disk|r2` (default disk) and the four R2 settings (`R2_ACCOUNT_ID`, `R2_BUCKET`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` as a SecretStr). `STORE=r2` with any of them missing fails at startup with "STORE=r2 needs …". The app builds a boto3 client on `https://<account>.r2.cloudflarestorage.com`, region `auto` (Cloudflare's boto3 example), and an `R2Store` on the bucket.
- Tests: config (default disk; missing settings named; all accepted; only disk or r2; the R2 secret never printed) and an app test (R2 settings give an R2Store with the right endpoint, bucket and credentials). mutations/TASK-003.json: 7 killed, 1 COMPILE.
- Re-anchoring: 12 backend-core specs touch main.py/config.py. `mutate-python.py --update` chose the wrong copy of a repeated line three times (`PositiveInt` on documents vs misses, `SecretStr | None` on the R2 secret vs the ElevenLabs key, the chunk endpoint's `except ElevenLabsError` vs /me's), so two mutations "survived". Fixed by hand, then every moved anchor was checked against its original line text at HEAD; all specs kill every mutation. Worth remembering: after `--update`, compare moved anchors' line text when the file gained a duplicate of a mutated line.
- Files modified: backend/app/config.py, backend/app/main.py, backend/tests/test_config.py, backend/tests/test_api_basics.py, backend/README.md, backend/.env.example, .claude/features/hosting/mutations/TASK-003.json, 12 backend-core mutation specs (anchors only).

## [2026-12-19 06:30] REVIEW-001: storage cycle reviewed
- Verdict BLOCKED on one P1, resolved in the plan: one 90-day rule on the whole bucket would expire a chunk's spec and its refreshed audio together, and Cloudflare deletes expired objects "typically within 24 hours" in no set order, so audio could go first and a play would charge for a chunk the app shows as cached. The PRD now has two prefix rules, `specs/` 88 days and `audio/` 90 (Update Log 2026-12-19); TASK-012 sets them up.
- Fixes: FIX-001 empty R2 settings count as missing (f06a461); FIX-002 a test that S3 errors other than not-found raise (45c0fb6); FIX-003 `read_audio` raises when the object has gone (8b4bffc); FIX-004 audio refreshed before the spec is written (58369cc); FIX-005 R2 client timeouts 5 s/15 s, standard retries, 3 attempts in all (fa481d9; botocore's `max_attempts` means retries, so `total_max_attempts` is used). #5 (an extra HEAD per chunk on a post) won't fix.
- Mutation anchors: `--update` put four anchors on the wrong copy of a repeated line, one of them already wrong since TASK-002; all repointed and read against their line text.
- For TASK-008 on the real bucket: check that a copy onto the same key is accepted and moves the object's LastModified; if not, the refresh re-uploads instead.

## [2026-12-19 07:10] TASK-004 and TASK-005: /health and the caller's IP
- TASK-004 (37dc7a3): `/healthz` is now `/health` (Cloud Run reserves some paths ending in z); a test checks that no route ends in z. The local design doc's contract row is amended too (gitignored).
- TASK-005: the per-IP limit on `POST /v1/documents` keys on `caller_ip()`: the last entry of `X-Forwarded-For`, which Google's front end appends with the caller's address; earlier entries come from the caller and are ignored; without the header (local runs) it uses the socket address. Tests: two callers behind the proxy have separate budgets; a forged first entry doesn't buy a new budget. mutations/TASK-005.json 4/4.
- **To confirm in TASK-008:** log `X-Forwarded-For` once on the deployed service (no key in the log, removed afterwards) and check the last entry is the phone's public address. If Cloud Run adds anything after it, adjust `caller_ip` in a FIX.
- Files modified: backend/app/limits.py, backend/app/main.py, backend/tests/test_api_limits.py, .claude/features/hosting/mutations/TASK-005.json, backend-core TASK-022.json (one mutation repointed) and other re-anchored specs.

## [2026-12-19 07:50] TASK-006: Docker image
- What changed: `backend/Dockerfile` (python:3.12-slim, uv from its image, locked runtime dependencies only, non-root user `readout`, uvicorn on `$PORT`) and `backend/.dockerignore` (no `.env*`, venv, caches, tests or local audio cache).
- Local check with Colima (installed by the maintainer for this): fake client, disk store in /tmp. `/health` ok, `/healthz` 404, 8 voices, `/v1/me` without key 401, a chunk miss then hit. Non-root, no `.env`, no tests or dev tools, key never in logs, clean SIGTERM shutdown. 435 MB.
- For TASK-008: build for `linux/amd64` (the Mac builds arm64; Cloud Run needs amd64), e.g. `docker build --platform linux/amd64` or Cloud Build. Colima can be stopped with `colima stop` when not needed.
- Files modified: backend/Dockerfile, backend/.dockerignore.

## [2026-12-20 09:30] TASK-007: cloud setup (maintainer-run, guided)
- Done by the maintainer with gcloud and the Cloudflare dashboard; no project id, billing account, account id or token value was shared in chat.
- Google Cloud: dedicated project, trial billing (USD 300 for 90 days; services stop at the end unless the account is upgraded), budget alert USD 5/month at 50/90/100% scoped to the project, APIs (Run, Artifact Registry, Secret Manager, IAM Credentials, Billing Budgets), Artifact Registry Docker repository `readout` in europe-west1.
- Cloudflare: private bucket `readout-audio` (WEUR, Standard), Object Read & Write token scoped to it.
- Secret Manager: `r2-access-key-id` (32 chars) and `r2-secret-access-key` (64 chars), automatic replication; runtime service account `readout-run` with `roles/secretmanager.secretAccessor` on those two secrets only.
- docs/deploy.md steps 1–4 written. Next (TASK-008): build for linux/amd64, push, deploy with `--service-account readout-run`, `--set-secrets`, `STORE=r2`, `ELEVENLABS_FAKE=0`, max 1 instance; then check the same-key copy and the X-Forwarded-For entry on the real service.

## [2026-12-20 14:20] TASK-008: first deploy
- Live at https://readout-634309285561.europe-west1.run.app (europe-west1, min 0, max 1, 1 vCPU, 512 MiB, runtime account readout-run, STORE=r2, R2 secrets from Secret Manager, no ElevenLabs key).
- "Container import failed" on the first try: Docker 29's containerd image store pushed an OCI manifest whose base-image layers kept Docker media types. Switching Colima to the classic store fixed it (`containerd-snapshotter: false`); `docker manifest inspect … | grep -c vnd.oci` → 0. This was my diagnosis from the manifest; the successful deploy after the switch confirms it.
- Free checks: /health ok; /healthz is Google's own 404 page; 8 voices; /v1/me without key 401; a document post with a fake key wrote its spec to R2 (200, ~1 s).
- X-Forwarded-For (temporary logging image, IPs only seen by the maintainer): '10.9.8.7, <caller>' with a forged first entry, nothing after; socket 169.254.x.x. Rule from TASK-005 confirmed.
- Cold start 5.7 s after 20 minutes idle; warm ~0.48 s. Min instances stays 0: the app's launch calls warm it up.
- The same-key copy check on real R2 moved to TASK-014 (needs generated audio).

## [2026-12-20 15:00] TASK-009: release build points at Cloud Run
- `readout.releaseBaseUrl` = https://readout-634309285561.europe-west1.run.app. The release dex contains it and not localhost.
- Device check on the Pixel 7 Pro with a release build signed with the debug key (scratch copy, for testing only; installed over the debug build, data kept): the key check showed the account's real credit balance through the hosted server, and the voice list loaded. Free calls only.
- The Pixel now runs this release build; TASK-014's real-API run can use it as is. The adb helper script in the scratchpad was lost with the scratchpad; plain adb commands were used.

## [2026-12-20 20:00] REVIEW-002: deploy cycle reviewed
- PASS-WITH-FIXES. FIX-006 (7b1c13a): uv pinned to 0.13.17, user created before the app, STORE_DIR defaults to /tmp. FIX-007 (701ec11): deploy guide fixes ($URL, build path, no personal location, no forward reference, a warning against mixing architectures). Personal details removed from these records.
- **For TASK-014** (the real-API run), two extra checks: (1) post a played document again and check in Cloudflare that the chunk's audio LastModified moved (R2 accepts a copy onto the same key); if not, a FIX re-uploads instead. (2) Interrupt a fresh chunk after its first bytes, wait a few minutes, and check its audio is in R2; if not, redeploy with `--no-cpu-throttling` and note it in docs/deploy.md.
- The signing setup is in `git stash` ("signing setup") for the release feature.

## [2026-12-20 22:30] TASK-010 to TASK-012: keyless deploys and retention
- TASK-010 (3e514a1): Workload Identity Federation: pool `github`, provider `readout` trusting only repository id 1495188527 on refs/heads/main; deployer `readout-deploy` with registry writer on `readout`, Cloud Run developer on the `readout` service, and act-as on `readout-run`.
- TASK-011 (c3292ab): `deploy.yml` runs after `backend` passes on a push to main (workflow_run), or by hand on main. Buildx amd64 without attestations, tag = commit SHA, deploy, /health check. Project id, deployer and provider are repository secrets (masked in public logs); region is a variable. Registry cleanup policy keeps the newest three images. **Still to prove:** the first run after this cycle merges (Run workflow on main).
- TASK-012: R2 lifecycle rules `specs-88-days` (specs/) and `audio-90-days` (audio/), enabled. The 90-day promise is now enforced.

## [2026-12-20 22:20] TASK-014: real-API run against the hosted server
- Budget 500 credits, **245 spent** (81 + 82 + 82 per the server's `stored chunk` logs; about 0.4 credits per character).
- Pixel 7 Pro, release build, 3-chunk document (616 characters). Typing: a system Autofill popup took focus on the first keystrokes and swallowed characters; the text went in with 40-character batches, each checked against the field, dismissing the popup by tapping the title bar (no screenshot taken while the popup showed).
- **Time to first audio through Cloud Run:** fresh 2,808 ms; cached 959 ms; cached after 21 minutes idle 7,680 ms (cold start about +6.7 s; the app's launch calls usually warm the service first).
- **Disconnect (REVIEW-002 P2):** chunk 3 abandoned 0.3 s after the tap; the server's first byte came 1.5 s after the phone left and the audio was stored 0.3 s later. Generations outliving their request complete under Cloud Run's default CPU allocation, so `--no-cpu-throttling` is not needed. Generations take 1–2 s; a far slower one is the remaining (small) risk. The app counted chunk 3 as "not fetched" although ElevenLabs charged it (known limitation).
- **Same-key copy (TASK-002/008):** a second Generate of the same text showed every chunk cached (~0 cr) and moved all three audio objects' Modified time to 21:53:59–21:54:00. R2 resets the age on a copy onto the same key.
- **Side effect found:** the copy (`MetadataDirective=REPLACE`, no `ContentType`) cleared the objects' content type in R2. Harmless now; the fix is `ContentType="audio/mpeg"` on the put and the copy.
- Still pending: TASK-011's first deploy.yml run, after this cycle merges.

## [2026-12-20 23:30] REVIEW-003: ci cycle reviewed
- BLOCKED on a P0, now fixed: "until 90 days after anyone last generates the same text" ignored audio first written at a chunk's first play. FIX-009 (1a20495) rewords it everywhere to "…generates the same text or first plays its audio". FIX-010 (5fbc8b2) corrects a mutant that died of a TypeError. FIX-011 (99a7073): the provider's condition also requires `workflow_ref` = deploy.yml on main.
- **After the merge:** run deploy.yml by hand on main (Actions → deploy → Run workflow). It proves TASK-011 (the workflow, `run.developer` on the service is enough) and FIX-011 (the ref and workflow_ref claims), and ships FIX-008 and FIX-009's backend README note to the service.

## [2026-12-21 00:10] First automatic deploy
- Merging PR 13 changed backend/ on main, so the backend workflow ran and deploy.yml followed through workflow_run (run 50658312227), with no manual start. Every step passed: federation (all three conditions, including workflow_ref), Buildx build and push tagged 7473c45, gcloud run deploy (run.developer on the service alone is enough), /health on the new revision. FIX-008's content types are live.
- Hosting is complete: every item is done. Next is Phase 4 (qa.md), then the release feature (the signing stash, release.yml, the top-level README and the About screen's first link).

## [2026-12-21 00:30] Phase 4: QA instructions written
- qa.md: setup (service URL, release build, accounts, credit budget, which checks are free), 17 test cases (service, app with real credits, retention, deploys), edge cases (forks and other branches can't deploy, forged X-Forwarded-For, expiry paths, R2 failures, missing settings, trial end) and regression checks.
