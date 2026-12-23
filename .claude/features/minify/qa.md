# minify — QA instructions

Release builds are shrunk with R8 (code shrinking, optimisation, obfuscation) and resource shrinking since `v1.0.1` (versionCode 10001). `app/proguard-rules.pro` holds no rules: the libraries' own consumer rules were enough. `android.yml` builds the unsigned release variant on every pull request, and `release.yml` publishes `readout-<version>-mapping.txt.gz` with each release.

## Setup

- **Phone:** any Android 8.0+ phone, ideally one with v1.0.0 installed and a key and a document saved, to test the update. Debug builds are signed with a different key: uninstall one before installing a release.
- **Tools:** the Android SDK build-tools (`apksigner`, `aapt2`, R8's `retrace`) and `gh`.
- **Credits:** most checks use cached chunks and cost nothing. A fresh chunk costs at most about 300 credits (often less); agree a budget first.
- **Local release builds** for phone testing: `./gradlew assembleRelease -Preadout.version=1.0.1` (or higher). Without the property the version code is 1, and Android refuses to install it over 10000 or 10001.

## Test cases

### The published release

1. **Assets.** Open the v1.0.1 release. *Expected:* latest, not a pre-release; `readout-1.0.1.apk` (about 3.3 MB), `readout-1.0.1.apk.sha256` and `readout-1.0.1-mapping.txt.gz` (about 4.2 MB).
2. **APK.** Download it; `shasum -a 256 -c readout-1.0.1.apk.sha256`, `apksigner verify --print-certs` and `aapt2 dump badging`. *Expected:* checksum OK, certificate SHA-256 `8324bce7…ceb6`, `versionCode='10001' versionName='1.0.1'`.
3. **Shrunk.** `unzip -l readout-1.0.1.apk | grep dex`. *Expected:* one `classes.dex` of about 4.5 MB (v1.0.0 had 35.3 MB).
4. **Mapping file.** `gunzip -c readout-1.0.1-mapping.txt.gz | head -3`. *Expected:* starts with `# compiler: R8`.

### Updating and installing

5. **Update in place.** On a phone with v1.0.0 (a key saved and a document in the Library), download `readout-1.0.1.apk` from the Releases page and install. *Expected:* Android offers an update; afterwards Settings shows version 1.0.1, the key still works ("N credits left"), and the Library is unchanged.
6. **Installed size.** Settings → Apps → Readout → Storage. *Expected:* app size about 8 MB (v1.0.0: about 50 MB).

### Behaviour on the shrunk build (against the hosted server)

7. **Network data.** Open Home. *Expected:* the key check shows credits, the voice list loads, a voice sample plays.
8. **Generate and the Library.** Load sample 1 of 10, Generate. *Expected:* the Library opens with "Sample 1 · …", three chunk rows with their statuses and the variant chip; tapping a row shows the spoken text; deleting a document removes it.
9. **Playback.** Play a cached chunk, then Play all (it asks first if any chunk is uncached). *Expected:* audio starts within about 1–2 s for a cached chunk; the mini player shows; the media notification appears with play/pause and a speed button; changing the speed to 1.25× shows in the mini player and the notification.
10. **Fresh chunk.** Play one uncached chunk (within the credit budget). *Expected:* audio within about 3 s; the row then shows what ElevenLabs charged, and "spent" increases by that amount.
11. **Background and controls.** Lock the screen while playing; use Bluetooth headphone buttons; switch the headphones off. *Expected:* playback continues with the screen off; the buttons pause and resume; disconnecting pauses.
12. **Resume.** Pause mid-chunk in Play all, force-stop the app, reopen and Play all. *Expected:* playback continues from where it stopped.
13. **About.** About → More detail. *Expected:* the three README links open in the browser.

### Errors

14. **Wrong key.** Save a made-up key. *Expected:* "ElevenLabs rejected this key."
15. **No network.** Start the app with networking off. *Expected:* "Can't reach the Readout server." with Retry under the Voice field; Retry loads the voices once the network is back.

### Build and CI

16. **Pull-request CI.** Open any pull request touching `android/`. *Expected:* the `android` job runs "Build release APK (R8)" and passes without secrets.
17. **Debug unchanged.** `./gradlew assembleDebug` and `testDebugUnitTest`. *Expected:* unshrunk debug APK (no `mapping/` output for debug), all unit tests pass.

## Edge cases

- **Retracing a crash:** take an obfuscated stack trace from a release build, `zcat readout-<version>-mapping.txt.gz > mapping.txt`, then `retrace mapping.txt trace.txt`. *Expected:* real class and method names. Each release needs its own mapping file.
- **Missing mapping file:** if R8 wrote none, `release.yml` fails with "R8 wrote no mapping file" and publishes nothing.
- **A new library or reflection:** a release build that passes R8 can still fail at runtime. After adding a library or any reflection, check the affected screens on a release build, and add the narrowest keep rule, with a comment, only for a failure actually seen.
- **Expired chunks:** not staged in the device checks (a 404 can't be produced on the hosted server on demand), but confirmed afterwards on v1.0.1: after the R2 cache was emptied, playing a chunk the Library still showed as cached re-posted the document and stopped with "Expired on the server. Play again to generate it (~266 credits)."
- **Downgrade:** installing an older or lower-coded build over v1.0.1 fails; uninstall first (losing the key and Library).

## Regression checks

- Every flow in the android-app QA plan behaves the same on the release build as on debug.
- `release.yml` still pins the production certificate and checks the version against the tag.
- Time to first audio for a cached chunk stays around 1–2 s (it is mostly network).
- Debug builds, unit tests and local development are unaffected by R8.
