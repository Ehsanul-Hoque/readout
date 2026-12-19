# hosting

Source: `docs/plans/2026-12-13-readout-v1-design.md` (approved 2026-12-13), mainly §2 (hosting decision), §5 (store, retention, concurrency, rate limiting), §6 (config) and §9 (infrastructure, CI and deploy). That doc wins if this file disagrees with it, except where this file records a later decision (marked **Later decision**).

## What

Put the Readout backend (`backend/`, finished in backend-core) on the internet, so a reviewer can install the APK, enter their own ElevenLabs key and use it:

- the FastAPI app in a Docker image on **Google Cloud Run** (service `readout`);
- chunk specs and audio in **Cloudflare R2** (bucket `readout-audio`) through a new `R2Store`, behind the existing `AudioStore` protocol (`DiskStore` stays for local development and tests);
- an automated deploy from GitHub Actions when `backend/` changes on `main`;
- the Android release build pointed at the Cloud Run URL;
- a step-by-step tutorial, `docs/deploy.md`.

## Why

- Without a hosted backend, the APK does nothing on a reviewer's phone: hosting is one of the things the design says is never cut.
- The author is new to Cloud Run and wants to **learn it through this project**. The author runs every console and `gcloud` step themselves; Claude explains what each step does and why, and writes it up as `docs/deploy.md` (see the working method in memory and the design doc).
- It shows production habits a reviewer looks for: no secrets in the repo or image, least-privilege service accounts, keyless CI auth (Workload Identity Federation), and a cache that can't be abused as free storage.

## In scope

- **R2Store** (code, test-first):
  - the same five operations as `DiskStore` (put/get spec, audio size, ranged read, write audio), over the S3 API (design: `aioboto3`, or `boto3` in a thread);
  - writes buffer the chunk in memory and `put_object` only when the upstream stream completes, so a dropped connection never leaves a truncated "hit";
  - ranged reads for the player's `Range` requests;
  - tests against a local S3 stand-in or a stubbed client, never the real bucket in CI.
- **Config:** `STORE=disk|r2` and the `R2_*` settings (account/endpoint, bucket, access key id, secret) through `pydantic-settings`, secrets as `SecretStr`. `ELEVENLABS_KEY` is never set on Cloud Run; `ELEVENLABS_FAKE=0` there.
- **Docker image:** a small image for the app (uv, Python 3.12), listening on Cloud Run's `$PORT`, no `.env` and no key inside.
- **Cloud Run service:** min instances 0, **max instances 1** (the in-flight dedupe and the upstream semaphore are per instance), small CPU and memory, a region near the author, unauthenticated invocations (the app is public; credits are protected because every paid call needs the caller's own key).
- **Secrets and IAM:** the R2 credentials in Secret Manager, mounted as environment variables; a runtime service account with only Secret Manager access; a separate deployer service account for CI.
- **CI deploy:** `deploy.yml`, on push to `main` touching `backend/`, after the backend checks pass: build the image, push it to Artifact Registry, `gcloud run deploy`. Authenticates with Workload Identity Federation, so there is no JSON service-account key anywhere.
- **Android release URL:** set `readout.releaseBaseUrl` (today the placeholder `https://readout.invalid` in `android/gradle.properties`) to the Cloud Run URL.
- **`docs/deploy.md`:** the tutorial, written as the author goes: GCP project and billing, enabling the APIs, Artifact Registry, the first manual build and deploy, R2 bucket and token, Secret Manager, service settings, the runtime service account, then Workload Identity Federation and the switch to `deploy.yml`. Each step says *what* and *why* (containers, scale to zero and cold starts, secrets, IAM, keyless CI auth).

## Later decision (2026-12-19): owed to the Android app

- **90-day retention.** The app's About screen and the warning under Home's text field already promise that the server keeps text and audio "for up to 90 days". No code enforces that today (the local `DiskStore` keeps everything). An **R2 lifecycle rule** must delete objects after 90 days, and it must be in place **before any release build ships**. It has to cover both what the store keeps: chunk specs (which hold the text) and audio.
- An expired chunk already works end to end: the server answers 404, the app re-posts the document for free, and asks again before generating anything that would cost credits (android-app TASK-020 and FIX-021). The PRD should decide what happens when a spec and its audio expire on different days.
- If a different period is chosen, the About screen and the Home warning change in the same piece of work.

## Out of scope (later features)

- Signed release APK, `release.yml`, the GitHub Release, the top-level README with measured numbers and the demo GIF: the **release** feature. (When it writes the top-level README, the About screen gains it as its first link.)
- A custom domain, a CDN in front of R2, multiple regions, autoscaling beyond one instance.
- Monitoring dashboards and alerting beyond Cloud Run's built-in logs and metrics.
- Any server-side ElevenLabs key or shared credits (design decision A: the user's own key, always).

## Open points for the PRD

- How to split the work into cycles (for example: R2Store and config; image and first manual deploy; secrets, IAM and CI deploy; release URL, retention check and tutorial polish).
- **Client IP behind Cloud Run.** The per-IP limit on `POST /v1/documents` reads `request.client.host`. Behind Cloud Run's front end that may be the proxy, not the caller; check the Cloud Run docs for `X-Forwarded-For`, and whether uvicorn needs `--proxy-headers` and which forwarded IPs to trust.
- **Reserved paths.** Check the Cloud Run docs on reserved URL paths: the backend serves `/healthz`, and some paths ending in `z` are reserved there.
- **Cold starts and time to first audio.** Scale to zero means a first request can wait a few seconds for the container. Measure it, and decide whether that is acceptable or min instances should be 1 (which costs money).
- **Budget.** A billing alert or budget on the GCP project, and R2's free tier limits, so the demo can never run up a bill.
- **Real-API check after deploy.** One short check from a phone against the hosted server with the author's key, with a credit budget agreed beforehand.
- Region choice, and the exact CPU and memory.
