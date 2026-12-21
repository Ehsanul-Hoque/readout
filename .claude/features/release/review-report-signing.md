# signing — Review Report
2026-12-21 · Base ref `ea5ea17` · Commits `888c2d8..d9e35c7` (6 commits) plus the working tree (kanban update for TASK-005/FIX-001, uncommitted).
Stat: `.github/workflows/release.yml` +109, `android/app/build.gradle.kts` +83/−2, feature docs (`idea.md`, `prd.md`, `progress.md`, `qa.md`, `kanban.json`).

## Verdict: PASS-WITH-FIXES

No secret value can reach a log, an artifact, the APK or the repository. Permissions, triggers and the version rule hold, and a build with no keys works. One real workflow bug (pipefail was silently off in the build job) and one stale PRD line were fixed in the working tree. Four P3 suggestions are left for the maintainer.

## Resolution
The maintainer took every recommendation (2026-12-21). Finding 1 (the reviewer's fix) became FIX-002 (`7ef07ae`), 3 FIX-003 (`e423546`), 4 FIX-004 (`df52570`), 6 FIX-005 (`a066e47`); finding 2's PRD line went into the review-close commit; finding 5 is won't-fix. FIX-001 to FIX-004 change the workflow and are proven on GitHub only by the v1.0.0 run (launch cycle). Update (launch cycle): the v1.0.0 run 50854524743 proved them: every step ran with pipefail, only real secrets were masked, and the pinned certificate check passed. CI on draft PR 16 passed, proving a build with no keys. The findings below are the reviewer's, as written; only their fix status was updated.

## Findings
| # | Severity | Category | Location (file:line) | Finding | Fix status |
|---|----------|----------|----------------------|---------|------------|
| 1 | P2 | C correctness | `.github/workflows/release.yml:25-28` | The build job's `defaults.run` (working-directory) replaces the workflow-level `defaults.run`, so `shell: bash` and its pipefail were never applied to the build job. The rc log shows `shell: /usr/bin/bash -e {0}` for all four build steps, and `--noprofile --norc -e -o pipefail` only in publish. The top-level comment and the aapt2 "pipefail" comment describe behaviour the job didn't have. The checks still failed closed in practice: `grep` ends each pipe and finds nothing when apksigner or base64 fails. | fixed by the reviewer as FIX-002; committed in `7ef07ae` |
| 2 | P3 | Docs accuracy | `.claude/features/release/prd.md:68` | The PRD still said the alias is a secret. FIX-001 made it a repository variable. | fixed by the reviewer; committed in the review-close commit |
| 3 | P3 | A hard rules / least privilege | `release.yml:52-61` | `KEYSTORE_BASE64` stays in the environment of `./gradlew assembleRelease`, so every plugin and build script in that step can read the whole keystore, though it only needs the path. | fixed as FIX-003 in `e423546` |
| 4 | P3 | C correctness (PRD story 18) | `release.yml:68` | The check proves the APK is signed, not that it is signed with **the prod key**. If a different keystore were put in the secrets, the release would still publish. Pinning the public digest closes the gap. | fixed as FIX-004 in `df52570` (tested locally with a prod- and a dev-signed APK) |
| 5 | P3 | Supply chain | `release.yml` (all `uses:`) | The actions are pinned by major tag. The majors are current (checked below). setup-gradle injects init scripts into the Gradle build that holds the signing secrets, so pinning by commit SHA would be stricter. Any account with write access can also push a `v*` tag on any commit, including unmerged branches (the rc was tagged on `release/signing`). | won't fix (maintainer decision, 2026-12-21): the other workflows use current major tags too, and only the maintainer can push tags to this repository |
| 6 | P3 | G names | `android/app/build.gradle.kts:74` | `fun ApkSigningConfig.use(key: Key)` shares its name with Kotlin's `Closeable.use`, so `getByName("debug").use(it)` reads like closing a resource. | fixed as FIX-005 in `a066e47` |

No P0 or P1 findings.

### 1 (fixed): pipefail missing in the build job
Evidence: `gh run view 50802715692 --log | grep 'shell:'` gives lines 267/281/394/533 `bash -e {0}` (build) and 832 `bash --noprofile --norc -e -o pipefail {0}` (publish). Fix: `shell: bash` is repeated in the build job's `defaults.run`, with a one-line reason. Checked: the YAML parses (`build.defaults == {run: {shell: bash, working-directory: android}}`). Locally, `apksigner verify --print-certs … | grep` and the `aapt2` capture pass under `bash -eo pipefail` (apksigner exits 0 despite its conscrypt warnings). The v1.0.0 run proves it on the runner, together with FIX-001.

## Auto-fixes applied (committed as FIX-002 and in the review-close commit)
- `.github/workflows/release.yml`: `shell: bash` added to the build job's `defaults.run` (finding 1).
- `.claude/features/release/prd.md`: the Release-workflow line now says the alias is a repository variable (finding 2).

## Left for the maintainer
- **3:** split the step so that only the decode sees the base64:
  ```yaml
  - name: Decode the keystore
    env:
      KEYSTORE_BASE64: ${{ secrets.READOUT_KEYSTORE_BASE64 }}
    run: printf '%s' "$KEYSTORE_BASE64" | base64 --decode > "$RUNNER_TEMP/release.jks"
  - name: Build the signed release APK
    env: { READOUT_KEYSTORE_PATH: ${{ runner.temp }}/release.jks, … }  # no KEYSTORE_BASE64
  ```
- **4:** compare the digest rather than only printing it, e.g. `RELEASE_CERT_SHA256: 8324bce7…ceb6` as a workflow env (the digest is public), then
  `"$tools/apksigner" verify --print-certs "$apk" | grep -qx "Signer #1 certificate SHA-256 digest: $RELEASE_CERT_SHA256"`. Match the real line prefix: this APK prints `V2 Signer: certificate SHA-256 digest: …`. Keep the printing line too.
- **5:** optional: pin each `uses:` to a commit SHA with a `# v7.0.1` comment (android.yml too, for consistency). Add a tag ruleset that restricts creating `v*` tags to the maintainer, or a GitHub Environment named `release` that holds the secrets with a required reviewer. For a one-maintainer repo, the major tags are a defensible choice.
- **6:** rename to `signWith`: `getByName("debug").signWith(it)`, `create("release").signWith(it)`, and the declaration.

## What was checked and found sound
- **Secrets:** `Key` is a plain class (no `toString` with values). The half-set error names only the settings: with a fake password set in a scratch `local.properties` or env, the output was `keystore.dev.path is set, but not key.dev.alias, key.dev.password` and `READOUT_KEYSTORE_PATH is set, but not READOUT_KEYSTORE_PASSWORD, READOUT_KEY_ALIAS`, exit 1, and no value appeared. The rc log prints only `V2 Signer: certificate SHA-256 digest: 8324bce7…ceb6` and no subject or DN line. The env block shows `***` for the four secrets. The artifact holds only `dist/` (APK + .sha256). setup-gradle was cache-read-only on the tag run, so no Gradle state was saved. `git ls-files` lists no `.jks`, `.keystore`, `local.properties` or `secrets/`. `git grep 'CN=|OU='` finds no certificate subject.
- **FIX-001 (alias as a variable):** sound. The alias without the keystore and both passwords gives nothing. Masking it hid the repository name in 46 lines.
- **Permissions and triggers:** workflow `contents: read`, and only `publish` has `contents: write`. Only `push` of `v*` tags triggers it, so PRs can't, and a fork's tag push runs in the fork with the fork's secrets. The tag name reaches shell only through env vars (no `${{ }}` in `run:`), so it can't inject. `--verify-tag` is set. Concurrency is per ref, with no cancelling.
- **Action majors vs latest releases** (`gh api …/releases/latest`): checkout v7.0.1, setup-java v6.3.0, gradle/actions v6.5.0, upload-artifact v7.0.2, download-artifact v8.0.2. All match the majors used.
- **Version rule:** built in a clean worktree. `1.0.0-rc.1` → 10000 / `1.0.0-rc.1`, `08.09.10` → 80910 (bash `10#` gives the same), `1.2.3` → 10203. `1.100.0`, `1.0` and `1.0.0-rc-1` fail at configuration with the stated message (the last is valid SemVer but fails closed, which is acceptable). Gradle's suffix always starts with `-` and the numbers contain none, so `*-*` prerelease detection agrees with it. A malformed tag fails in `assembleRelease`, before upload and publish.
- **No keys:** a fresh worktree with no `local.properties` and no `READOUT_*` built `app-debug.apk` (default debug key) and `app-release-unsigned.apk`. The PR 16 `android` check passed without secrets.
- **Configuration cache:** env vars go through `providers.environmentVariable`. The `local.properties` read is tracked: changing it gave "configuration cache cannot be reused because properties file …/local.properties has changed".
- **Personal details:** the feature docs name no city, country, balance or account id. The certificate subject appears nowhere. The credits spent (106) are logged without a balance.

## Checks run
- `git diff ea5ea17..HEAD --stat`, `git status`, full read of `build.gradle.kts`, `release.yml`, `android.yml`, PRD, progress, kanban.
- `gh run view 50802715692 --log` (838 lines): grep for digest, subject, `***`, `shell:`, cache mode.
- `gh api repos/<action>/releases/latest` for the 5 actions; `gh pr checks 16`: pass.
- Scratch worktree at HEAD (removed afterwards): `assembleRelease assembleDebug` with no keys; `-Preadout.version` with 3 good and 3 bad values; `aapt2 dump badging`; half-set key errors via a fake `local.properties` (deleted) and env. `./gradlew --stop` at the end stopped this Gradle version's daemons.
- `bash -eo pipefail` replay of the apksigner/aapt2 pipes on a local debug APK; YAML parse of the edited workflow.
- `git grep -nE 'CN=|OU=|sk_[A-Za-z0-9]{20,}|xi-api-key'`: no new matches; `git ls-files | grep -iE 'jks|keystore|local.properties|secrets/'`: none.
- Not run: `actionlint` (not installed on this machine).
- Not read: `android/local.properties`, `android/secrets/`, `backend/.env`. No ElevenLabs calls, no push, tag or release.
