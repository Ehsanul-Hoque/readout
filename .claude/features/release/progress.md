## Progress log

## [2026-12-21 16:10] TASK-001: signing with the author's keys
- What changed: the stashed signing setup landed with its three fixes. `build.gradle.kts` now has one rule for where keys come from: environment variables (`READOUT_KEYSTORE_PATH`, `READOUT_KEYSTORE_PASSWORD`, `READOUT_KEY_ALIAS`, `READOUT_KEY_PASSWORD`) for CI, else the prod set in `local.properties`, else the dev set; debug builds use the dev set when present. A half-set key fails the build naming the missing settings, never their values.
- New prod key: the first prod certificate's subject included a city and country. A signed APK carries its certificate, and a later release can't change key without breaking upgrades, so the author made a new prod keystore with only their name as the subject before anything was published. Release certificate SHA-256 (public, CI will print it): 8324bce7c0766a0bb5ee83dba9d9ff8f9ffd90be3046141fbc220b45727cceb6.
- Devices: the old debug app was uninstalled on all three devices (new debug key); the new debug build is on the Pixel. The release build was checked on the emulator (installs, launches, loads voices from the hosted server).
- Files modified: android/app/build.gradle.kts.
- Notes for next developer: TASK-003's workflow must set the four `READOUT_*` variables from secrets and print only the certificate SHA-256, not the subject. Switching a device between debug and release builds needs an uninstall (different keys).

## [2026-12-21 16:40] TASK-002: version from the tag
- What changed: `-Preadout.version=X.Y.Z[-suffix]` sets versionName to that string and versionCode to X·10000 + Y·100 + Z; local builds without it stay 0.1.0 / 1. A malformed value fails the build at configuration.
- Checked with aapt2: 1.2.3 → 10203, 1.0.0-rc.1 → 10000 (name keeps the suffix), none → 1 / 0.1.0; 1.2, 1.100.0, v1.0.0 and 1.0.0+x fail.
- Files modified: android/app/build.gradle.kts.
- Notes for next developer: release.yml must strip the tag's leading "v" (v1.0.0 → 1.0.0). An rc and its final release share a versionCode, which Android accepts as an update.
