# offline-cache

A follow-up to v1.0.1. The README's "What I'd do next" lists it first: "**Cache audio on the phone** (Media3's `SimpleCache`), so a replay starts without the network."

## What

Keep every chunk's audio on the phone once it has played, so a replay starts from local storage:

- Media3's `SimpleCache` with a `CacheDataSource` wrapped around the existing OkHttp data source, so the player reads a cached chunk from disk and only goes to the server for audio it doesn't have;
- a size limit with least-recently-used eviction, so the cache can't grow without bound;
- a document's cached audio removed when the document is deleted, except chunks another document still uses;
- each chunk row says where its audio is: **"Cached locally"** when the phone has it, **"Cached in server"** when only the server does (today's "cache" label);
- the user can remove one chunk's audio from the phone, after which its row goes back to "Cached in server";
- replay time to first audio measured before and after, on the same phone, and written into the READMEs;
- shipped as v1.1.0 through the existing `release.yml`; afterwards the "Cache audio on the phone" line leaves "What I'd do next".

## Why

- **Speed.** A cached replay now takes about 1.0–1.7 s to first audio (measured on v1.0.0 and v1.0.1), almost all of it the network round trip and the server reading the audio from R2. From local storage it should take a fraction of that, which is what the design's "near-instant" replay target asked for and the README admits isn't met yet.
- **Works offline.** A document already listened to plays on a plane or in a tunnel. Today every play needs the server.
- **Survives the server's expiry.** The server keeps audio up to 90 days. When it is gone, a replay now hits the 404 path ("Expired on the server. Play again to generate it (~N credits)"). With a local copy, a chunk the user already paid for keeps playing for free.
- **Less server load and bandwidth** for replays: each replay of a chunk today downloads it again.
- **It's the Android half of the caching story.** The server-side cache is the project's core idea; a client-side cache in front of it, with eviction and a clean delete, is the matching piece a reviewer for an Android role would look for.

## How it fits the current code

- `ChunkSource` builds the player's data source: `OkHttpDataSource.Factory` over an OkHttp client whose interceptor sends the key to the Readout server only and records each chunk response (`X-Readout-Cache`, `X-Readout-Credits`) in the Library. `CacheDataSource.Factory` would wrap that factory; nothing else in the player changes.
- Chunk URLs are `<server>/v1/chunks/<hash>.mp3`, and the hash already covers the spoken text, voice, model, voice settings and text-prep version. So the URL (or the hash alone, through a custom cache-key factory) is a correct cache key: the same audio for the same key, forever. Sample documents share paragraphs, so they share cache entries too.
- **Credits stay correct without changes:** a chunk is recorded (fresh with its credits, or cached) the first time the server answers for it. A local hit makes no request, so the interceptor sees nothing and records nothing, which is right: the chunk was already recorded. This needs a test anyway (see Tests), since credit rules are the ones that silently go wrong.
- **Time to first audio:** `FirstAudio` tags a reading by the first served chunk's `X-Readout-Cache`. A local hit serves nothing, so today it would be logged as a miss. It needs a third tag ("on the phone") so the numbers stay honest.
- **Chunk labels today:** a row's status line comes from the Library database: `not fetched · ~N cr`, `fresh · N cr` or `cache · 0 cr`. These record what the server said the first time (and what it cost); they don't say where the audio is now.
- **"Cached locally" can't be stored in the database.** Android's "Clear cache" in the app's settings empties the cache folder without telling the app, and eviction removes chunks on its own. So the label is read from the cache itself (is this hash's audio fully on disk?) whenever the Library shows, never saved; a cleared cache then shows "Cached in server" on the next launch with no extra code.
- **The expired path:** `PlaybackService` re-posts a document on a 404. With a complete local copy no request is made, so no 404 happens. The re-post still covers chunks that aren't cached locally.

## In scope

- **Cache:** one `SimpleCache` for the app, built once (it locks its folder), with `LeastRecentlyUsedCacheEvictor` and a `StandaloneDatabaseProvider`. Chunk audio only; voice samples maybe (see open points).
- **Delete:** deleting a document removes its chunks' cached audio, keeping any hash another document still has.
- **Labels:** "Cached locally" for a chunk whose whole audio is in the phone's cache; "Cached in server" for one the server has served before but the phone doesn't hold (wording for fresh and not-fetched chunks in the open points). A chunk only partly downloaded counts as not local. Labels update while the Library is open: after a chunk finishes downloading, after a removal, after eviction.
- **Remove one chunk from the phone:** an action on the chunk row (see open points) that deletes that hash's cached audio. The row turns to "Cached in server". It doesn't touch the server, the credits recorded, or other documents' rows of the same hash beyond their label (they share the audio, so they turn too). Not allowed, or deferred, while that chunk is playing.
- **Clearing from Android's settings:** the cache lives in the app's cache folder, so "Clear cache" empties it; on the next launch every row shows "Cached in server". ("Clear storage" wipes the Library too, as today.)
- **Measurement:** a third time-to-first-audio tag for local hits; replay readings before and after on the Pixel.
- **Docs:** the Android README (how the cache works, its limit, delete), the top README (Measured, What I'd do next), the About screen's cache section and the privacy copy, since audio of the user's text now stays on the phone until evicted or deleted.
- **Device check:** replay with the server unreachable (airplane mode), replay after the server copy is gone (R2 emptied), delete and replay, eviction at a small test limit, background playback and the notification unchanged.
- **Release:** v1.1.0 (a visible behaviour change), pinned certificate unchanged.

## Out of scope

- Downloading a whole document ahead of time ("Download for offline" button). Only audio that has played, or that the player has buffered, is kept.
- A settings screen for the cache size, or an in-app "Clear all" button (Android's own "Clear cache" covers that).
- Backend changes.
- Encrypting the cache on disk (the app's private storage is already per-app; the PRD should still say this plainly).

## Open points for the PRD

- **Where the cache lives:** decided by the clear-cache requirement: `cacheDir`, so Android's "Clear cache" empties it (Android may also clear it when storage is low, which is fine for a cache).
- **Label wording with cost:** the rows keep showing what a chunk cost. Proposed: `Cached locally · fresh · 266 cr` / `Cached in server · fresh · 266 cr` for a chunk generated for this phone, `Cached locally · 0 cr` / `Cached in server · 0 cr` for one the server already had, and `not fetched · ~N cr` unchanged. Or drop "fresh" from the line once the audio is cached anywhere.
- **"Cached in server" can go stale:** the server forgets audio after 90 days and the app can't know without asking. Accept it (the label is the app's best knowledge, and playing it still takes the existing expired path), or show "Cached in server" only for chunks played in the last 90 days.
- **Remove-from-phone control:** a long-press menu on the row ("Remove from phone"), a small icon shown only on "Cached locally" rows, or a swipe. And whether it asks to confirm (it's free to undo: playing again re-downloads at no credit cost, as long as the server still has it).
- **Size limit:** a chunk is a few hundred KB, so 100–200 MB holds hundreds of chunks. Pick one number.
- **Partly downloaded chunks:** if playback stops mid-chunk, `SimpleCache` keeps the bytes it has and later asks the server for the rest with a Range header. The server honours Range for stored audio, but a miss (audio not stored, e.g. a generation that failed) ignores Range and generates again; new audio spliced onto old bytes would sound wrong. Options: cache only complete chunks, drop a chunk's partial bytes when its load fails, or accept it because the server stores every completed generation.
- **Voice samples:** cache them too (cheap, same factory) or keep the cache to chunks only.
- **What a local hit means for the consent sheet:** chunks already played are already paid, so nothing should change; confirm no path asks consent for, or charges, a locally cached chunk.
- **Tests:** which behaviours get JVM tests (credits not recorded twice on a local hit, the delete that keeps shared hashes, removing one chunk, the label derived from the cache, the local tag in `FirstAudio`), and whether Robolectric or a fake data source is needed to drive `CacheDataSource`.
- **Cycles:** probably one build cycle plus the release.
