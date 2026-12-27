## Problem Statement

Every play in Readout goes to the server, even for audio the phone downloaded a minute ago. A replay of a chunk the server has cached takes about 1.0–1.7 s to first audio on a Pixel 7 Pro, nearly all of it the network round trip and the server reading the audio from R2. The design's "near-instant" replay target is not met, and the README says so.

Because nothing is kept on the phone:

- a document the user has already listened to doesn't play without a connection (on a plane, in a tunnel, on a bad network);
- when the server forgets a chunk after 90 days, replaying it means re-posting the document and possibly paying credits again ("Expired on the server. Play again to generate it (~N credits)"), even though the phone once had the whole audio;
- every replay downloads the same bytes again.

The Library's chunk rows also don't say where a chunk's audio is. They say what the server answered the first time (`fresh · 266 cr`, `cache · 0 cr`), which a user can't map to "will this play offline?".

## Solution

The app keeps the audio of every chunk it downloads in a cache on the phone (Media3's `SimpleCache`, 200 MB, least-recently-used eviction), and the player reads from that cache before asking the server. A replay of a chunk on the phone starts from local storage, with no network, no request to the server and no credits.

Each chunk row says where its audio is:

- **Cached locally** — the phone holds the chunk's complete audio; it plays offline.
- **Cached in server** — the server has served it before, but the phone doesn't hold it (never kept, evicted, removed, or cleared).
- **Not fetched** — never played on this phone and not cached on the server when the document was created; it costs credits the first time.

The user can long-press a "Cached locally" row and choose "Remove from phone"; the row turns to "Cached in server". Deleting a document removes its audio from the phone too, except chunks another document still uses. Clearing the app's cache from Android's settings empties the cache, and the rows show "Cached in server" from then on.

Time to first audio gets a third reading, "phone", next to "fresh" and "server", so the measured gain is visible on Home and in the READMEs. The feature ships as v1.1.0.

## User Stories

1. As a listener, I want a chunk I've already heard to replay from my phone, so that it starts almost instantly.
2. As a listener, I want a document I've already listened to to play without a network connection, so that I can listen on a plane or in a tunnel.
3. As a listener, I want a chunk that's on my phone to keep playing after the server has forgotten it, so that I never pay twice for audio my phone already had.
4. As a listener, I want each chunk row to say "Cached locally" when its audio is on my phone, so that I know it will play offline.
5. As a listener, I want each chunk row to say "Cached in server" when only the server has it, so that I know it needs a connection but costs nothing.
6. As a listener, I want chunks never played and not cached on the server to say "Not fetched" with their estimated credits, as today, so that I still see what a play will cost.
7. As a listener, I want each row to keep showing what the chunk cost me ("266 cr" or "0 cr") and its length, so that the credit history isn't lost when the audio moves.
8. As a listener, I want a row to turn to "Cached locally" as soon as its whole audio has downloaded, without leaving the Library, so that the label is always current.
9. As a listener, I want a chunk I stopped half-way through not to be called "Cached locally", so that the label never promises audio that isn't all there.
10. As a listener, I want to long-press a "Cached locally" row and choose "Remove from phone", so that I can free space chunk by chunk.
11. As a listener, I want a removed chunk's row to turn to "Cached in server", so that I see the removal took effect.
12. As a listener, I want the remove menu to tell me that replaying downloads the chunk again, so that I know removal is free to undo while the server has it.
13. As a listener, I want the chunk that's playing right now not to offer "Remove from phone", so that I can't break the audio I'm listening to.
14. As a listener, I want removing a chunk shared with another document (the samples share paragraphs) to update both rows, so that every row tells the truth about the same audio.
15. As a listener, I want deleting a document to remove its audio from my phone, so that deleted documents don't keep using space.
16. As a listener, I want deleting a document to keep audio another document still uses, so that my other documents keep playing offline.
17. As a listener, I want Android's "Clear cache" for Readout to empty the audio cache, so that I can free all of its space the usual Android way.
18. As a listener, I want every row to show "Cached in server" after I've cleared the cache, the next time I look, so that the labels don't lie after a clear.
19. As a listener, I want "Clear cache" never to touch my documents, my key or my credit history, so that clearing space is safe.
20. As a listener, I want the cache to stay under a fixed size and drop the audio I played longest ago when it's full, so that Readout never fills my phone.
21. As a listener, I want an evicted chunk's row to turn to "Cached in server", so that the labels follow eviction too.
22. As a listener, I want Play all and single-chunk plays to ask for consent exactly as before, so that the cache never changes what I'm asked to pay.
23. As a listener, I want a replay from the phone never to be recorded as spending credits, so that my credit history stays correct.
24. As a listener, I want a chunk's credits recorded once, the first time the server answers for it, as today, so that nothing is double-counted when part of it comes from the phone and the rest from the server.
25. As a listener, I want a chunk whose download failed part-way not to leave broken audio on my phone, so that the next play doesn't stitch two different recordings together.
26. As a listener, I want playback, the mini player, the media notification, Bluetooth controls, background play and resume to work exactly as before, so that the cache is invisible except for speed.
27. As a listener, I want voice samples on Home to play as before, so that nothing outside the Library changes.
28. As a listener, I want the About screen to explain the three labels, "Remove from phone", the size limit and "Clear cache", so that I can understand them without the README.
29. As a privacy-minded listener, I want the privacy copy to say that played audio stays in the app's private storage until it's evicted, removed, cleared or its document deleted, so that nothing is hidden.
30. As the maintainer, I want time to first audio tagged "phone" when the first chunk came from the phone, so that local replays don't pollute the "fresh" readings.
31. As the maintainer, I want Home's time-to-first-audio line to show fresh, server and phone readings, so that I can see the gain on a device.
32. As the maintainer, I want the replay time to first audio measured before and after on the same phone and written into the READMEs, so that the claim is backed by numbers.
33. As a reviewer reading the code, I want the cache wrapped in one small module with a clear interface (complete chunks as a flow, remove one, remove a document's), so that the design is easy to follow.
34. As a reviewer, I want the "Cached locally" state read from the cache itself rather than stored in the database, so that there is one source of truth that can't go stale.
35. As a reviewer, I want tests that run the real cache against a mock server, so that the credit and delete rules are proven, not assumed.
36. As the maintainer, I want the feature shipped as v1.1.0 through the existing release workflow, so that the published APK has it.
37. As the maintainer, I want "Cache audio on the phone" removed from the README's "What I'd do next" once shipped, so that the README stays accurate.
38. As a listener whose document was re-posted after the server forgot it, I want Play all not to ask me to pay for chunks my phone still holds, so that I'm only asked about audio that will really be generated.
39. As a listener, I want playback to stop, without any request, at a chunk that was on my phone when I agreed to Play all but has disappeared since (cleared or evicted), so that nothing is generated that I didn't agree to pay for.
40. As a listener, I want that stop to tell me what playing the chunk would cost, as the expired path does, so that I can choose to play it again.
41. As a listener, I want a chunk the app shows as cached never to be generated and charged without asking, even if its audio has gone from the server while its text remains, so that every credit spent was one I agreed to.
42. As a listener, I want a repeated chunk in a document counted once in the estimate, the consent and "spent", so that the numbers match what I pay.

## Implementation Decisions

**Approach (chosen by the maintainer, 2026-12-24).** The "Cached locally" state is read from the cache itself (approach A). Rejected: a "local" flag in the Library database, reconciled at launch (two sources of truth, stale after a "Clear cache" while the app runs); Media3's `DownloadManager` (built for explicit offline downloads, which are out of scope).

**The local audio module.** One new class owns the cache for the whole app, created once in the app container (`SimpleCache` locks its folder, so there must be one instance per process):

- a `SimpleCache` in the app's cache folder (a subfolder of `cacheDir`), with a `LeastRecentlyUsedCacheEvictor` of 200 MB and a `StandaloneDatabaseProvider`;
- the cache key of a chunk is its hash (a custom cache-key factory takes the last path segment without `.mp3`), so the key doesn't depend on the server URL; voice samples are not cached (decision 8);
- it exposes the set of chunk hashes whose audio is complete on the phone, as a `StateFlow<Set<String>>`. "Complete" means the cache knows the content length and holds every byte of it; a partly downloaded chunk is not complete;
- it removes one hash, and removes a list of hashes;
- it refreshes the set on start, when a chunk's download finishes, after a removal, after eviction (a listener on the cache keys or the evictor), and when the app returns to the foreground, checking that each span's file still exists. If a file is missing (Android cleared the cache while the process was alive), that hash is removed from the cache and the set.
- It also provides the data-source factory the player uses: a `CacheDataSource.Factory` over the existing OkHttp factory, so the existing interceptor still records every response that does reach the server.

**The player's data source.** `ChunkSource` keeps building the OkHttp upstream (key interceptor, recording interceptor, no HTTP retry); the player's media source factory uses the cache-wrapped factory for chunks. A load error for a chunk removes that chunk's cached bytes (decision 7), so audio from a failed generation can never be continued with different audio from a later one. The server keeps generating after a listener disconnects and serves late joiners the same bytes, so a chunk stopped part-way (no error) is safe to continue with a Range request.

**Credits.** Unchanged code path: a chunk is recorded the first time a response for it reaches the recording interceptor. A local hit makes no request, so nothing is recorded. A partly cached chunk continued from the server sends a Range request; the server answers it as a hit, and recording a hit never overwrites a fresh chunk's credits (the existing `recordCached` rule). Consent and estimates still count only `NOT_FETCHED` chunks. (Corrected on 2026-12-25: a played chunk can be `NOT_FETCHED` again after a re-post, which takes each chunk's status from what the server still has; see the consent guard below.)

**Consent guard (2026-12-25, from REVIEW-001).** Play all's consent sheet and the card's "~N cr to play" count `NOT_FETCHED` chunks that are not complete on the phone; the consent records which hashes it covered. Because the player loads chunks shortly before their turn (about 50 s of audio ahead), a chunk that was local at the tap can be cleared or evicted before it loads, and after a re-post the server would generate it. So the download step refuses to open, without any request, a chunk that is `NOT_FETCHED`, not complete on the phone and not covered by the consent; playback stops with the existing "Play again to generate it (~N credits)." message, and the next Play all asks as usual. Chunks before it play as normal. No backend change.

**Cached-only requests (2026-12-26, from the maintainer's testing).** The server generates whenever a chunk's spec exists without audio; the R2 rules expire specs first, but a hand deletion or a failed audio write could still leave that state, and the app, showing the chunk as cached, would be charged without consent. So each play records the hashes its consent covers (Play all: the unique chunks it counted; a tapped chunk: itself, if not fetched), and every other chunk request carries `X-Readout-Cached-Only: 1`. The backend answers such a request 404 instead of generating (hits, ranges and joining a running generation unchanged; requests without the header unchanged, so older apps behave as before). The app's existing 404 path then re-posts, the chunk becomes not fetched, and playback stops with the cost. The backend change deploys before the release. This is a backend change, an exception to "Out of Scope: Backend changes", approved by the maintainer.

**Repeated chunks (2026-12-26).** A chunk repeated in one document (same hash) is generated once, so the consent, the card's estimate, the Play-all re-post cost and "spent" count each hash once; each row still shows its own cost.

**Row labels (decision 1).** The status line becomes, with "fresh" dropped since the credits show it:

- `Cached locally · 266 cr · 266 ch` when the hash is in the complete set (whatever the database status);
- `Cached in server · 0 cr · 266 ch` when the status is fresh or cached but the phone doesn't hold it;
- `Not fetched · ~266 cr` when the status is not fetched and the phone doesn't hold it.

A not-fetched chunk can be complete on the phone only through a response the interceptor recorded, which moves it to fresh or cached, so in practice "Cached locally" rows show their recorded cost. The label function takes the chunk and whether it is local; it stays a pure function in the data layer, testable on the JVM.

**"Cached in server" can go stale (decision 2).** Accepted. The label is the app's best knowledge; the server forgets audio after 90 days and the app does not ask. Playing such a chunk still takes the existing expired path (re-post, play if free, else stop with the cost).

**Remove from phone (decisions 3–5).** Long-pressing a chunk row whose audio is local opens a small menu with one item, "Remove from phone", and a note that replaying downloads it again. No confirm dialog. The item is not offered for the chunk currently loaded in the player. Removal affects only the phone's cache: not the server, not the recorded credits, not the database status. Every row with the same hash (in any document) turns to "Cached in server". Rows that aren't local show no menu on long-press. Tap keeps toggling the spoken text.

**Deleting a document.** After the document and its chunks are deleted from the database, the app removes from the cache every hash of that document that no remaining chunk (in any other document) still uses. The query for "hashes still in use" lives in the DAO; the decision of which to remove is tested.

**Clearing from Android's settings.** The cache lives in `cacheDir`, so "Clear cache" empties it. `SimpleCache` rebuilds its spans from the files present at start, so after a restart the set is empty and every row reads "Cached in server". While the process is alive, the foreground refresh catches missing files. "Clear storage" wipes the Library too, as today.

**Time to first audio.** `FirstAudio` gains a third outcome: a reading whose first chunk came from the phone (no response served between the tap and audio starting, while the first chunk is complete locally) is tagged "phone". The existing tags become "fresh" (a miss) and "server" (a hit). Settings store the latest reading per tag; Home's line reads "Time to first audio: fresh N ms · server N ms · phone N ms · variant X", each "–" until measured. The log line names the tag the same way.

**Docs and copy.**

- The About screen's cache section explains the three labels, "Remove from phone", the 200 MB limit with eviction of the audio played longest ago, and Android's "Clear cache".
- The privacy copy (About, top README, Android README) says plainly that played audio of the user's text stays in the app's private storage, unencrypted beyond Android's per-app sandbox, until evicted, removed, cleared, or its document deleted.
- The Android README gets a section on the cache; the top README's Measured section gets the "phone" replay reading; "Cache audio on the phone" leaves "What I'd do next".

**Size (decision 6).** 200 MB. At 128 kbps MP3 a paragraph chunk is about 300 KB, so it holds about 650 chunks, about 18 documents at the 10,000-character limit.

**Cycles (decision 10).** Two cycles, as in minify: "cache" on the branch `offline-cache/cache` (the module, the player wiring, labels, remove, delete, time to first audio, device check, review), then "launch" on `offline-cache/launch` (measurements, docs, v1.1.0 release, README update, review).

**Release.** v1.1.0 through the tag-driven release workflow; the pinned certificate is unchanged. A visible behaviour change, hence a minor version.

## Testing Decisions

- Tests check behaviour through public interfaces: what the player reads, what the Library records, which hashes are local. No assertions on `SimpleCache` internals or file names.
- **Prior art:** `ChunkSourceTest` drives the player's data source against MockWebServer under Robolectric and checks what the Library records; `FirstAudioTest` drives the clock with a fake time source; `CreditsTest` checks status lines and consent as pure functions; `RepositoryTest` covers document creation and delete against a fake API.
- **Tests (decision 9),** Robolectric with a real `SimpleCache` in a temporary folder and MockWebServer:
  - a chunk read to the end becomes complete; a replay reads it with no request to the server and records nothing more (credits unchanged after the sequence first play → replay → replay);
  - a chunk read only part-way is not complete; reading the rest sends a Range request for the remaining bytes, and the fresh chunk's credits are unchanged after the hit is recorded;
  - a load that fails part-way leaves no cached bytes for that hash;
  - removing a hash makes it not complete and the next read goes to the server;
  - deleting a document removes its hashes from the cache except those another document still has;
  - the status line for each combination of status and local/not local;
  - `FirstAudio` tags a reading "phone" when no response was served, and keeps "fresh" and "server" as before.
- Each tested item gets a mutation spec run with the Android mutation script, every mutation killed.
- On a device (not unit-tested): the labels and their live updates, the long-press menu and its absence for the playing chunk, airplane-mode replay, replay after R2 is emptied, Android's "Clear cache" (while running and after restart), eviction with a small test limit in a debug build, delete with shared sample paragraphs, background playback, notification and Bluetooth controls unchanged.

- Cached-only: backend tests for a cached-only miss (404, no ElevenLabs call), hit, range and joining a running generation; app tests that only consented chunks are requested without the header and voice samples never carry it; credit tests for repeated chunks in the estimate, consent and "spent" (with a repository sequence).
- Consent guard: Play all's consent and estimate skip chunks on the phone; a `NOT_FETCHED` chunk that is neither on the phone nor covered by the consent is refused without a request (no request reaches MockWebServer); a covered one still loads. Checked on a device with a re-posted document whose local chunk is removed before its turn.

## Out of Scope

- A "Download for offline" action that fetches a whole document ahead of time; only audio the player downloads (played or buffered ahead) is kept.
- A cache size setting, or an in-app "Clear all" button (Android's "Clear cache" covers it).
- Caching voice samples (decision 8).
- Encrypting the cache beyond Android's per-app sandbox (stated in the privacy copy).
- Asking the server whether a "Cached in server" chunk still exists (decision 2).
- Backend changes.

## Further Notes

- Decisions 1–10 were put to the maintainer on 2026-12-24 with recommendations, and all recommendations were accepted.
- The partial-chunk analysis relies on two server behaviours checked in the code on 2026-12-24: a generation runs as its own task and stores its audio even if every listener disconnects, and a request that joins a generation late receives exactly the same bytes from the start; a hit honours Range, a miss ignores it.
- A replay that is buffered ahead (the player loads the next chunk while one plays) is cached like a played chunk; that's already how the Library records it.
- Credits for checks against the real server need a budget agreed with the maintainer first; most device checks can use the fake backend or already cached chunks.

## Update Log

### [2026-12-25] Consent after a re-post: skip chunks on the phone, guard the gap
- **Why:** REVIEW-001 found that after a re-post, chunks the phone still holds are `NOT_FETCHED` again, so Play all asks to pay for them every time although they play locally for free. Not counting them alone would let a chunk cleared or evicted between the consent and its load be generated without consent, since the player loads chunks shortly before their turn. The maintainer chose an app-only guard over keeping the over-asking or adding a backend "cached only" request.
- **What changed:** corrected the Credits decision (a played chunk can be `NOT_FETCHED` again); added user stories 38-40; added the "Consent guard" implementation decision; added a Testing Decisions bullet for it.
- **Superseded items:** none (new item FIX-008).

### [2026-12-26] Pause buttons, repeated chunks and cached-only requests (launch cycle)
- **Why:** the maintainer's own testing of the 1.0.3 build found three things before the release: a Pause button that restarted the chunk (FIX-010, in every release so far); a repeated chunk counted more than once in the consent and "spent" (FIX-011, FIX-012); and a chunk whose server audio was deleted by hand, while its text remained, generated without consent (95 credits; FIX-013, FIX-014, in every release so far). The maintainer chose to fix all of them in v1.1.0, including a small backend change, and to release after the launch review (REVIEW-002), with the release records in a new "release" cycle.
- **What changed:** added user stories 41-42; added the "Cached-only requests" and "Repeated chunks" implementation decisions; added a Testing Decisions bullet. "Backend changes" stays out of scope apart from this one header.
- **Superseded items:** none (new items FIX-010 to FIX-014; TASK-012 and TASK-013 moved to the "release" cycle with REVIEW-003).

