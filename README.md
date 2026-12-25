# Readout – Simple TTS App

**Streamed ElevenLabs narration for Android: chunked, cached, and careful with your credits.**

<p align="center">
  <img src="docs/media/readout-demo.gif" alt="Loading a sample document, generating it, and playing it: one chunk is already cached, and Play all asks before spending credits on the other two; then the speed changes to 1.25x" width="260">
</p>

Paste an article, pick a voice, and listen to it like a podcast. Readout is an Android app and a
small Python backend that turn text into narration with ElevenLabs, chunk by chunk: the first
paragraph starts playing while it is still being generated, the rest follow in the background,
and anything someone has already generated replays for free.

It is a portfolio project, built to show audio streaming on Android, a readable Python service in
front of a paid API, and the build, test and release work around both.

## Try it

1. Download `readout-<version>.apk` from the [latest release](https://github.com/Ehsanul-Hoque/readout/releases/latest)
   on an Android 8.0+ phone. The release notes and the `.sha256` file give its checksum.
2. Open it and allow your browser or file manager to install apps. Readout isn't on the Play
   Store, so Android or Play Protect may ask you to confirm.
3. In ElevenLabs, create an API key with restricted permissions:
   - **Text to Speech: Access** (required);
   - **Administration → User: Access** (optional: lets the app show your remaining credits).

   Nothing else is needed. A credit limit on the key caps what the app can ever spend.
4. Paste the key on Home and tap Save.
5. Tap **Load sample 1 of 10**, then **Generate**: this is free and makes no audio yet.
6. In the Library, tap **Play all**. It asks first when chunks still need generating, with an
   estimate (at most one credit per character; often less on your plan).

The ten samples share paragraphs, so later samples show some chunks as already cached. Chunks
that anyone has played before, with the same voice and text-preparation variant, play at once
and cost nothing.

## How it works

```mermaid
flowchart LR
    app["Android app<br/>Kotlin, Compose, Media3"]
    api["Backend on Cloud Run<br/>Python, FastAPI"]
    eleven["ElevenLabs<br/>text to speech"]
    r2[("Cloudflare R2<br/>chunk text and MP3s")]
    ci["GitHub Actions"]
    app -- "text, then chunks<br/>(your key in a header)" --> api
    api -- "new chunks and the credit check,<br/>with your key" --> eleven
    api <--> r2
    ci -- "keyless deploy" --> api
    ci -- "signed APK" --> release["GitHub Release"]
```

- **Your key, never the server's.** The key is stored on the phone, encrypted with Android
  Keystore, and sent with each request in a header. The server uses it for that call and never
  saves or logs it; it has no ElevenLabs key of its own. A public APK can't spend anyone's credits
  but its user's.
- **Paragraph chunks, streamed.** The backend prepares the text for speech and splits it into
  paragraph-sized chunks (short paragraphs are merged, long ones split at sentences, aiming for
  200 to 800 spoken characters per chunk). A chunk is generated only when it is first played, and
  its MP3 streams to the phone while ElevenLabs is still producing it.
- **Credits only when you play.** Generate is free. Each chunk row shows what it would cost, Play
  all asks before spending, and the app records what ElevenLabs actually charged, from a response
  header.
- **A shared cache.** A chunk's cache key is a hash of its spoken text, the voice, the model, the
  voice settings and the text-preparation version; playback speed and the text around it are not
  part of it. Whoever plays a chunk first pays for it, and everyone after replays it free.
- **Cached on the phone too.** Since v1.1.0 every chunk the phone downloads is kept there (Media3's
  `SimpleCache`, up to 200 MB, the audio played longest ago dropped first), so a replay starts from
  storage, works offline and outlives the server's copy. Each chunk says whether it is cached
  locally, cached on the server or not fetched; Play all only asks about chunks that really need
  generating, and refuses, without a request, any it skipped that has left the phone by its turn.
- **An A/B test of text preparation.** Each install is given one of two variants, half and half:
  `rules` (Readout's own rules rewrite numbers, maths, links and email addresses, ElevenLabs'
  normalisation off) or `api` (those are left to ElevenLabs' normalisation). The metric to compare
  them on is chunk listen-through: the share of chunks heard to their end without seeking, with
  replays as a warning sign. The app logs both events; there is no analytics backend.
- **Small, keyless infrastructure.** One Cloud Run instance at most (generation de-duplication and
  rate limits live in memory), scaling to zero when idle; R2 for storage. GitHub Actions deploys
  the backend with Workload Identity Federation, so no service-account key exists anywhere, and
  builds the signed APK from a version tag with the signing key kept in repository secrets.

## Measured

Time from tapping Play to the first sound, on the release build (v1.0.0-rc.1, Pixel 7 Pro, hosted
server, real ElevenLabs):

| | Time to first audio |
|---|---|
| Fresh chunk (generated while you wait) | 2.6 s |
| Cached chunk | 1.0 s |
| Cached chunk, server cold after 21 minutes idle | 7.9 s |

**Replays from the phone** (v1.1.0 code, same Pixel, 2026-12-26): 0.24 s median over five replays
(0.23 s with the app's network blocked), against 0.9 s median from the server's cache on v1.0.1.

The cold case is Cloud Run starting a container; opening the app usually wakes the server before
the first Play. More numbers, from two phones, are in the [Android README](android/README.md#measured-on-real-phones).

**Size.** Release builds are shrunk with R8 (code and resources): from v1.0.1 the APK is 3.3 MB instead
of 14.1 MB, and the app takes 8.0 MB on the phone instead of 50.2 MB. Each release also carries R8's
mapping file, so a crash from a published APK can be traced back to the source.

## Privacy

- **Your key** stays encrypted on your phone and is sent only to the Readout server, which never
  saves or logs it.
- **Played audio stays on your phone** in Readout's private storage, which other apps can't read; it
  isn't encrypted beyond that. It leaves when the 200 MB limit pushes it out, when you choose Remove
  from phone, when its document is deleted (unless another document shares the chunk), or when you
  clear Readout's cache in Android's settings.
- **Don't paste personal or sensitive information.** Text and generated audio stay on the server
  until 90 days after anyone last generates the same text or first plays its audio, and replay for
  anyone who submits it.

## Run it locally

Both halves run without spending credits: the backend has a fake ElevenLabs client that answers
every chunk with a one-second tone.

```sh
# Backend (needs uv): the fake client is the default
cd backend && cp .env.example .env && uv sync && uv run uvicorn app.main:app --reload

# App (needs the Android SDK and a phone or emulator): the debug build talks to localhost:8000
adb reverse tcp:8000 tcp:8000
cd android && ./gradlew installDebug
```

Then paste any well-formed key, such as `sk_local_test_key_000000`. The
[backend README](backend/README.md#run-it-locally) and the [Android README](android/README.md#run-it)
have the details, including how to keep a real key out of local runs.

## How it was built

Readout was built by its author with [Claude Code](https://claude.com/claude-code) as a pair
programmer. The author set the scope and made the decisions; Claude wrote most of the code,
test-first and one small work item at a time, and the author reviewed and committed every change.
The cloud setup (Google Cloud, Cloudflare, GitHub secrets) was done by hand and written up in
[`docs/deploy.md`](docs/deploy.md).

The process is kept in [`.claude/features/`](.claude/features/), one folder per feature: the idea,
a PRD with an update log, a kanban of work items recording what was actually done and its commit,
a progress log with the measurements, the review report a reviewer agent wrote at the end of each
cycle, and mutation specs (each test was broken on purpose to prove it catches the bug it is for).

## What I'd do next

- **Collect the A/B events.** The variants and the listen-through metric are designed, but the
  events only reach the phone's log. A small `POST /v1/events` endpoint counting listen-through per
  variant would close the loop; it needs durable storage, abuse limits and a privacy note.
- **Faster cache hits from the server:** stream the read from R2 instead of loading the whole
  chunk first, or redirect hits to presigned R2 URLs (which would move the credit headers the app
  reads).
- **Try a Flash model as the next experiment:** lower latency and about half the credits per
  character, at some cost in quality; the model is already part of the cache key.
- **Let the server refuse to generate:** a "cached audio only" request, answered with a 404 instead
  of a new generation, would back up the app's own rule that nothing is generated without consent.
- **More than one server instance:** generation de-duplication and rate limits live in one
  process's memory, so scaling out needs shared state, such as Redis.

## Further reading

- [Android app](android/README.md): what each screen does, how playback and credits are built,
  tests, known limitations.
- [Backend](backend/README.md): the API, caching, rate limits, configuration, tests.
- [Deploying the backend](docs/deploy.md): Cloud Run, R2, secrets and keyless deploys, step by step.

## License

[MIT](LICENSE)
