# hosting — QA instructions

The Readout backend on Google Cloud Run (service `readout`, `europe-west1`), chunk specs and audio in the Cloudflare R2 bucket `readout-audio`, deployed from `main` by `.github/workflows/deploy.yml` through Workload Identity Federation. Setup and reasoning are in `docs/deploy.md`.

## Setup

- **Service URL:** `https://readout-634309285561.europe-west1.run.app` (public; it ships in the release APK).
- **App:** a release build (it points at the service URL; until the release feature adds signing, sign it locally with the debug key as in `docs/deploy.md`). Debug builds talk to `localhost:8000` instead.
- **Accounts (cloud checks only):** `gcloud` logged in to the project (set `PROJECT_ID`, `REGION=europe-west1`); the Cloudflare dashboard for R2. Never paste identifiers or token values into tickets or chats.
- **Credits:** paid cases need your own restricted ElevenLabs key (Text to Speech access) with a credit limit, and a budget agreed before testing. Keep texts short; record the credits used.
- **Free checks** need no key: `/health`, `/v1/voices`, `/v1/me` without a key, and posting a document with any well-formed fake key (the server only checks the format and never calls ElevenLabs for a post).

## Test cases

### The service

1. **Health.** `curl $URL/health`. *Expected:* `{"status":"ok"}`.
2. **Reserved path.** `curl -i $URL/healthz`. *Expected:* Google's own HTML 404 page (Cloud Run reserves it), not the app's JSON.
3. **Voices.** `curl $URL/v1/voices`. *Expected:* eight voices, each with a `preview_url`.
4. **No fallback key.** `curl -i $URL/v1/me` with no `X-ElevenLabs-Key`. *Expected:* 401 "Send your ElevenLabs API key…". The hosted server holds no key.
5. **Free post.** `POST $URL/v1/documents` with `X-ElevenLabs-Key: sk_` + 48 zeros and a short text. *Expected:* 200 with a manifest; R2 gains `specs/<hash>.json` (type `application/json`); no credits spent anywhere.
6. **Per-IP limit.** Post more than 20 documents within a minute from one machine. *Expected:* 429 with `Retry-After`. A different network (or phone on mobile data) still gets its own budget.

### Through the app (paid; agreed budget)

7. **Key check.** Release build, Home with your key. *Expected:* your real credit balance (it comes from ElevenLabs through the service).
8. **Fresh chunk.** Generate a 2–3 paragraph text (each paragraph over 200 characters), play chunk 1. *Expected:* time to first audio about 3 s (Logcat `TTFA … miss`); the row becomes "fresh · N cr" with N about 0.4 per character; R2 gains `audio/<hash>.mp3` (type `audio/mpeg`); Cloud Run logs `stored chunk=<hash> … credits=N`.
9. **Cached replay.** Play chunk 1 again. *Expected:* about 1 s to first audio (`hit`), "spent" unchanged.
10. **Cold start.** Leave the service unused for 20 minutes, then replay a cached chunk. *Expected:* about 7–8 s to first audio (`hit`); later plays fast again.
11. **Abandoned chunk.** Tap an uncached chunk and switch to a cached one within half a second. *Expected:* within a few seconds R2 still gains that chunk's audio and the logs show `stored chunk=…` (the generation finishes after the request ends). The app may show it "not fetched" although it was charged (known limitation).
12. **Same text again.** Generate the exact same text a second time. *Expected:* "~0 cr to play"; every played chunk plays free; in R2, each of those audio objects' Modified time moves to the moment of the post, and its type stays `audio/mpeg`.

### Retention

13. **Rules in place.** Cloudflare → `readout-audio` → Settings → Object lifecycle rules. *Expected:* `specs-88-days` (prefix `specs/`, delete after 88 days) and `audio-90-days` (prefix `audio/`, delete after 90 days), both enabled.
14. **Copy in the app.** Home warning and About → Cache. *Expected:* both say text and audio stay "until 90 days after anyone last generates the same text or first plays its audio".

### Deploys

15. **Automatic deploy.** Merge a change under `backend/` to `main`. *Expected:* Actions shows `backend` then `deploy`; `deploy` passes every step (auth, build and push, deploy, `/health`); `gcloud run revisions list --service=readout --region=$REGION` shows a new revision whose image tag is the merge commit's SHA.
16. **Manual deploy.** `gh workflow run deploy.yml --ref main`. *Expected:* the same steps pass.
17. **Image cleanup.** `gcloud artifacts docker images list "$REGION-docker.pkg.dev/$PROJECT_ID/readout" --include-tags` a day after several deploys. *Expected:* no more than three images.

## Edge cases

- **A pull request** (including from a fork, even a branch named `main`) runs `backend` checks but never `deploy`.
- **A manual run from another branch** (`gh workflow run deploy.yml --ref <branch>`) fails at the auth step: the federation trusts only `deploy.yml` on `main`.
- **A failing backend check on main** means no deploy (the `deploy` job is skipped).
- **A forged `X-Forwarded-For`** first entry doesn't buy a new document budget (the server uses the entry Google appends last).
- **An expired chunk** (spec gone, audio present): still plays free. Spec and audio gone: the app re-posts for free and asks before paying again.
- **A failed R2 write** (credentials revoked, bucket unreachable): the request fails with a server error; nothing is stored as a truncated "hit" and no error is read as "missing" (which would charge again).
- **Missing R2 settings:** a deploy with `STORE=r2` and an empty or absent R2 setting fails at startup naming what is missing; the previous revision keeps serving.
- **The trial ends:** the budget alert only warns; when the free trial ends the billing account must be upgraded or the service stops.

## Regression checks

- Backend: `cd backend && uv run ruff check && uv run ruff format --check && uv run pytest` (store tests run on disk and on moto's S3).
- Android: `cd android && ./gradlew testDebugUnitTest lintDebug spotlessCheck assembleDebug`.
- Local development still works without any cloud account: the fake backend with `STORE=disk` (the default) and `adb reverse tcp:8000 tcp:8000`, as in `android/README.md`.
- The Docker image: `docker build --platform linux/amd64 -t readout-backend backend` and run it with `-e ELEVENLABS_FAKE=1`; a document post works without `STORE_DIR`.
- No key anywhere: the service's logs carry only 8-character key fingerprints; no `ELEVENLABS_KEY` on the service (`gcloud run services describe readout --region=$REGION`).
