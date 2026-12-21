# release — QA instructions

Signed releases built by `.github/workflows/release.yml` from a `v*` tag and published on GitHub Releases; the top-level `README.md` with the demo GIF; the MIT `LICENSE`; the About screen's README link. The first release is `v1.0.0` (versionCode 10000), signed with the production certificate whose SHA-256 is `8324bce7c0766a0bb5ee83dba9d9ff8f9ffd90be3046141fbc220b45727cceb6`.

## Setup

- **Phone:** any Android 8.0+ phone. If a debug build of Readout is installed, uninstall it first: debug builds are signed with a different key, so the release can't install over it.
- **Tools for the file checks:** the Android SDK build-tools (`apksigner`, `aapt2`) and `gh`, logged in to GitHub.
- **Credits:** the try-it cases need your own restricted ElevenLabs key (Text to Speech access, User access optional) with a credit limit, and a budget agreed before testing. One sample chunk costs at most about 300 credits (often less); cached chunks are free.
- **Signing secrets:** only the maintainer can push tags. Never print or paste the keystore, its passwords or the `READOUT_*` secret values; the repository variable `READOUT_KEY_ALIAS` and the certificate digest are public.

## Test cases

### The published release

1. **Release page.** Open <https://github.com/Ehsanul-Hoque/readout/releases/latest>. *Expected:* `v1.0.0`, marked Latest and not a pre-release, with `readout-1.0.0.apk` and `readout-1.0.0.apk.sha256`; the notes start with the APK's SHA-256, then GitHub's generated notes.
2. **Checksum.** `gh release download v1.0.0 -D /tmp/readout && cd /tmp/readout && shasum -a 256 -c readout-1.0.0.apk.sha256`. *Expected:* `readout-1.0.0.apk: OK`, and the same hash as in the notes.
3. **Signature.** `apksigner verify --print-certs readout-1.0.0.apk | grep 'certificate SHA-256'`. *Expected:* `8324bce7…ceb6`.
4. **Version.** `aapt2 dump badging readout-1.0.0.apk | head -1`. *Expected:* `versionCode='10000' versionName='1.0.0'`; `minSdkVersion` 26.
5. **Workflow log.** Open the `release` run for `v1.0.0` in Actions. *Expected:* both jobs green; the build steps run with `-o pipefail`; only the certificate's digest line is printed (no subject); `***` appears only where tokens, the keystore and passwords are set, and the repository name prints in full.

### Installing like a reviewer

6. **Install from the browser.** On the phone, open the latest release, download the APK and open it; allow the browser to install apps; confirm any Play Protect prompt. *Expected:* Readout installs and opens on Home; Settings → Apps shows version 1.0.0.
7. **Key.** Create a restricted key as the README says, paste it and tap Save. *Expected:* "N credits left" (or "Key works · credits hidden" without User access).
8. **Try it.** Tap Load sample 1 of 10, then Generate. *Expected:* the Library opens on "Sample 1 · In 1877, Thomas Edison…" with three chunks and a variant chip (`rules` or `api`); each chunk is "not fetched" with an estimate, or "cache · 0 cr" if anyone already played it with the same voice and variant.
9. **Play.** Play one chunk. *Expected:* audio starts within about 3 s for a fresh chunk (about 1 s if cached); the row then shows what ElevenLabs charged; replaying it is free and starts within about a second. Play all asks first whenever uncached chunks remain.
10. **Hosted server.** *Expected:* the release build talks to the Cloud Run service (voices load on Home with no local backend running).

### README and About

11. **Front page.** Open the repository on GitHub. *Expected:* "Readout – Simple TTS App", the demo GIF centred under the title (no heading line crossing it), and a License tab showing MIT.
12. **Diagram.** *Expected:* the How it works section shows the Mermaid diagram drawn (app, Cloud Run backend, ElevenLabs, R2, GitHub Actions, GitHub Release), not raw code.
13. **Links.** Click every link in the README: latest release, Android and backend READMEs (including the `#measured-on-real-phones`, `#run-it` and `#run-it-locally` anchors), `docs/deploy.md`, `LICENSE`. *Expected:* each opens the right page and heading.
14. **Accuracy.** *Expected:* the README's key permissions (Text to Speech required, User optional), retention wording ("until 90 days after anyone last generates the same text or first plays its audio") and time to first audio (2.6 s fresh, 1.0 s cached, 7.9 s with a cold server) match the app and the records.
15. **About link.** In the app, open About → More detail. *Expected:* Readout README, Android app README, Backend README, in that order; Readout README opens the repository's README in the browser. Readable in light and dark and at a large font.

### Building releases

16. **Local release build.** With the author's keys in `android/local.properties`: `./gradlew assembleRelease`. *Expected:* `app-release.apk` (not `-unsigned`), signed with the prod key if `keystore.prod.path` is set, otherwise the dev key.
17. **Version from a property.** `./gradlew assembleDebug -Preadout.version=1.2.3`, then `aapt2 dump badging`. *Expected:* `versionCode='10203' versionName='1.2.3'`; with `-Preadout.version=1.0.0-rc.1`: 10000 and `1.0.0-rc.1`; without the property: 1 and `0.1.0`.
18. **No keys.** A pull request's `android` CI run (no secrets, no `local.properties`). *Expected:* green; the debug build uses the default debug key and the release build is left unsigned.

## Edge cases

- **Malformed version:** `-Preadout.version=1.2`, `1.100.0`, `v1.0.0` or `1.0.0+x` fails the build with "readout.version must be X.Y.Z with an optional -suffix, minor and patch at most 99". A tag like `v1.2` therefore fails `release.yml` before anything is published.
- **Half-set key:** setting only `READOUT_KEYSTORE_PATH` fails with "READOUT_KEYSTORE_PATH is set, but not READOUT_KEYSTORE_PASSWORD, READOUT_KEY_ALIAS, READOUT_KEY_PASSWORD"; no value is ever printed. The same holds for an incomplete prod or dev set in `local.properties`.
- **Wrong key in the secrets:** an APK signed with any certificate other than the pinned digest fails the check with "The APK is not signed with the production key", and nothing is published.
- **Pre-release tags:** a tag with a suffix (`v1.1.0-rc.1`) publishes a pre-release with the same versionCode as its final release; the final installs over it.
- **Debug and release on one phone:** they're signed with different keys; switching needs an uninstall, which deletes the stored key and Library.
- **Shared cache per variant:** a fresh install may draw `rules` or `api`; chunks cached under the other variant (or another voice) don't count, so the same sample can be all "not fetched" on one install and partly cached on another.
- **Cold server:** after about 15–20 minutes without requests, the first request waits several seconds for a container; opening the app usually wakes it before the first Play.

## Regression checks

- `android.yml` and `backend.yml` stay green on pull requests without any secrets.
- `deploy.yml` still deploys the backend on changes to `backend/` on `main` (it ran after the backend README change).
- Debug builds on the author's machines are signed with the shared dev key and install over each other; a fresh clone builds with the default debug key.
- The app's screens, playback, credits and resume behave as in the android-app QA plan on the release build (it differs from debug only in its server URL and signing).
- The Home warning, the About text and the README keep the same retention and privacy wording.
