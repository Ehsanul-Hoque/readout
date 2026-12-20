# deploy — Review Report
2026-12-20 · Base ref: `dd2e209` (main after the storage cycle, given by the caller) · Branch `hosting/deploy`

Covered: 6 commits `37dc7a3..a6a1e0a` (TASK-004 to TASK-009). 18 files, +356/-29: `backend/app/{limits,main}.py`, `tests/test_api_{basics,limits}.py`, `backend/Dockerfile`, `backend/.dockerignore`, `backend/README.md`, `docs/deploy.md` (new), `android/gradle.properties`, `hosting/mutations/TASK-005.json` and 8 re-anchored backend-core specs. Working tree: kanban.json and progress.md (status and actual steps, read as records), `.gitignore` (+`secrets/`). The stash "signing setup" was not touched. After the review the working tree also holds the doc fixes below.

## Verdict: PASS-WITH-FIXES

No P0 or P1. The hard rules hold. The hosted server has no ElevenLabs key: there is none in the Dockerfile, the deploy command or `--set-env-vars`, and `ELEVENLABS_FAKE=0` without a key gives 401, confirmed live in TASK-008. Logs carry only the key's fingerprint. The image has no `.env`. `caller_ip` is right for Cloud Run without a load balancer, and uvicorn's proxy handling doesn't interfere with it. One P2 needs a decision: a generation whose caller disconnects keeps running as background work, and Cloud Run throttles background work by default (finding 1). The rest are P3 doc and Dockerfile nits. Two of them are fixed in the working tree.

## Resolution
All findings are resolved or scheduled (maintainer decision, 2026-12-20: every recommendation).
- **#1 (P2)** goes into TASK-014's real-API run: interrupt a fresh chunk after its first bytes, wait a few minutes, and check whether its audio reached R2. If it didn't, redeploy with `--no-cpu-throttling` (CPU kept while idle, a small cost) and record it in docs/deploy.md. The PRD's Update Log notes it.
- **#2, #3, #5** and the location in **#4**: FIX-007 (`701ec11`). The credit balance and the ISP note were removed from the hosting progress, kanban and this report; the android-app records committed earlier keep their balances.
- **#6, #7, #8**: FIX-006 (`7b1c13a`). Checking it found a build without `--platform` had cached an arm64 uv image that the next amd64 build copied in (build time only; the deployed image was unaffected); docs/deploy.md now warns about mixing architectures.
- **#9** won't fix: only the first `X-Forwarded-For` line is read; document posts spend nothing.

## Findings
| # | Severity | Category | Location (file:line) | Finding | Fix status |
|---|---|---|---|---|---|
| 1 | P2 | C / D | `backend/app/chunks.py:224-256` (`_generate`), `docs/deploy.md:130-135` | When the caller disconnects mid-miss, the detached generation keeps running after the request has ended. With the deploy's default request-based billing, Cloud Run disables or severely limits CPU at that point. Until the next request arrives, the task cannot store the audio, even though ElevenLabs has already charged for it. | to be tested in TASK-014; --no-cpu-throttling if the audio is lost (maintainer decision, 2026-12-20) |
| 2 | P3 | docs | `docs/deploy.md:153-154` | Step 5's check used `$URL`, but nothing ever set it | fixed by the reviewer; committed as FIX-007 in 701ec11 |
| 3 | P3 | docs | `docs/deploy.md:125-126`, `:169` | Step 5 ran `cd backend` and then `docker build … .`. Step 7 builds with `… backend`, which fails from inside `backend/` because it looks for `backend/backend`. | fixed by the reviewer; committed as FIX-007 in 701ec11 |
| 4 | P3 | docs / privacy | `docs/deploy.md:186`; `progress.md` TASK-008/009; `kanban.json` TASK-009 | These public files hold personal details: "from [the author's country]" (the author's location), "[the real balance] credits left" (the author's real ElevenLabs balance) and the note about the author's [network provider]. None of it is a secret, but none of it is needed either. | fixed: deploy.md in FIX-007 (701ec11); records scrubbed in the review-close commit; earlier android-app records left as they are (maintainer decision) |
| 5 | P3 | docs | `docs/deploy.md:57` | "(step 9)" points to a step the ci cycle hasn't written yet | fixed as FIX-007 in 701ec11 |
| 6 | P3 | Dockerfile | `backend/Dockerfile:3` | `STORE_DIR` defaults to `.audio-cache` under `/app`, which the `readout` user can't write. `STORE=disk` without `-e STORE_DIR` starts and passes `/health`, then the first `POST /v1/documents` returns 500 (DiskStore creates its folders lazily). Cloud Run is unaffected (`STORE=r2`). | fixed as FIX-006 in 7b1c13a |
| 7 | P3 | Dockerfile | `backend/Dockerfile:4`, `:3` | `ghcr.io/astral-sh/uv:0.13` is a floating minor tag (local uv is already 0.14.0), and `python:3.12-slim` floats too | fixed as FIX-006 in 7b1c13a (uv 0.13.17) |
| 8 | P3 | Dockerfile | `backend/Dockerfile:15-16` | `useradd` comes after `COPY app`, so its layer is rebuilt on every code change. It's cheap but in the wrong order for caching. | fixed as FIX-006 in 7b1c13a |
| 9 | P3 | C | `backend/app/main.py:120` | `request.headers.get("X-Forwarded-For")` reads only the first header line. If a caller sends two `X-Forwarded-For` lines, the result depends on how Google's front end merges them, and that was not checked. Impact is low: the limited endpoint spends nothing. | won't fix, known limitation (maintainer decision, 2026-12-20) |

### 1 (P2): a disconnected miss finishes as background work, which Cloud Run throttles

**What happens.** A miss's audio is stored by the task `_start` creates, not by the request. When the caller stays connected, the response ends only after `write_audio` and `generation.finish()`: `_Generation.read` returns only once `done` is set. So normal plays are safe. When the caller disconnects mid-stream (a skip, Stop, or losing the network), the request ends at once and the task carries on as background activity. Google's docs, checked 2026-12-20:
- billing-settings: "With request-based billing, CPU is only allocated during request processing."
- tips/general: "when the Cloud Run service finishes handling a request, the instance's access to CPU will be disabled or severely limited … a later request to the same instance resumes any suspended background work."

The deploy command sets no billing mode, so the service uses request-based billing (the default).

**Why it matters.** ElevenLabs charged for the chunk when the stream started. If no request arrives before the idle instance is reclaimed, the only chance left is the SIGTERM path: `aclose` gives the task 8 s. Docs say shutdown is billed but don't say CPU is allocated then, and nothing shows that the upstream stream survives the pause. A lost write means the chunk was paid for and isn't cached, so the next play charges again. This is not a hard-rule breach: the manifest shows the chunk as uncached, so Play-all asks again through the confirm sheet. It is still money spent twice. In practice the app usually sends the next chunk's request right away, which resumes the task, so the risk is mostly a Stop or a network drop on the last request of a session.

**Options (maintainer's call):**
- (a) Measure it in TASK-014's real-API run: start a fresh chunk, kill the request after the first bytes, send nothing for a few minutes, then check that the audio object exists in R2 (or that a replay is a hit). If it holds, add one line to deploy.md step 5 saying why request-based billing is fine.
- (b) Deploy with `--no-cpu-throttling` (instance-based billing). Background work then always has CPU. The instance is billed for its whole life, including up to about 15 idle minutes after the last request. With min 0 and max 1 that probably stays inside the free tier, but check current pricing before choosing it.
- (c) Both: (a) first, and (b) only if the write is lost.

I recommend (a). It costs a few credits inside the budget TASK-014 already plans.

### 4 (P3): personal details in public files
Suggested wording: deploy.md step 8, "Measured on 2026-12-20 from [a region far from Belgium]", or no place at all. In progress.md and the kanban: "Home showed the account's real credit balance" without the number, and drop the ISP sentence. The project number in the Cloud Run URL (`gradle.properties`, progress.md) is fine. It has to ship in the APK anyway, and it grants nothing without IAM rights. If you'd rather not show it, Cloud Run usually also gives each service a `readout-<hash>-<region>.a.run.app` URL (`gcloud run services describe` lists it). That is optional.

## Auto-fixes applied (committed as FIX-007 in 701ec11)
- `docs/deploy.md` step 5: the deploy block now ends with `export URL=$(gcloud run services describe readout --region="$REGION" --format='value(status.url)')`, and the check quotes `"$URL/…"` (finding 2).
- `docs/deploy.md` step 5: the build runs from the repository root (`docker build --platform linux/amd64 -t readout-backend:amd64 backend`), the same as step 7, and the `cd backend` is gone (finding 3).

## Left for the maintainer
- **1:** see above. Option (a) goes in TASK-014.
- **4:** wording above.
- **5:** if the ci cycle doesn't land before deploy.md is read publicly, write "(set up later, for CI)" instead of "(step 9)". Otherwise leave it.
- **6:** add `ENV STORE_DIR=/tmp/audio-cache` next to `PYTHONUNBUFFERED=1`. Then `-e STORE_DIR` can come out of backend/README.md's Docker example. It costs nothing on Cloud Run, where `STORE=r2`.
- **7:** pin uv to the exact version the image was built and checked with (for example `ghcr.io/astral-sh/uv:0.13.<n>`, or by digest). A newer uv could change how `uv sync --locked` behaves under the same lockfile. Keep `python:3.12-slim` floating so the base image picks up security patches; this repo has no Renovate or Dependabot to bump a digest pin. Optionally pin `python:3.12.<n>-slim`.
- **8:** move `RUN useradd --create-home --uid 10001 readout` above `COPY pyproject.toml uv.lock ./`, with `USER readout` where it is now.
- **9:** for the next time the header is logged on the live service, send two `X-Forwarded-For` lines once and see what the container receives. If Google passes them through unmerged with the caller appended to the last line, read `", ".join(request.headers.getlist("X-Forwarded-For"))` instead. It isn't changed here because the right fix depends on that behaviour, which wasn't observed.

## Notes on what was checked and holds
- **`caller_ip` on Cloud Run:** the last entry is right with no load balancer in front. TASK-008 observed `10.9.8.7, <caller>` and a `169.254.x.x` socket. Uvicorn 0.56 has `proxy_headers=True` but trusts only `FORWARDED_ALLOW_IPS` (default `127.0.0.1,::1`), so it never rewrites `request.client` for a `169.254.x.x` peer, and the app reads the raw header. Don't set `FORWARDED_ALLOW_IPS` on the service. Edge cases: an empty header, `","` or a trailing comma give `""`, which falls back to the socket address (on Cloud Run the front end always appends, so this doesn't happen there). Spaces are stripped. IPv6 has no port, so it passes through unchanged. A forged first entry is ignored (tested).
- **Dockerfile:** non-root (uid 10001, `/app` read-only for it). `.dockerignore` keeps out `.env`/`.env.*`, `.venv`, tests and caches. Dependencies sit in their own layer. `exec` makes uvicorn PID 1, so SIGTERM reaches the lifespan's `chunks.aclose()`. `--locked --no-dev` keeps moto and pytest out.
- **deploy.md commands:** `read -rs` plus `printf %s` work in both bash and zsh. Secret access is granted per secret to `readout-run`. The `wc -c` length check prints no values. `--set-secrets` exposes only names. `--allow-unauthenticated` is justified by the key-per-request rule. There is no `ELEVENLABS_KEY`. Max 1 instance matches the in-memory dedupe and limits. A timeout of 300 s covers one chunk's stream. The "Container import failed" diagnosis is stated as observed, with a check (`grep -c vnd.oci` → 0). The R2 free tier, the 0.5 GB Artifact Registry free tier and the reserved `/healthz` path agree with the PRD's sources.
- **Contract:** `/health` replaces `/healthz` in the code, the tests and the README contract row. The PRD records the decision, and the design doc (gitignored) was amended per progress.md.
- **G (names):** `test_health_says_ok`, the `caller_ip` docstring, the README rate-limit note and the gradle.properties comment all still describe what they cover.

## Checks run
- `uv run ruff check` and `ruff format --check`: clean (34 files). `uv run pytest`: 290 passed.
- Mutation specs: hosting `TASK-005` 4/4 killed. backend-core `TASK-022` 11/11, `FIX-009` 4/4 and `TASK-017` 18/18 killed. `--dry-run` on `FIX-015`, `TASK-015`, `TASK-016`, `TASK-021` and `TASK-026`: every anchor placed, none moved and none NOT-APPLIED. Every file was restored byte for byte.
- `git grep -nE 'sk_[A-Za-z0-9]{20,}|xi-api-key'`: only the header name, docs, specs and the `KeyVaultTest` fixture. No key literal anywhere in the diff.
- Uvicorn's `forwarded_allow_ips` default was read from the installed 0.56.0 source.
- Read Google's Cloud Run billing-settings and general-tips pages (public docs) for finding 1.
- Android gradle checks were not run: the only Android change is one property value, and TASK-009 verified it with a release build and a device check.
- Not touched: `backend/.env`, `android/local.properties`, `android/secrets/`, the stash, the deployed service, R2, ElevenLabs and any cloud account. Nothing committed.
