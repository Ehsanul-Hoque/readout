# offline-cache — QA instructions

Since `v1.1.0` (versionCode 10100) the app keeps every chunk it downloads on the phone (Media3 `SimpleCache`, 200 MB, least recently played dropped first), labels each chunk by where its audio is, and asks the server for chunks its consent didn't cover as cached only (`X-Readout-Cached-Only: 1`), which the server (deployed with PR 25) answers 404 instead of generating.

## Setup

- **Phone:** any Android 8.0+ phone. To test the update, one with v1.0.1 installed, a key saved and a document in the Library. Debug builds are signed with another key: uninstall before switching.
- **Key and credits:** most checks replay chunks the server already has and cost nothing. A fresh chunk costs at most about 300 credits (often much less); agree a budget first.
- **Offline without losing adb (Android 14+):** `adb shell cmd connectivity set-chain3-enabled true` and `adb shell cmd connectivity set-package-networking-enabled false dev.ehsanfahad.readout`; undo with `true` and `set-chain3-enabled false`. Airplane mode works too when adb isn't needed.
- **Logs:** `adb logcat -s TTFA` shows each time to first audio with `fresh`, `server` or `phone`.
- **Server-side checks** (cases 13, 15 and 16) need a local backend (`ELEVENLABS_FAKE=1`, see `backend/README.md`) whose `.audio-cache` folder you can edit, and the debug build with `adb reverse tcp:8000 tcp:8000`.

## Test cases

### Release and update

1. **Assets.** Open the v1.1.0 release. *Expected:* latest, not a pre-release; `readout-1.1.0.apk` (about 3.3 MB) with a matching `.sha256`, `readout-1.1.0-mapping.txt.gz`; `apksigner verify --print-certs` shows `8324bce7…ceb6`; `aapt2 dump badging` shows `versionCode='10100' versionName='1.1.0'`.
2. **Update in place.** Install it over v1.0.1 from the Releases page. *Expected:* an update; key and Library kept; chunk rows now read "Cached in server · N cr · N ch" or "Not fetched · ~N cr" (nothing is on the phone yet).

### The phone cache

3. **A chunk becomes local.** Play one chunk the server has. *Expected:* within a couple of seconds its row reads "Cached locally · N cr · N ch"; rows in other documents with the same paragraph (samples share paragraphs) change too; credits unchanged.
4. **Replay from the phone.** Play it again a few times. *Expected:* audio in well under a second (`TTFA … first chunk phone`); Home's line shows a "phone" time.
5. **Offline.** Block the app's network and replay it. *Expected:* it plays; a "Cached in server" chunk instead stops with "Can't reach the Readout server."
6. **Remove from phone.** Long-press a "Cached locally" row → "Remove from phone". *Expected:* the row (and any row with the same chunk) turns "Cached in server"; spent credits unchanged; replaying downloads it again for free. The menu notes "Playing it again downloads it again." The chunk currently in the player offers no menu; rows not on the phone offer none.
7. **Delete a document.** Delete a sample that shares a paragraph with another sample, both with that chunk on the phone. *Expected:* the other sample's shared row stays "Cached locally".
8. **Clear cache.** With Readout in the background, Settings → Apps → Readout → Storage & cache → Clear cache, then switch back. *Expected:* every row reads "Cached in server" (or "Not fetched"); the key and Library are intact; still so after a force-stop.
9. **Background and controls.** Play a local chunk with the screen off; use headphone buttons. *Expected:* plays on; pause and play work.

### Pause buttons

10. **Document's Pause while one chunk plays.** Tap a chunk's play, then the document's Pause. *Expected:* it pauses where it was (no restart).
11. **Chunk's Pause during Play all.** Tap Play all, then the playing chunk's Pause. *Expected:* it pauses where it was.

### Credits and consent

12. **Repeated chunk.** Generate a document that repeats a paragraph (paste the same paragraph twice, separated by others), with none of it fetched. *Expected:* the card's "~N cr to play" and Play all's sheet count the repeated paragraph once; after playing, "spent" counts its cost once.
13. **Consent skips chunks on the phone** (local backend). Play a short document to the end, so every chunk is on the phone; remove chunk 2 from the phone; delete the backend's whole `.audio-cache` folder (specs and audio), so the server forgets the document. Play all. *Expected:* chunk 1 plays from the phone although the server forgot it; chunk 2 gets a 404, the app re-posts the document and stops with "Expired on the server. Play again to generate it (~N credits)." where N is chunk 2's estimate alone; the card's "~N cr to play" and the next Play all's sheet count only chunk 2 (1 chunk), while the other rows still read "Cached locally". Accepting generates chunk 2 only (one `first byte` in the backend log).
14. **A fresh chunk.** Play one not-fetched chunk (within the budget). *Expected:* its row shows what ElevenLabs charged; "spent" rises by that amount; it ends "Cached locally".

### Server-side guard (local backend)

15. **Audio gone, text kept.** Play a document's chunks; remove chunk 2 from the phone; delete only `.audio-cache/audio/<chunk 2 hash>.mp3` from the backend's store. Play all. *Expected:* the backend log shows `GET …/<hash>.mp3` → 404 and no `first byte` for that hash (nothing generated); the app re-posts the document and stops with "Expired on the server. Play again to generate it (~N credits)."; chunk 2 reads "Not fetched". The next Play all asks for that one chunk, and after accepting it generates.
16. **The header on the wire.** `curl -i -H "X-Readout-Cached-Only: 1" <server>/v1/chunks/<hash>.mp3` for a posted, never-played chunk. *Expected:* `404 {"detail":"Not cached: generating it needs the listener's consent."}`; for a cached chunk, the audio (Range works too).

### Privacy copy

17. **What the app says about kept audio.** Open About → "Cache on this phone", and the README's Privacy section. *Expected:* both say that played audio stays in Readout's private storage, isn't encrypted beyond that, and leaves when evicted (200 MB), removed from the phone, its document is deleted (unless another document shares the chunk) or the cache is cleared in Android's settings.

## Edge cases

- **Part-way chunk** (local backend behind a slow proxy): a pause doesn't stop the download, and a cached chunk arrives in under a second, so slow the responses first (a small proxy that sends the body in pieces with pauses, with `adb reverse` pointed at it). Skip to the next chunk a second into one, then play it again. *Expected:* it finishes with a Range request for the rest, credits unchanged, and only then reads "Cached locally".
- **A download that fails part-way** leaves no bytes on the phone, so the next play starts from scratch rather than joining two recordings. This is hard to stage by hand; it is covered by `ChunkSourceTest` (`aChunkWhoseDownloadFailsLeavesNothingOnThePhone`).
- **Chunk gone between consent and its turn** (case 13's setup, after the stop): a chunk Play all skipped as on the phone that is cleared or evicted before its turn is refused without a request: playback stops with "No longer on this phone. Play again to generate it (~N credits)."
- **Eviction:** with a build whose limit is tiny (change `LOCAL_AUDIO_BYTES` locally, don't commit), playing a third chunk drops the one played longest ago, and its row turns "Cached in server" at once.
- **Large font:** About's "Cache on this phone" section and the chunk labels at font scale 1.5.
- **"Cached in server" can be out of date** after the server's 90 days: playing such a chunk takes the expired path (re-post, then play if free, else stop with the cost).

## Regression checks

- Play all's consent sheet for genuinely unfetched chunks; single-chunk plays of a not-fetched chunk still generate without a sheet (the row shows the estimate).
- The expired path (404 → re-post) for a chunk the server forgot.
- Voice samples on Home play (they are never cached and never sent as cached only).
- Resume after a force-stop; the media notification and its speed button; headphone disconnect pauses.
- Time to first audio for a fresh chunk (about 2.5 s) and a server-cached one (about 1 s) still logged as `fresh` and `server`.
- Errors: a wrong key ("ElevenLabs rejected this key."), no network on launch ("Can't reach the Readout server." with Retry by the Voice field).
