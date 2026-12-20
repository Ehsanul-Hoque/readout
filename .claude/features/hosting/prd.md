# hosting — PRD

Source: `idea.md` in this folder and the approved design `docs/plans/2026-12-13-readout-v1-design.md` (§2, §5, §6, §9). Decisions made in the PRD interview on 2026-12-19 are recorded here and win over the design doc where they differ (the health path, the client IP, the retention rule and its wording).

## Problem Statement

A reviewer at ElevenLabs installs the Readout APK, enters their own ElevenLabs key and pastes some text. Today nothing happens: the release build points at a placeholder address, and the backend only runs on the author's laptop. The app is the reviewer's only way to see the backend, so without a hosted server the whole project is invisible.

The author has never deployed to Cloud Run and wants to learn it properly through this project, with each step understood well enough to explain in an interview. The server must be public (anyone with the APK can use it), yet it must never spend the author's money or credits, never hold a key, and keep its promise that stored text and audio expire.

## Solution

The existing FastAPI backend runs as a Docker image on Google Cloud Run (service `readout`, region `europe-west1`, at most one instance, scaling to zero), with chunk specs and audio in a Cloudflare R2 bucket (`readout-audio`) behind the existing store interface. Secrets live in Secret Manager; the runtime has only the permissions it needs; GitHub Actions deploys each change to `main` through Workload Identity Federation, with no service-account key file anywhere. An R2 lifecycle rule deletes stored text and audio 90 days after their last write, the server keeps each chunk's audio at least as fresh as its text so an expiry can never cause an unasked-for charge, and the app's privacy copy says exactly what that means. The Android release build points at the Cloud Run address.

The author runs every console and `gcloud` step, guided; `docs/deploy.md` records each step with what it does and why, so another developer could repeat it.

## User Stories

### Reviewer

1. As a reviewer, I want the release APK to reach a public Readout server, so that I can use the app with my own key without running anything myself.
2. As a reviewer, I want the first audio to start within a few seconds even when the server was idle, so that the demo doesn't feel broken.
3. As a reviewer, I want my key to be used only for my own requests and never stored on the server, so that I can trust a public demo with it.
4. As a reviewer, I want the app's privacy note to say exactly how long my text and audio stay on the server, so that I can decide what to paste.
5. As a reviewer, I want a chunk the app shows as cached to never be charged again without asking me, even after the server's storage expires, so that the consent rule holds on the hosted server too.
6. As a reviewer, I want audio someone already generated to replay free and fast from the hosted cache, so that I see the shared cache working.
7. As a reviewer, I want my posting rate limited per caller, not shared with every other user, so that someone else's traffic can't lock me out.

### Author (learning Cloud Run)

8. As the author, I want to run each setup step myself with an explanation of what it does and why, so that I learn Cloud Run rather than copy commands.
9. As the author, I want a tutorial in the repo, `docs/deploy.md`, written as I go, so that I can repeat the setup and explain it in an interview.
10. As the author, I want a first manual build and deploy before any automation, so that I understand the pieces that CI later runs for me.
11. As the author, I want CI to deploy every change to `backend/` on `main` after its checks pass, so that the hosted server always matches the code.
12. As the author, I want CI to authenticate without a service-account key file, so that there is no long-lived secret to leak.
13. As the author, I want the R2 credentials kept in Secret Manager and given only to the running service, so that they are never in the repo, the image or the workflow.
14. As the author, I want a budget alert on the Google Cloud project and R2 kept inside its free tier, so that the demo can never run up a bill.
15. As the author, I want the server to scale to zero when idle, so that it costs nothing when nobody is using it.
16. As the author, I want exactly one instance at most, so that the server's in-memory deduplication and upstream limit still hold.

### Developer

17. As a developer, I want the server to pick its store from configuration (local disk or R2), so that development and tests keep running offline while production uses R2.
18. As a developer, I want the R2 store to pass the same behaviour tests as the disk store, so that switching stores can't change how the server behaves.
19. As a developer, I want R2 writes to happen only once a chunk's stream completes, so that a dropped connection never leaves a truncated file served as a cache hit.
20. As a developer, I want ranged reads from R2, so that the player's seeking and resuming keep working.
21. As a developer, I want the R2 tests to run against a local S3 stand-in in CI, so that no test touches the real bucket or needs credentials.
22. As a developer, I want the backend's health endpoint on a path Cloud Run doesn't reserve, so that health checks and the app's checks reach the service.
23. As a developer, I want the per-IP limit to use the caller's real address from Cloud Run's forwarding header, read in a way a caller can't forge, so that the limit works behind the proxy.
24. As a developer, I want a small Docker image with no `.env`, key or credentials inside, so that the image is safe to push to a registry.

### Android

25. As the author, I want the release build's server address set to the Cloud Run URL, so that the signed APK in the release feature works out of the box.
26. As a user, I want the About screen and the warning under Home's text field to describe retention the same way, so that the app never contradicts itself.

## Implementation Decisions

### Storage

- **`R2Store`**, a new implementation of the existing `AudioStore` protocol (put/get spec, audio size, ranged read, write audio), next to `DiskStore`. It talks to R2 over the S3 API with `boto3`, each call run in a worker thread (as `DiskStore` already does with file I/O), rather than adding an async S3 library. Objects mirror `DiskStore`'s layout: `specs/<key>.json` and `audio/<key>.mp3`; keys are checked as 16 lowercase hex characters before use, as today.
  - **Writes:** audio is collected in memory (chunks are well under 1 MB) and uploaded with one put only after the upstream stream completes; a failed or cancelled stream uploads nothing.
  - **Reads:** `audio_size` is a HEAD (a missing object is `None`); ranged reads use the S3 `Range` header; a missing spec reads as `None`.
  - **Expiry order (decided 2026-12-19):** when a spec is written and the chunk's audio already exists, the store also rewrites the audio's age (a server-side copy of the object onto itself), so audio is never older than its spec. Today's serving order (audio first; spec only when the audio is missing) then makes every expiry safe: a missing spec with audio present still plays free; a missing spec and audio gives a 404, which the app answers with a free re-post. Audio can no longer expire while its spec lives on, which would have made the next play generate and charge for a chunk the app shows as cached. `DiskStore` never expires anything and needs no change.
- **Configuration:** `STORE=disk|r2` (default `disk`) and `R2_ACCOUNT_ID` (or endpoint), `R2_BUCKET`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY` (a `SecretStr`), validated at startup: `STORE=r2` without the R2 settings fails fast with a clear message. The app factory picks the store from settings. `ELEVENLABS_KEY` is never set on Cloud Run, and `ELEVENLABS_FAKE=0` there.

### Serving on Cloud Run

- **Health path:** `/healthz` becomes `/health`. Cloud Run reserves some paths ending in `z` and advises avoiding them all. Any test, README or contract row that names the old path changes with it.
- **Client IP for the per-IP limit:** `POST /v1/documents` is limited per caller IP, read today from the socket, which behind Cloud Run is the proxy. The server takes the caller from `X-Forwarded-For`, using the entry Cloud Run appends rather than the first one (earlier entries come from the caller and can be forged); locally, with no header, it keeps using the socket address. Which entry Cloud Run appends is confirmed on the first manual deploy by logging the header once (without any key) before the rule is finalised.
- **Docker image:** Python 3.12 slim with uv, dependencies installed from `uv.lock` without dev tools, the app run with uvicorn on `$PORT`. A `.dockerignore` keeps `.env`, caches, tests and the local audio cache out. The image runs as a non-root user.
- **Cloud Run service:** `readout` in `europe-west1` (a tier-1 price region close to London), min instances 0, max instances 1, small CPU and memory (starting at 1 vCPU and 512 MiB, adjusted after measuring), unauthenticated invocations allowed, request timeout long enough for a chunk to stream. Streaming responses go straight through to the app.
- **Cold starts:** scale to zero means the first request after idle waits for the container to start. That time is measured after the first deploy and recorded; min instances stays 0 unless the measurement makes the demo unusable (deciding otherwise is the author's call, since it costs money).

### Secrets, identity and deploy

- **Secret Manager** holds the R2 access key id and secret, mounted into the service as environment variables. Nothing secret is in the repo, the image, the workflow or the service's plain environment.
- **Runtime service account:** its own account with only read access to those secrets (it needs nothing else: R2 is reached with its own credentials).
- **Artifact Registry:** one Docker repository in the same region for the image.
- **First manual deploy** with `gcloud`, before any automation, to learn each piece.
- **`deploy.yml`:** on push to `main` touching `backend/` (or the workflow itself), after the backend's lint and tests pass in the same workflow run: build the image, push it to Artifact Registry tagged with the commit SHA, and `gcloud run deploy` that image. Authentication is Workload Identity Federation: a pool and provider trusting only this GitHub repository's `main` branch, and a deployer service account with only the roles it needs to push images and deploy the service (and act as the runtime account). No JSON key exists.
- **Budget:** a Google Cloud budget alert at $5 a month on the project. R2 stays inside its free tier (10 GB-month storage, 1 million writes and 10 million reads a month, no egress charge).

### Retention and the app's copy

- **R2 lifecycle rules (amended 2026-12-19 after REVIEW-001):** two prefix rules: `specs/` deleted 88 days after its last write, `audio/` 90 days after. They must be in place before any release build ships. Cloudflare removes expired objects "typically within 24 hours" and in no stated order, so one rule for both would let a chunk's audio be deleted before its equally old spec; a play in that window would generate, and charge for, a chunk the app shows as cached. The two-day margin makes the text always go first, which is safe: a spec missing with its audio present still plays free, and the next Generate writes the spec again and refreshes the audio.
- **What "90 days" really means (decided 2026-12-19):** the age resets on every write and never on a read. A spec is rewritten whenever anyone generates the same text (including the app's automatic re-post after a 404), and its audio is refreshed with it (before the spec is written, so a failed refresh never leaves a spec newer than its audio). Plays don't count. So text stays until 88 days and audio until 90 days after anyone last generated the same text (audio first written later, at a chunk's first play, counts from that play; amended 2026-12-20 after REVIEW-003), which the copy states as "until 90 days after anyone last generates the same text or first plays its audio", not 90 days from one user's generation, and not 90 days from the last play.
- **Rewording:** the About screen's Cache section and the warning under Home's text field change together to say that, for example: "Text and generated audio stay on the server until 90 days after anyone last generates the same text, and replay for anyone who submits it." The backend README's privacy note and the Android README match. The wording stays short and never overclaims.

### Android

- `readout.releaseBaseUrl` in `android/gradle.properties` changes from the placeholder `https://readout.invalid` to the Cloud Run service URL. The debug build keeps `http://localhost:8000`.

### Real-API check

- After the deploy, one short check from a phone (release build or a debug build pointed at the hosted URL) with the author's restricted key and a credit budget agreed beforehand: generate, a fresh chunk, the same chunk again from the cache, time to first audio warm and after idle, and the credits charged. The key never leaves the phone.

### Tutorial

- `docs/deploy.md` grows with each step, in the order the author runs them: project and billing, budget alert, APIs, Artifact Registry, the image and first manual deploy, R2 bucket, token and lifecycle rule, Secret Manager and the runtime account, service settings, Workload Identity Federation and the deployer account, then `deploy.yml`. Each step gives the command or console path, what it does, why, and how to check it worked. It names placeholders (project id, region, account names) instead of the author's real identifiers where those are private.

### Cycles

- **storage:** `R2Store`, configuration and store choice, the expiry-order rule.
- **deploy:** `/health`, client IP, Dockerfile, the first manual deploy, Secret Manager and the runtime account, the release URL, the cold-start measurement.
- **ci:** Workload Identity Federation, `deploy.yml`, the lifecycle rule, the retention rewording, and the real-API check.
- Each cycle ends with its own review by the `readout-code-reviewer` agent and its own PR.

## Testing Decisions

- **Principle:** as in the rest of the project, test behaviour through public interfaces and only what can silently go wrong; every tested item carries a mutation spec run with `mutate-python.py`, and every mutation must be killed.
- **R2Store** runs the same behaviour tests as `DiskStore` (the existing store tests made to run against both stores): spec round trip, missing spec, audio size and missing audio, ranged reads, a write that completes, a write whose stream fails stores nothing, and key checking. R2 is stood in for by `moto`'s local S3 server (a dev dependency), so CI needs no credentials and never touches the real bucket.
- **Expiry order:** writing a spec whose audio exists makes the audio's last-modified time at least the spec's; writing a spec with no audio creates nothing else.
- **Configuration:** `STORE=r2` without its settings fails with a clear message; `STORE` picks the store.
- **Client IP:** the per-IP limit keys on the address Cloud Run appends to `X-Forwarded-For`, a forged first entry doesn't change which bucket a caller lands in, and with no header the socket address is used.
- **Health path:** `/health` answers; the old path is gone.
- **Not unit-tested:** the Dockerfile (proved by building and running the image locally and by the deploy), the Cloud Run, IAM, Secret Manager and lifecycle settings (checked by hand and recorded in `docs/deploy.md` and `progress.md`), `deploy.yml` (proved by a real run), and the Android copy change (checked on a device).
- **Prior art:** the backend's pytest suite and its mutation specs (backend-core), especially the store tests and the limit tests.

## Out of Scope

- Signed release APK, `release.yml`, the GitHub Release, the top-level README and the demo GIF: the **release** feature.
- A custom domain, a CDN in front of R2, more than one region or instance, and autoscaling.
- Monitoring dashboards and alerting beyond Cloud Run's built-in logs and metrics and the budget alert.
- Any server-side ElevenLabs key or shared credits.
- Moving the in-memory deduplication and rate limits to shared storage (they stay correct because the service is capped at one instance).

## Further Notes

- **Sources checked on 2026-12-19:** Cloud Run known issues (reserved paths: avoid paths ending in `z`); Google Cloud load-balancer and Cloud Functions header docs (`X-Forwarded-For`: Google appends the caller's address; earlier entries are unverified); Cloudflare R2 object lifecycles (objects usually removed within 24 hours of expiry) and R2 pricing (free tier as above). Cloud Run's exact `X-Forwarded-For` behaviour is confirmed on the first deploy, not assumed.
- **Working method:** the author runs every cloud step; Claude explains and writes the tutorial, and never runs `gcloud`, console or Cloudflare commands that change the author's accounts. No key, credential or account identifier goes into chat, commits or logs.
- **The Android app's open promise:** the 90-day lifecycle rule is the obligation recorded in the android-app PRD's Further Notes; this feature closes it, along with the rewording.
- **For the release feature:** the top-level README links from the About screen (android-app Further Notes) and the signed APK built against the URL set here.

## Update Log

### [2026-12-19] Two lifecycle rules with a margin, and R2 robustness (REVIEW-001)
- **Why:** the storage review found that one 90-day rule for the whole bucket expires a chunk's spec and its refreshed audio together, and Cloudflare deletes expired objects within about a day in no set order, so audio could go first and a play would charge for a chunk the app shows as cached. It also found smaller R2 robustness gaps.
- **What changed:** the Retention decision now uses two prefix rules (`specs/` 88 days, `audio/` 90 days); the refresh happens before the spec is written. Storage fixes FIX-001 to FIX-005 (empty R2 settings, S3 errors never read as missing, audio vanishing mid-read raises, refresh order, R2 client timeouts). TASK-008 also confirms on the real bucket that a copy onto the same key resets an object's lifecycle age.
- **Superseded items:** none (TASK-012 records the two rules in its actual steps when built).

### [2026-12-20] Checks added to the real-API run (REVIEW-002)
- **Why:** two behaviours can only be seen with generated audio, which costs credits: whether R2 accepts a copy onto the same key (the refresh that keeps audio as fresh as its spec), and whether a generation that outlives its request finishes on Cloud Run, which gives CPU only during requests by default.
- **What changed:** the real-API check also posts a played document again and checks the audio's last-modified time moves (else the refresh re-uploads), and interrupts a fresh chunk after its first bytes, then checks its audio reached R2 (else the service runs with `--no-cpu-throttling`). The Docker image pins uv exactly and defaults `STORE_DIR` to /tmp.
- **Superseded items:** none.

### [2026-12-20] Retention wording counts first plays; deploy token limited to deploy.yml (REVIEW-003)
- **Why:** the ci review found the wording "until 90 days after anyone last generates the same text" untrue: Generate writes only the text, and a chunk's audio is first written at its first play, which starts its own 90 days. It also suggested limiting the federation to the deploy workflow.
- **What changed:** the retention decision and the copy now read "until 90 days after anyone last generates the same text or first plays its audio" (FIX-009). The provider's condition also requires the deploy workflow's `workflow_ref` (FIX-011). FIX-010 corrects a mutation spec.
- **Superseded items:** none.
