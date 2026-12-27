# Readout for Android

Paste an article, pick a voice, and listen to it like a podcast. The app sends the text to the
[Readout backend](../backend/README.md), which prepares it for speech, splits it into chunks and
streams each chunk from ElevenLabs. Audio plays in the background, from the notification and from
Bluetooth headphones, and each document resumes where you stopped, even after the app was killed.

Credits are never spent without you knowing: a chunk's row shows what it would cost, Play all asks
first when anything still has to be generated, and the app records what ElevenLabs actually charged.

Kotlin, Jetpack Compose (Material 3), Media3 (ExoPlayer and a media session), Room, DataStore,
Retrofit with kotlinx.serialization, OkHttp. No DI framework: one `AppContainer` built by hand.

## What it does

- **Home:** your ElevenLabs API key (checked against the backend, showing your remaining credits,
  with Save or Refresh), a voice with a free sample to listen to, a speed, and the text, with a
  live character count and credit estimate. Generate is free: it only asks the backend to prepare
  the text. "Load sample N of 10" fills in one of ten sample documents that share paragraphs, so
  generating them in order shows cached and uncached chunks side by side; generated samples are
  titled "Sample N" in the Library.
- **Library:** each document with its chunks, what is left to play and what was spent, and the A/B
  text-preparation variant it was made with. Play all or one chunk; tap a chunk to see the text as
  it is spoken (numbers, code and URLs rewritten for speech). Each chunk says where its audio is:
  "Cached locally", "Cached in server" or "Not fetched".
- **Cache on the phone (v1.1.0):** every chunk the player downloads stays on the phone, in the app's
  cache folder (Media3's `SimpleCache`, 200 MB, least recently played dropped first), so replays
  start from storage, work offline and survive the server forgetting the chunk. Long-press a
  "Cached locally" chunk for "Remove from phone"; deleting a document frees its chunks unless another
  document shares them; Android's "Clear cache" for Readout empties it. The labels are read from the
  cache itself, never stored, so they follow eviction and clearing. Play all's consent skips chunks
  on the phone and refuses, without a request, one that has left the phone by its turn.
- **Playback:** a mini player with speed, the media notification (with a speed button that shows
  the current speed), Bluetooth controls, pause when headphones disconnect, and resume points saved
  on pause, on each chunk change and every 5 seconds.
- **About:** a short page, from the info icon on Home, on the key, credits, the shared cache and
  its key, the sample documents, and the A/B variants, linking here for the details.
- **Measurements:** time to first audio (from the tap to the first sound: fresh, from the server's
  cache, or from the phone) on Home
  and in Logcat (`TTFA`), and chunks heard through and replayed (`Experiment`).

## Run it

You need Android Studio (or the Android SDK with JDK 17+) and a phone with USB or wireless
debugging, or the emulator.

1. Start the backend with the **fake** ElevenLabs client, which plays a one-second tone and spends
   nothing. Run it from a folder outside `backend/`, so a `backend/.env` holding a real key is
   never loaded:

   ```sh
   cd /tmp && ELEVENLABS_FAKE=1 ELEVENLABS_KEY= \
     uv run --project <repo>/backend uvicorn app.main:app --app-dir <repo>/backend --port 8000
   ```

2. Let the phone reach it: the debug build talks to `http://localhost:8000`.

   ```sh
   adb reverse tcp:8000 tcp:8000
   ```

3. Build and install the debug app:

   ```sh
   cd android
   ./gradlew installDebug
   ```

4. On Home, paste any well-formed key (the fake client accepts `sk_local_test_key_000000`), paste
   some text and tap Generate.

For real speech, restart the backend with `ELEVENLABS_FAKE=0` (still with no `ELEVENLABS_KEY`) and
paste your own key in the app. The release build reads its server from the Gradle property
`readout.releaseBaseUrl`.

## Your API key

Create a restricted key in ElevenLabs with only:

- **Text to Speech: Access** (required)
- **Administration → User: Access** (optional; lets the app show your remaining credits)

Nothing else is needed. Consider setting a credit limit on the key, to cap what the app can ever
spend.

The key is stored only on the device, encrypted with Android Keystore, and kept out of backups. It
is sent with each request so the server can call ElevenLabs for you; the server never saves or logs
it. The app sends it only to the Readout server: never to voice samples or any other host, and
other apps on the phone can control playback but cannot queue audio through Readout's media
session.

## Measured on real phones

One check against the real ElevenLabs API (2026-12-18), with a 1,190-character text in two chunks:

| | Pixel 7 Pro (Android 17) | Poco X3 (Android 12, MIUI) |
|---|---|---|
| Time to first audio, freshly generated | 3,410 ms (ElevenLabs' first byte: 2.0 s) | 2,781 ms |
| Time to first audio, from the cache | 650–977 ms | — |
| Credits charged (estimate: ~1,189) | 475 | 475 |

The estimate counts one credit per character on purpose, as an upper bound; plans charge less. The
app's records matched the account's balance exactly (950 credits in all). On the Poco, playback ran
to the end with the screen off under MIUI's default battery settings.

### Replays from the phone

The same 91-character chunk on the Pixel 7 Pro, against the hosted server:

| | Time to first audio |
|---|---|
| v1.0.1, from the server's cache (five replays, 2026-12-24) | 805–903 ms, median 896 |
| v1.1.0 code, from the phone (five replays, 2026-12-26) | 229–476 ms, median 241 |
| v1.1.0 code, from the phone, app's network blocked | 234 ms |

A Poco X3 replayed a chunk from the phone in 335 ms. An earlier test build that checked every cached
file after each read measured 536–790 ms; the check now runs only when the Library shows.

### Size

Release builds run R8 (code shrinking, optimisation and obfuscation) and drop unused resources. Measured
on the Pixel 7 Pro, app size from Settings:

| | v1.0.0 (no R8) | v1.0.1 (R8) |
|---|---|---|
| APK | 14.1 MB | 3.3 MB |
| Code (DEX, uncompressed) | 35.3 MB | 4.5 MB |
| Installed app size | 50.2 MB | 8.0 MB |

The libraries' own keep rules were enough, and `app/proguard-rules.pro` holds no rules. Every screen
and playback path was checked on the shrunk build; an expired chunk's re-post, which can't be staged
on demand, was confirmed after the server cache was emptied ("Expired on the server…").
A cached chunk started in 0.9 and 1.2 s on v1.0.0 and in 1.1–1.7 s over five plays with R8; that time
is mostly the network, and so few readings show no clear difference. Each GitHub Release from v1.0.1
on carries `readout-<version>-mapping.txt.gz` to retrace stack traces.

## How it is built

```
app/src/main/java/dev/ehsanfahad/readout/
  ReadoutApp.kt            AppContainer: settings, API client, database, repository, player plumbing
  MainActivity.kt          Three screens with Navigation Compose
  data/
    Api.kt                 Retrofit API and DTOs, the key interceptor (Readout's server only), error messages
    Repository.kt          Documents and chunks: create, record a chunk's result, resume point, re-post
    Db.kt                  Room: documents, chunks, and the credit rules in SQL
    Credits.kt             Estimates, spent, when Play all must ask, the cost of carrying on after a re-post
    Settings.kt            DataStore: the encrypted key, voice, speed, install id, last first-audio times,
                           the next sample document
    SampleDocuments.kt     Ten sample documents built from shared paragraphs, one chunk each
    KeyVault.kt            AES-GCM with a key kept in Android Keystore
  playback/
    PlaybackService.kt     Media3 session service: the player, resume saving, speed, expired-chunk re-post,
                           and which controllers may do what
    PlayerConnection.kt    The UI's MediaController: play, pause, now playing, loading
    ChunkSource.kt         Chunk downloads: the phone's cache first, the key, X-Readout-Cache and
                           X-Readout-Credits, errors, no retries, the consent guard
    LocalAudio.kt          The phone's chunk cache: one SimpleCache, which chunks are whole, removal
    Queue.kt               Media items for Play all, one chunk, or a voice sample; the resume rule
    Speeds.kt              The speed list and the next-speed rule
    FirstAudio.kt          The time-to-first-audio clock
    Measurements.kt        Logs time to first audio and listen-through
  ui/
    ReadoutViewModel.kt    One view model for Home and the Library
    HomeScreen.kt          Key, voice and sample, speed, text and sample documents, Generate
    LibraryScreen.kt       Documents, chunks, consent sheet, mini player, error banner
    AboutScreen.kt         A minute's reading for new users: key, credits, cache, samples, the A/B variant
    Theme.kt               "Paper" (light) and "Warm night" (dark)
```

## Tests

```sh
cd android
./gradlew testDebugUnitTest lintDebug spotlessCheck assembleDebug assembleRelease   # what CI runs on every pull request
```

53 JVM tests cover the logic that can go wrong without anyone noticing: credits and consent
(including one chunk's whole credit lifecycle as a single sequence), the key vault and the key
header, chunk downloads against MockWebServer, queue building and resume, time to first audio,
speeds, and error messages. Screens and service wiring are checked on devices instead.

Each tested change has a mutation spec in `.claude/features/android-app/mutations/`, run with
`python3 -I .claude/scripts/mutate-android.py <spec>`: every deliberate break must make a test fail.

## Known limitations

- **A cancelled generation can go uncounted.** If you leave a chunk that is still being generated
  (another chunk, a skip, a delete) before its first bytes arrive, the server still finishes and
  caches it, and ElevenLabs still charges your key, but the app never sees the charge. That chunk
  later plays from the cache as "0 cr", so "spent" can read low. Your ElevenLabs balance is always
  right. A possible fix needs the backend to tell the paying install about the charge later.
- **The credit estimate is an upper bound**, one credit per character; the real charge depends on
  your plan.
- **"Cached in server" can be out of date.** The server forgets audio 90 days after its last use and
  the app doesn't ask; playing such a chunk takes the expired path (re-post, then play if free, else
  stop with the cost).
- **A chunk can be refused mid-play.** If Play all skipped a chunk as on the phone and it is cleared
  or evicted before its turn, playback stops there with what generating it would cost, and the next
  Play all asks for it.
- **A fresh chunk has no seekbar** in the notification until it is cached: it streams while
  ElevenLabs generates it, so its length isn't known yet.
