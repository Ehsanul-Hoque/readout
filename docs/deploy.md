# Deploying the Readout backend

How the backend gets from this repository to a public HTTPS address on Google Cloud Run, with
chunk audio in a Cloudflare R2 bucket. Each step says what to run, what it does, why, and how to
check it. Commands use shell variables for your own identifiers; set them once per terminal:

```sh
export PROJECT_ID=readout-xxxxxx         # your project's unique id
export REGION=europe-west1               # Belgium: a low-price Cloud Run region close to London
export BILLING_ACCOUNT=XXXXXX-XXXXXX-XXXXXX
```

Nothing here needs an ElevenLabs key: the hosted server never holds one. Every request that can
spend credits carries the caller's own key, so a public demo can't spend the owner's credits.

## 1. A project, billing and a budget alert

```sh
gcloud projects create "$PROJECT_ID" --name="Readout"
gcloud config set project "$PROJECT_ID"

gcloud billing accounts list
gcloud billing projects link "$PROJECT_ID" --billing-account="$BILLING_ACCOUNT"

gcloud services enable billingbudgets.googleapis.com
gcloud billing budgets create --billing-account="$BILLING_ACCOUNT" \
  --display-name="Readout" --budget-amount=5USD \
  --filter-projects="projects/$PROJECT_ID" \
  --threshold-rule=percent=0.5 --threshold-rule=percent=0.9 --threshold-rule=percent=1.0
```

- **Project:** the container for every resource, permission and bill below. One project per app
  keeps it separate, and deleting the project removes all of it.
- **Billing:** Cloud Run's free tier still needs a billing account attached. A new account's free
  trial credit covers the demo; when the trial ends, the account must be upgraded to paid or the
  services stop.
- **Budget alert:** emails the billing admins at 50%, 90% and 100% of $5 a month of this
  project's spending. It only warns; it doesn't stop anything. If `5USD` is refused, the billing
  account uses another currency: use its amount, or create the budget in the console under
  Billing → Budgets & alerts.
- **Check:** `gcloud billing projects describe "$PROJECT_ID"` shows `billingEnabled: true`, and
  `gcloud billing budgets list --billing-account="$BILLING_ACCOUNT"` lists "Readout".

## 2. The APIs and an image repository

```sh
gcloud services enable run.googleapis.com artifactregistry.googleapis.com \
  secretmanager.googleapis.com iamcredentials.googleapis.com

gcloud artifacts repositories create readout \
  --repository-format=docker --location="$REGION" \
  --description="Readout backend images"
```

- **APIs:** a new project has almost everything switched off. Cloud Run runs the container; Artifact
  Registry stores the image Cloud Run pulls; Secret Manager holds the R2 credentials; IAM
  Credentials lets GitHub Actions deploy without a key file (set up later, with the deploy
  workflow).
- **Repository:** a private Docker registry in the same region as the service, so pulls are fast
  and free. The free tier covers 0.5 GB of storage, so only the latest few images are kept.
- **Check:** `gcloud artifacts repositories list --location="$REGION"` lists `readout`.

## 3. An R2 bucket and a token for it

In the Cloudflare dashboard (R2 Object Storage):

1. Enable R2 if asked. Cloudflare wants a payment method even for the free tier (10 GB-month of
   storage, 1 million writes and 10 million reads a month, no egress fees).
2. Create the bucket `readout-audio`: automatic location with the hint Western Europe (WEUR),
   close to `europe-west1`; Standard storage (the free tier doesn't cover Infrequent Access);
   public access off.
3. Create an R2 API token with **Object Read & Write** on **only** `readout-audio`. Cloudflare
   shows its Access Key ID and Secret Access Key once; they go straight into Secret Manager in
   step 4, never into a file, the repository or a chat.
4. Note the account ID from the R2 overview: the server's endpoint is
   `https://<account-id>.r2.cloudflarestorage.com`.

- **Why R2:** the server keeps every chunk's text (spec) and audio so a replay is free. Cloud Run's
  disk disappears when the service scales to zero, so the cache needs a store of its own. R2 speaks
  the S3 API and charges nothing for downloads.
- **Why a bucket-scoped token:** if it leaked, nothing else in the Cloudflare account would be
  reachable.
- **Private bucket:** the app never reads R2; only the server does, with the token.
- **Check:** the bucket is listed in R2, with public access disabled.

## 4. The token in Secret Manager, and a runtime identity

```sh
echo "Paste the R2 Access Key ID, then press Enter:"
read -rs R2_VALUE && printf %s "$R2_VALUE" | gcloud secrets create r2-access-key-id --data-file=-; unset R2_VALUE

echo "Paste the R2 Secret Access Key, then press Enter:"
read -rs R2_VALUE && printf %s "$R2_VALUE" | gcloud secrets create r2-secret-access-key --data-file=-; unset R2_VALUE

gcloud iam service-accounts create readout-run --display-name="Readout Cloud Run runtime"
export RUN_SA="readout-run@$PROJECT_ID.iam.gserviceaccount.com"

for secret in r2-access-key-id r2-secret-access-key; do
  gcloud secrets add-iam-policy-binding "$secret" \
    --member="serviceAccount:$RUN_SA" --role=roles/secretmanager.secretAccessor
done
```

- **Secret Manager:** stores the two values encrypted; Cloud Run passes them to the container as
  environment variables at start (step 5). They never appear in the repository, the image, a
  deploy command or the service's visible configuration.
- **Pasting safely:** `read -rs` doesn't echo the value or put it in the shell history, and
  `printf %s` writes it without a trailing newline, which would break the credential.
- **Runtime service account:** the identity the container runs as. Cloud Run would otherwise use
  the project's default account, which has broad rights; this one can only read these two
  secrets, granted on each secret rather than the whole project.
- **Check** (prints lengths, never values): the key id is 32 characters and the secret 64.

  ```sh
  gcloud secrets versions access latest --secret=r2-access-key-id | wc -c
  gcloud secrets versions access latest --secret=r2-secret-access-key | wc -c
  ```

## 5. Build, push and deploy

```sh
export REPO="$REGION-docker.pkg.dev/$PROJECT_ID/readout"
export RUN_SA="readout-run@$PROJECT_ID.iam.gserviceaccount.com"
export R2_ACCOUNT_ID=<your Cloudflare account id>      # an identifier, not a secret

docker build --platform linux/amd64 -t readout-backend:amd64 backend   # from the repository root
gcloud auth configure-docker "$REGION-docker.pkg.dev"
docker tag readout-backend:amd64 "$REPO/backend:first"
docker push "$REPO/backend:first"

gcloud run deploy readout --image="$REPO/backend:first" --region="$REGION" \
  --service-account="$RUN_SA" --allow-unauthenticated \
  --min-instances=0 --max-instances=1 --cpu=1 --memory=512Mi --timeout=300 \
  --set-env-vars="STORE=r2,ELEVENLABS_FAKE=0,R2_BUCKET=readout-audio,R2_ACCOUNT_ID=$R2_ACCOUNT_ID" \
  --set-secrets="R2_ACCESS_KEY_ID=r2-access-key-id:latest,R2_SECRET_ACCESS_KEY=r2-secret-access-key:latest"

export URL=$(gcloud run services describe readout --region="$REGION" --format='value(status.url)')
```

- **`--platform linux/amd64`:** Cloud Run runs amd64 containers; an Apple-silicon Mac builds arm64
  by default (the amd64 build runs under emulation, about a minute).
- **One architecture per machine:** the classic builder reuses a cached `FROM`/`COPY --from` image
  whatever its architecture, so mixing builds with and without `--platform` can put an arm64 `uv`
  into an amd64 image. Always build with `--platform linux/amd64`; if a build ran without it,
  `docker rmi ghcr.io/astral-sh/uv:<version> python:3.12-slim` before the next one.
- **Classic image store:** Docker's newer containerd image store pushed a manifest that mixed OCI
  and Docker layer types (the base image's layers kept their Docker labels), and Cloud Run
  refused it with "Container import failed". With Colima, `colima start --edit` and
  `docker: {features: {containerd-snapshotter: false}}` switch to the classic store, whose pushes
  are all Docker format. Check: `docker manifest inspect "$REPO/backend:first" | grep -c vnd.oci`
  prints 0.
- **`configure-docker`:** lets Docker push to Artifact Registry with your gcloud login.
- **The deploy flags:** run as `readout-run`, the identity that can only read the two secrets;
  public (`--allow-unauthenticated`), which is safe because anything that costs credits needs the
  caller's own ElevenLabs key; scale to zero when idle (free, with a cold start after) and to at
  most one instance (the server's in-flight deduplication and rate limits are in memory);
  secrets read at start into environment variables, so no command or setting shows their values.
  There is no `ELEVENLABS_KEY`: the hosted server has no fallback key.
- **Check:** `curl "$URL/health"` answers `{"status":"ok"}`; `"$URL/v1/me"` without a key answers
  401; `"$URL/healthz"` answers Google's own 404 page (Cloud Run reserves it, hence `/health`).

## 6. What the server sees behind Cloud Run

Each request reaches the container from Cloud Run's proxy, a `169.254.x.x` address, so the socket
address is the same for every caller. Google's front end appends the caller's address to
`X-Forwarded-For`; a header the caller sends itself stays in front of it. Checked on 2026-12-20
with a temporary log line and a forged `X-Forwarded-For: 10.9.8.7`: the container saw
`10.9.8.7, <caller>` with nothing after the caller. So the per-IP limit on posting documents uses
the **last** entry. Callers behind a carrier-grade NAT share (or rotate) addresses, which is
acceptable for a free, 20-a-minute action.

## 7. Redeploying

```sh
docker build --platform linux/amd64 -t readout-backend:amd64 backend
docker tag readout-backend:amd64 "$REPO/backend:<tag>"
docker push "$REPO/backend:<tag>"
gcloud run deploy readout --image="$REPO/backend:<tag>" --region="$REGION"

gcloud artifacts docker images delete "$REPO/backend:<old tag>" --delete-tags --quiet
```

- A deploy with only `--image` creates a new **revision** and moves all traffic to it; the
  account, secrets, variables and scaling carry over. `gcloud run revisions list
  --service=readout --region="$REGION"` shows the history.
- Delete old images: the registry's free tier is 0.5 GB. `gcloud artifacts docker images list
  "$REPO" --include-tags` shows what is stored and how big each image is.

## 8. Cold starts

With `--min-instances=0` the service stops after a while without requests, and the next request
waits for a container to start. Measured on 2026-12-20 from a connection far from Belgium, after 20
minutes idle: the first `/health` took 5.7 s, later ones about 0.48 s (most of that is the round
trip to Belgium). The app hides most of it: it asks for the voice list and checks the key as soon as
Home opens, so the container is usually warm by the time anyone taps Generate or Play.

Measured in the app on a Pixel 7 Pro the same day (time from the Play tap to the first audio):
2.8 s for a freshly generated chunk, 0.96 s for a cached one, and 7.7 s for a cached one right
after 21 minutes idle, so a cold start adds about 6.7 s.

`--min-instances=1` would keep one container warm at all times, at a monthly cost; it isn't worth
it for this demo.

A generation that outlives its request (the phone moved on before the audio finished) still
completes and is stored: Cloud Run's default CPU allocation was enough in a test where the phone
left 0.3 s after the tap and the audio was written 1.8 s later. `--no-cpu-throttling` isn't
needed.

## 9. Keyless deploys from GitHub Actions

```sh
export REPO_ID=1495188527     # the repository's numeric id: gh api repos/<owner>/readout --jq .id
export WORKFLOW="Ehsanul-Hoque/readout/.github/workflows/deploy.yml@refs/heads/main"
export RUN_SA="readout-run@$PROJECT_ID.iam.gserviceaccount.com"

gcloud iam workload-identity-pools create github --location=global \
  --display-name="GitHub Actions"

gcloud iam workload-identity-pools providers create-oidc readout --location=global \
  --workload-identity-pool=github --display-name="readout repository" \
  --issuer-uri="https://token.actions.githubusercontent.com" \
  --attribute-mapping="google.subject=assertion.sub,attribute.repository_id=assertion.repository_id,attribute.ref=assertion.ref" \
  --attribute-condition="assertion.repository_id == '$REPO_ID' && assertion.ref == 'refs/heads/main' && assertion.workflow_ref == '$WORKFLOW'"

gcloud iam service-accounts create readout-deploy --display-name="Readout GitHub deployer"
export DEPLOY_SA="readout-deploy@$PROJECT_ID.iam.gserviceaccount.com"

gcloud artifacts repositories add-iam-policy-binding readout --location="$REGION" \
  --member="serviceAccount:$DEPLOY_SA" --role=roles/artifactregistry.writer
gcloud run services add-iam-policy-binding readout --region="$REGION" \
  --member="serviceAccount:$DEPLOY_SA" --role=roles/run.developer
gcloud iam service-accounts add-iam-policy-binding "$RUN_SA" \
  --member="serviceAccount:$DEPLOY_SA" --role=roles/iam.serviceAccountUser

export POOL=$(gcloud iam workload-identity-pools describe github --location=global --format='value(name)')
gcloud iam service-accounts add-iam-policy-binding "$DEPLOY_SA" \
  --role=roles/iam.workloadIdentityUser \
  --member="principalSet://iam.googleapis.com/$POOL/attribute.repository_id/$REPO_ID"

gcloud iam workload-identity-pools providers describe readout --location=global \
  --workload-identity-pool=github --format='value(name)'
```

- **How it works:** a GitHub Actions job can ask GitHub for a short-lived signed token (OIDC)
  that says which repository and branch it runs for. Workload Identity Federation makes Google
  trust those tokens when they match the provider's condition, and the job exchanges one for
  about an hour's access as the deployer account. No long-lived key exists anywhere to leak or
  rotate.
- **The condition:** the repository's numeric id rather than its name (a deleted and recreated
  repository with the same name gets a new id); `refs/heads/main`, so only merged code deploys,
  never a pull request; and `workflow_ref`, the exact workflow file, so only `deploy.yml` can get
  the token, not any other workflow on main. `workflow_ref` names the repository, so renaming it
  means updating the condition (`gcloud iam workload-identity-pools providers update-oidc readout
  --location=global --workload-identity-pool=github --attribute-condition=…`).
- **The deployer's rights, each as narrow as possible:** push images to the `readout`
  repository; deploy the `readout` service (granted on the service, not the project); act as
  `readout-run`, which deploying a service that runs as that account requires.
- **Who may act as the deployer:** only tokens whose `repository_id` attribute is this
  repository's.
- **Check:** the last command prints the provider's full name
  (`projects/<number>/locations/global/workloadIdentityPools/github/providers/readout`); the
  workflow needs it (step 10).

## 10. Deploy on every change to main

`.github/workflows/deploy.yml` runs after the `backend` workflow (lint and tests) passes on a push
to `main`, or when started by hand with "Run workflow" on `main`. It authenticates through step 9,
builds the image for amd64 with Docker Buildx, pushes it tagged with the commit SHA, deploys it
with `gcloud run deploy --image`, and checks `/health` on the new revision.

What the workflow needs from the repository (Settings → Secrets and variables → Actions), set
from the terminal with the GitHub CLI:

```sh
export DEPLOY_SA="readout-deploy@$PROJECT_ID.iam.gserviceaccount.com"
gh variable set GCP_REGION --body "$REGION"
gh secret set GCP_PROJECT_ID --body "$PROJECT_ID"
gh secret set GCP_DEPLOY_SA --body "$DEPLOY_SA"
gh secret set GCP_WIF_PROVIDER --body "$(gcloud iam workload-identity-pools providers describe \
  readout --location=global --workload-identity-pool=github --format='value(name)')"
```

And a cleanup policy, so the registry keeps the three newest images and stays inside its free
tier:

```sh
cat > /tmp/readout-cleanup.json <<'JSON'
[
  {"name": "keep-newest", "action": {"type": "Keep"}, "mostRecentVersions": {"keepCount": 3}},
  {"name": "delete-older", "action": {"type": "Delete"}, "condition": {"tagState": "any"}}
]
JSON
gcloud artifacts repositories set-cleanup-policies readout --location="$REGION" \
  --policy=/tmp/readout-cleanup.json --no-dry-run
```

- **Why `workflow_run`:** the checks run once, in the `backend` workflow, and the deploy only
  starts if they passed. The deploy job alone gets `id-token: write`, the permission to ask
  GitHub for the token that federation exchanges.
- **Why secrets for the project id, deployer and provider:** none of them grants anything on its
  own, but variables are printed in the Actions logs of a public repository, and secrets are
  masked. The region is already public.
- **Why no attestations:** Buildx would otherwise add provenance and SBOM manifests to the push;
  a plain image is what Cloud Run imports (see step 5).
- **Concurrency:** one deploy at a time, never cancelled midway by a newer push.
- **Cleanup:** Artifact Registry applies the policy about once a day; Keep wins over Delete, so
  the three newest images (the running one among them) always stay.
- **Check:** after a merge that changes `backend/`, the Actions tab shows `backend` then
  `deploy`; `gcloud run revisions list --service=readout --region="$REGION"` lists a revision
  whose image tag is the commit SHA.

## 11. Retention: two lifecycle rules

In the Cloudflare dashboard, R2 → `readout-audio` → Settings → Object lifecycle rules, add:

| Rule name | Prefix | Action |
|---|---|---|
| `specs-88-days` | `specs/` | Delete objects 88 days after upload |
| `audio-90-days` | `audio/` | Delete objects 90 days after upload |

- **What it promises:** text and audio stay until 90 days after anyone last generates the same
  text or first plays its audio. The age resets on every write and never on a read: generating a
  document rewrites its chunks' specs and refreshes their existing audio (a copy onto the same
  key), and a chunk's first play writes its audio. A replay keeps nothing alive; a new Generate,
  or a chunk's first play, does.
- **Why two rules:** Cloudflare removes expired objects typically within 24 hours, in no set order.
  With one rule, a chunk's audio could be deleted before its equally old spec, and the next play
  would generate, and charge for, audio the app shows as cached. Expiring specs two days earlier
  makes the text always go first, which is harmless: audio without its spec still plays free, and
  the next Generate writes the spec again and refreshes the audio.
- **The default multipart rule** (abort incomplete uploads after 7 days) can stay; the server
  never uses multipart uploads.
- **Check:** the rules list shows both rules enabled with their prefixes; each rule's edit page
  shows its number of days.
