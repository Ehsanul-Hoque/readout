# release

Source: `docs/plans/2026-12-13-readout-v1-design.md` (approved 2026-12-13), mainly §9 (`release.yml`) and §10 (definition of done, names), plus later decisions recorded in the android-app and hosting features. That doc wins if this file disagrees with it, except where this file records a later decision (marked **Later decision**).

## What

Ship Readout so a reviewer can find it, install it and use it without asking the author anything:

- a **signed release APK**, built by a `release.yml` workflow when a `v*` tag is pushed and attached to a **GitHub Release**;
- the **top-level `README.md`**: what Readout is, how it is built, how to install and try it, measured numbers, and a demo GIF;
- the About screen's first link pointing at that README.

## Why

- The definition of done (design §10) needs "signed APK on a GitHub Release" and a README with "what it is, architecture diagram, run locally, install the APK, measured TTFA, A/B mechanism and metric, demo GIF". Until both exist, the project can't go on the CV.
- The likely reviewer is an ElevenLabs engineer with their own API key. They will read the README first, possibly only the README, so it must carry the architecture and decisions on its own: the design doc in `docs/plans/` is gitignored and private.
- A tag-triggered, CI-signed release with secrets kept out of the repo shows release-engineering habits, next to the backend's keyless deploy.

## In scope

- **Signing setup (from the git stash "signing setup"):** the author's local signing config, parked during hosting, lands with three agreed fixes:
  1. the release build type actually uses the release signing config (the stashed code creates it but never wires it in);
  2. one complete key set is chosen (prod if `keystore.prod.path` is set, otherwise dev) instead of mixing prod and dev values per field;
  3. `spotlessApply` (the stashed code fails `spotlessCheck`).

  The keystores live in the gitignored `android/secrets/` and their passwords in the gitignored `android/local.properties`; Claude never reads either. Replacing the debug signing key means the debug build already on the test phones must be uninstalled once (signature mismatch), which loses the stored key and Library there.
- **`release.yml`:** on a `v*` tag, run the Android checks, build the release APK signed with the prod key from GitHub secrets (the keystore as base64, its passwords and alias as secrets, masked in logs), verify the signature, and create a GitHub Release with the APK attached (and its SHA-256). Least-privilege permissions: only the release job may write to the repository's releases.
- **Versioning:** the first release is `v1.0.0`; `versionName` and `versionCode` follow the tag rather than being edited by hand each time.
- **Top-level README** (display title "Readout – Simple TTS App"):
  - what it is and why it exists, in a few lines;
  - an architecture diagram (app, Cloud Run backend, R2, ElevenLabs) and the main decisions: the user's own key, the shared cache and its key, chunking, the A/B text-preparation variants and the metric to watch (chunk listen-through), keyless deploy;
  - **try it:** install the APK from the Release (allowing installs from the browser), create a restricted ElevenLabs key with **Text to Speech** (required) and **User** (optional, for the credit balance) permissions and a credit limit, paste it, load a sample document, generate and play;
  - measured time to first audio (fresh and cached chunk, warm and cold server), taken with the hosted backend;
  - privacy: the key stays encrypted on the phone and is never stored on the server; text and audio are kept until 90 days after anyone last generates the same text or first plays its audio, and replay for anyone who sends the same text;
  - run it locally (backend with the fake ElevenLabs client, app with `adb reverse`), links to `android/README.md`, `backend/README.md` and `docs/deploy.md`;
  - the demo GIF.
- **Demo GIF:** a short screen recording on a test phone, showing Home with a sample, Generate, the Library with cached and fresh chunks, and playback. Recorded only while Readout is in front, with a clean status bar.
- **About screen:** the README becomes the first link (the Android and backend READMEs stay for details).

## Out of scope

- Publishing to Google Play or any store (design: demo only), app bundles (AAB), Play App Signing.
- Automatic changelogs beyond GitHub's generated release notes.
- Backend changes, beyond any doc fixes the README finds.
- Code shrinking/obfuscation, unless the PRD decides it is worth turning on (see open points).

## Open points for the PRD

- **CI signing mechanism:** Gradle reading the keystore path and passwords from environment variables in `release.yml`, or Android's injected-signing properties passed on the command line. Keep `build.gradle.kts` short and the secrets out of logs either way.
- **Version from the tag:** how `versionCode` is derived (for example from the tag's numbers, or from the workflow run number) so that a later release always installs over an earlier one.
- **R8 / minify** for the release build: a smaller APK, but Retrofit, kotlinx.serialization and Room need keep rules, and every screen would have to be re-checked. Off is the safe default.
- **Release check before publishing:** install the CI-built APK on a phone, against the hosted backend, with a short real-API check (credit budget agreed beforehand).
- **TTFA numbers for the README:** reuse the hosting measurements, or measure again on the release build with a warm and a cold server.
- **Demo GIF:** who records it (adb `screenrecord` with SystemUI demo mode for a clean status bar, or the author), length, size limit, and where the file lives in the repo.
- **License:** whether the public repo gets one (for example MIT), since a reviewer may wonder whether the code may be reused.
- How to split the work into cycles (for example: signing and `release.yml` with a test tag; README, GIF and About link; then the `v1.0.0` release).
