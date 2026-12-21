# release — PRD

Source: `idea.md` in this folder and the approved design `docs/plans/2026-12-13-readout-v1-design.md` (§9 `release.yml`, §10 definition of done). Decisions made in the PRD interview on 2026-12-21 are recorded here and win over the design doc where they differ.

## Problem Statement

Readout works: the app is finished, the backend runs on Cloud Run, and a reviewer with an ElevenLabs key could use it today. But nothing tells a reviewer it exists or how to try it. There is no APK to download (only a debug build on the author's phones), no top-level README (the design doc that explains the architecture is private), and no demo to look at before installing anything. The likely reviewer, an ElevenLabs engineer, will spend a few minutes on the repository: if the README doesn't show what Readout is, how it is built and how to install it, the work behind it goes unseen.

The author also needs the release itself to show good habits: a signed APK built by CI rather than on a laptop, signing secrets that never touch the repository or the logs, and version numbers that can't go wrong by hand.

## Solution

A reviewer opens the repository and finds a README titled "Readout – Simple TTS App": a demo GIF, a few lines on what it is, an architecture diagram, the main decisions, measured time to first audio, and a short "try it" section. They download `readout-1.0.0.apk` from the `v1.0.0` GitHub Release (with its SHA-256), install it, create a restricted ElevenLabs key with the permissions the README lists, load a sample document, generate and play. The About screen in the app links back to the same README.

Behind it, pushing a `v*` tag runs `release.yml`: the Android checks, a release build signed with the author's production key from GitHub secrets, a signature and version check, and a GitHub Release with the APK attached. Locally, the same Gradle setup signs with the author's keys from the gitignored `local.properties`.

## User Stories

### Reviewer

1. As a reviewer, I want the repository's front page to tell me in a few lines what Readout is and why it exists, so that I know whether to read on.
2. As a reviewer, I want a short demo GIF at the top of the README, so that I can see the app working before installing anything.
3. As a reviewer, I want an architecture diagram of the app, the backend, the storage and ElevenLabs, so that I understand how the pieces fit in one look.
4. As a reviewer, I want the main design decisions explained briefly (my own key, the shared cache and its key, chunking, the A/B variants and their metric, keyless deploy), so that I can judge the engineering without reading all the code.
5. As a reviewer, I want measured time-to-first-audio numbers for a fresh chunk, a cached chunk and a cold server, so that I can see how fast it really is.
6. As a reviewer, I want to download a signed APK from a GitHub Release, so that I can install it without building anything.
7. As a reviewer, I want the APK's SHA-256 next to it, so that I can check the file I downloaded.
8. As a reviewer, I want step-by-step "try it" instructions (allow the install, create a restricted key with the right permissions and a credit limit, paste it, load a sample, generate, play), so that I get to hearing audio in a couple of minutes.
9. As a reviewer, I want to know which key permissions are required and which are optional, so that I grant no more than needed.
10. As a reviewer, I want a plain privacy note (my key stays encrypted on my phone; text and audio are kept for a limited time and shared with anyone who sends the same text), so that I know what I'm agreeing to before I paste anything.
11. As a reviewer, I want instructions for running the backend and the app locally without spending credits, so that I can explore the code hands-on.
12. As a reviewer, I want links from the README to the Android and backend READMEs and the deploy tutorial, so that I can go deeper where I care.
13. As a reviewer, I want to see a license, so that I know whether I may reuse the code.
14. As a reviewer, I want the About screen's first link to open the README, so that the app and the repository tell the same story.

### Author

15. As the author, I want to push a version tag and get a signed APK on a GitHub Release, so that releasing is one command and never depends on my laptop.
16. As the author, I want the production keystore and its passwords kept only in GitHub secrets and my gitignored files, so that they never appear in the repository, the build logs or the APK.
17. As the author, I want the version name and code to come from the tag, so that I never forget to bump them and a newer release always installs over an older one.
18. As the author, I want CI to check the APK's signature and version before publishing, so that a wrongly signed or wrongly numbered APK never reaches a reviewer.
19. As the author, I want my local release and debug builds signed with my own keys from `local.properties`, so that a build from any of my machines installs over another.
20. As the author, I want to try the whole release path with a release-candidate tag first, so that `v1.0.0` is the first release anyone sees and it works.
21. As the author, I want the time-to-first-audio numbers measured on the release build against the hosted server, so that the README's numbers describe what reviewers will actually get.

### Developer

22. As a developer, I want the signing code in the Gradle file to be short and readable, so that a reviewer of the build setup sees one clear rule for where keys come from.
23. As a developer, I want builds without any keys (a fresh clone, a pull request in CI) to keep working, so that contributors can build and test without the author's secrets.

## Implementation Decisions

### Signing

- The author's signing setup, parked in the git stash "signing setup" during hosting, lands first with three fixes: the release build type uses the release signing config (the stashed code created it but never wired it in); one complete key set is chosen rather than prod and dev values mixed per field; and it passes `spotlessCheck`.
- **Where the release key comes from, in order:** environment variables (keystore file path, store password, key alias, key password), used by CI; otherwise the prod key set in `local.properties` if its keystore path is present; otherwise the dev key set; otherwise no release signing config (an unsigned release build, as today). Android's injected-signing command-line properties are not used: they are an internal Android Studio interface.
- **Debug key override (author's decision, kept):** when the dev keystore is set in `local.properties`, debug builds are signed with it instead of the per-machine default debug key, so debug builds from the author's machines install over each other. One-time cost: the debug app already on each test device must be uninstalled first (signature mismatch), losing its stored key and Library.
- The keystores live in the gitignored `android/secrets/` and their passwords in the gitignored `android/local.properties`. Claude never reads, prints or asks for either; the author adds the GitHub secrets themselves.

### Versions

- A Gradle property carries the version from the tag: `v1.2.3` gives `versionName` "1.2.3" and `versionCode` 10203 (major × 10,000 + minor × 100 + patch), so the same tag always builds the same code and a higher version always installs over a lower one. A pre-release suffix (`-rc.1`) stays in the version name and does not change the code. Builds without the property keep the current 0.1.0 / 1.
- A malformed version (not `X.Y.Z` with an optional suffix, or a minor or patch above 99) fails the build rather than producing a wrong code.

### Release workflow

- `release.yml` runs on a pushed `v*` tag: checkout, JDK and Gradle setup as in `android.yml`, the Android checks, then `assembleRelease` with the version property from the tag.
- The keystore comes from a base64 GitHub secret, decoded into a file in the runner's temporary directory; its passwords are secrets passed as environment variables, so they are masked in the public logs. The key alias is a repository variable (FIX-001): it isn't secret, and masking it hid every "readout" in the log. The file is never uploaded as an artifact.
- Before publishing, the workflow verifies the APK with `apksigner verify` (and prints the certificate's SHA-256, which is public) and checks with `aapt2` that its version name and code match the tag; a mismatch fails the run.
- It then creates the GitHub Release for the tag with the APK renamed `readout-<version>.apk`, its SHA-256 in a `.sha256` file and in the notes, and GitHub's generated release notes. Tags with a suffix are published as pre-releases.
- Permissions: read-only by default; only the job that publishes may write the repository's contents (releases). Concurrency: one release per tag.
- R8 shrinking stays off: turning it on needs keep rules for Retrofit, kotlinx.serialization and Room, and every screen re-checked, for a smaller APK that matters little here.

### Trial release

- The release path is proven with the tag `v1.0.0-rc.1`: the workflow must pass, the APK must install on the Pixel 7 Pro, and one short real-API check runs against the hosted server with a credit budget agreed beforehand (about 300 credits: one fresh chunk).
- In the same run, time to first audio is measured on the release build: a fresh chunk, a cached chunk, and a cached chunk after the server has scaled to zero. These numbers go into the README.
- After the check, the rc release and its tag are deleted, so the Releases page shows only `v1.0.0`.

### README

- A new top-level README, titled "Readout – Simple TTS App". Sections, in order: the demo GIF; what it is and why (a few lines); try it (download, install, key permissions and credit limit, load a sample, generate, play); how it works (an architecture diagram as a Mermaid flowchart, which GitHub renders, plus the main decisions in short bullets: the user's own key, chunking by paragraph, the shared cache and what its key is made of, the A/B text-preparation variants and the listen-through metric, keyless deploy and a server that never holds a key); measured time to first audio; privacy; run it locally (the backend with the fake ElevenLabs client, the app with `adb reverse`); further reading (Android README, backend README, `docs/deploy.md`); license.
- Copy rules: every claim must match the code and the existing READMEs (the reviewer agent checks this); the privacy and retention wording is the same as the app's ("until 90 days after anyone last generates the same text or first plays its audio"); the key permissions are Text to Speech (required) and User (optional, for the credit balance); no personal details of the author beyond the public repository name.
- The README links to the Release page rather than a fixed APK URL, so it stays right for later versions.

### Demo GIF

- Recorded on the Pixel 7 Pro with `adb screenrecord`, only while Readout is in front, with SystemUI demo mode on (fixed clock, full battery and signal, no notification icons) and turned off afterwards.
- Uses the debug build and the local fake ElevenLabs backend, so it costs no credits. A GIF has no sound, so the fake one-second clips don't show.
- Content, about 20 seconds: Home with a sample loaded, Generate, the Library with cached and not-fetched chunks, Play all with the mini player, and the speed change.
- Converted with ffmpeg (palette, about 12 frames a second, scaled to about 360 px wide), at most 5 MB, stored at `docs/media/readout-demo.gif`. The author approves it before it is committed.

### License and About

- An MIT license file in the repository root, with the author's name as the copyright holder (public on GitHub already).
- The About screen gains the top-level README as its first link; the Android and backend README links stay.

### Cycles

- **signing:** the stash with its fixes, signing from environment variables and `local.properties`, versions from the tag, `release.yml`, the GitHub secrets (added by the author), and the `v1.0.0-rc.1` trial with its real-API check and measurements; then the cycle review.
- **readme:** the README, the GIF, the license, the About link; then the cycle review.
- **launch:** tag `v1.0.0`, check the published Release, install it from the Release page on a phone, final checks; then the closing review.

## Testing Decisions

- The project's principle stands: minimal code, only necessary tests. This feature is build configuration, a workflow and documentation, so it adds no unit tests; it is proven by the build and by devices.
- **Signing and versions** are proven by builds: a local release build is signed with the expected key (checked by its certificate fingerprint, never by reading the keystore); a build with no keys still succeeds (unsigned release, default debug key); the version property gives the expected name and code (checked with `aapt2`); a malformed version fails the build.
- **`release.yml`** is proven by `actionlint` locally and by the `v1.0.0-rc.1` run: its own signature and version checks pass, the Release has the APK and its checksum, and the APK installs on the Pixel.
- **The app** is checked on a device: the rc APK against the hosted server (one real-API check, credits logged in `progress.md` without the account's balance), and the About link.
- **The README** is checked by the reviewer agent against the code and the other READMEs, and every link is opened.
- `android.yml` keeps running on pull requests; it needs no secrets and must stay green without them.

## Out of Scope

- Google Play or any store, app bundles (AAB), Play App Signing.
- R8 shrinking and obfuscation (decided above).
- Changelogs beyond GitHub's generated release notes.
- Backend changes, beyond fixes to its README that the top-level README turns up.
- Any server-side key or shared credits.

## Further Notes

- The android-app PRD's Further Notes promised the README as the About screen's first link; this feature delivers it.
- The hosting feature's measurements (fresh 2,808 ms, cached 959 ms, cached after 21 minutes idle 7,680 ms, on a debug build) are the reference for the new ones.
- The author keeps a backup of the production keystore and its passwords outside the repository: losing them means a later release could not install over `v1.0.0`.
- Public files must not carry the author's personal details (location, balances, account ids); the certificate fingerprint printed by CI is public by design.
