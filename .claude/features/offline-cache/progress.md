## Progress log

## [2026-12-24 19:30] TASK-001: replay baseline on v1.0.1
- What changed: branch offline-cache/cache created; planning commit f75c52e (idea, PRD, kanban). Baseline measured on the Pixel 7 Pro with the published v1.0.1 against the hosted server.
- Setup: R2 had been emptied (2026-12-22), so nothing was cached on the server. With a 120-credit budget agreed, a one-chunk document was typed in with adb ("Readout keeps the audio of each chunk on the phone, so a replay starts without the network.", 91 characters, variant api) and played once: **36 credits spent** (ElevenLabs' reported cost, below the 91-credit estimate).
- Time to first audio (TTFA log), same chunk:
  - fresh (first play): 2,421 ms
  - server cache hit, five replays: 903, 902, 896, 805, 886 ms (median 896 ms)
- Every replay logged "first chunk hit": v1.0.1 downloads the chunk from the server on every play. Earlier cached readings for comparison: v1.0.0 919 / 1,183 ms; v1.0.1 (R8) 1,132–1,746 ms over five plays and 1,074 / 1,012 ms in the release feature. Today's are lower, on the same phone and network type, so the baseline for TASK-011 is this run's median, 896 ms.
- Files modified: progress.md only.
- Notes for next developer: the document stays in the Pixel's Library (label "fresh · 36 cr · 91 ch") and is cached on the server, so the after-measurement in TASK-011 can replay the same chunk for free.
