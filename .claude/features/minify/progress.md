## Progress log

## [2026-12-22 09:00] TASK-001: v1.0.0 baseline
- APK: 14.1 MB file; 35.3 MB DEX uncompressed (≈95% of the contents), ≈1.6 MB resources, 0.1 MB native libraries.
- Installed on the Pixel 7 Pro (Settings → Apps → Readout → Storage): app size 50.21 MB (the APK plus the runtime's uncompressed, verified copy of the DEX and compiled code), user data 205 kB, cache 1.59 MB.
- Time to first audio against the hosted server: cached 1,183 ms today (919 ms yesterday); fresh 2,611 ms from the release feature's install check.
- Notes for next developer: measure the shrunk build the same way, on the same phone: Settings' "App size" (dumpsys diskstats had no entry for a fresh install, and the oat folder needs root).
