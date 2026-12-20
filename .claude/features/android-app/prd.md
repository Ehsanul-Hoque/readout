# android-app — PRD

Source: `idea.md` in this folder and the approved design `docs/plans/2026-12-13-readout-v1-design.md` (§2, §7, §8). Decisions made in the PRD interview on 2026-12-16 are recorded here and win over the design doc where they differ (the debug server address, the visual direction, the mutation tooling).

## Problem Statement

A reviewer at ElevenLabs is looking at the CV of an Android engineer who wants to join the Creative App team. The CV is strong on Android but the reviewer has no way to *use* anything the candidate built, and the Python backend in this repo is invisible without a client. They want to install an APK, paste some text, enter their own ElevenLabs key, and hear it narrated quickly — while seeing that the app is built the way a senior Android engineer would build it: simple, idiomatic, tested, and honest about what it does with their key and their credits.

As a listener, the same person wants to paste an article and listen to it like a podcast: in the background, with the screen off, controllable from the notification or Bluetooth headphones, and resumable later without paying twice for audio already generated.

## Solution

A small Android app, Readout, with two screens:

- **Home:** enter an ElevenLabs API key (checked against the backend, showing remaining credits), choose a voice and a speed, paste text, see a live character count and credit estimate, and tap Generate. Generating is free: it asks the backend to prepare and chunk the text and returns a manifest.
- **Library:** every generated document, newest first, as an expandable card: title, chunk count, estimated vs spent credits, the A/B variant, Play all, and delete. Each chunk row shows its first words, size, and status (*not fetched · ~N cr*, *fresh · N cr*, *cache · 0 cr*), a play button, and a now-playing indicator; tapping a row reveals the spoken text the backend prepared.

Audio streams from the backend chunk by chunk through Media3, plays in the background with notification and Bluetooth controls, and resumes where the listener stopped, even after the app is killed. Before any credits are spent, the app shows what it will cost: Play all on a document with uncached chunks asks for confirmation with the total; a single chunk's row already shows its estimate. The app is deliberately verbose about how the system works: cache hits vs fresh generations, credits estimated vs actually charged, the spoken-form text, and time-to-first-audio.

The look is "Paper": a warm reading app. Light theme on a cream page with ink text and an amber accent; dark theme "Warm night" on espresso brown with warm off-white text and the same amber. Lora for titles, Work Sans for everything else.

## User Stories

### API key and account

1. As a reviewer, I want to paste my ElevenLabs API key once, so that I don't have to enter it every time I open the app.
2. As a reviewer, I want the app to tell me the key is valid and how many credits it has left, so that I know generation will work before I try it.
3. As a reviewer using a restricted key without account access, I want the app to accept the key and say credits are hidden, so that a key that works for speech isn't shown as broken.
4. As a reviewer with a mistyped or revoked key, I want a clear "ElevenLabs rejected this key" message next to the field, so that I know what to fix.
5. As a reviewer creating a new key, I want to see exactly which permissions to grant (Text to Speech: required; User access: optional, for credits; nothing else), so that I neither over-grant nor create a key that fails.
6. As a reviewer, I want a suggestion to set a credit limit on the key, so that I can cap what the app could ever spend.
7. As a reviewer, I want to read, next to the key field, that the key is stored only on this device, encrypted with Android Keystore, sent with each request, and never saved or logged by the server, so that I can decide whether to trust the app.
8. As a reviewer, I want to clear the stored key, so that I can remove it from the device when I'm done.
9. As a user, I want the key hidden by default with a show/hide toggle, so that it isn't visible over my shoulder.

### Writing and generating

10. As a user, I want to pick a narrator voice from a short list with descriptions, so that I can choose one that suits the text.
11. As a user, I want my chosen voice and speed remembered, so that I don't reset them every time.
12. As a user, I want to paste text into a large field and see a live character count and credit estimate, so that I know the cost before generating.
13. As a user, I want a warning under the text field not to paste personal or sensitive information, because text and audio are cached on the server for up to 90 days and replay for anyone who submits the same text, so that I understand the privacy trade-off.
14. As a user, I want Generate to be disabled for empty text and to explain the 10,000-character limit when I go over it, so that I don't get a confusing server error.
15. As a user, I want Generate to cost nothing and open the Library with my new document expanded at the top, so that I can review the chunks before spending credits.
16. As a user without a key, I want Generate to tell me a key is needed, so that I know what to do (the backend requires one to create documents).
17. As a user, I want a clear message when the server can't be reached or is rate-limiting me (with how long to wait), so that I know it's not my text that's wrong.

### Library

18. As a user, I want all my generated documents listed newest first, so that I can come back to any of them.
19. As a user, I want each document titled by its first line, so that I can recognise it.
20. As a user, I want to see each document's chunk count, estimated credits, and credits actually spent, so that I understand the cost of listening.
21. As a reviewer, I want to see which A/B variant (rules or api) produced each document, so that I can see the experiment mechanism working.
22. As a user, I want to expand a document to see its chunks, so that I can play any part of it.
23. As a user, I want each chunk row to show its first words, its size, and whether it is not fetched (with an estimate), freshly generated (with the credits charged), or served from cache (0 credits), so that I can see where my credits went.
24. As a reviewer, I want to tap a chunk to see its spoken text, so that I can see what text preparation did to the original.
25. As a user, I want to delete a document, so that I can keep the Library tidy.
26. As a new user, I want a friendly empty state in the Library explaining what will appear there, so that the screen isn't a blank page.

### Playback

27. As a listener, I want Play all to play every chunk of a document in order without gaps I notice, so that it sounds like one narration.
28. As a listener, I want to play a single chunk, so that I can re-listen to one part.
29. As a listener, I want audio to start while it is still streaming, so that I don't wait for the whole chunk to be generated.
30. As a listener, I want to see which chunk is playing, so that I can follow along.
31. As a listener, I want playback to continue with the screen off or in another app, so that I can listen like a podcast.
32. As a listener, I want play/pause/skip in the notification and on my Bluetooth headphones, so that I don't need to open the app.
33. As a listener, I want playback to pause when my headphones disconnect and to respect other apps' audio, so that it behaves like a proper media app.
34. As a listener, I want to change speed without regenerating audio or spending credits, so that I can listen faster.
35. As a listener, I want each document to resume at the chunk and position where I stopped, even after the app was killed, so that I can finish long articles over several sessions.

### Credits and consent

36. As a user, I want Play all on a document with uncached chunks to first show "N chunks not cached · ~X credits" and ask me to confirm, so that I never spend credits without seeing the cost.
37. As a user, I want a document whose chunks are all cached to play without a confirmation, so that free listening has no friction.
38. As a user, I want tapping a single chunk's play button to count as consent for that chunk only, since its row already shows its estimate, so that I'm not asked twice.
39. As a user, I want "spent" to reflect what ElevenLabs actually charged (from the server's response), not the estimate, so that the numbers are honest.
40. As a user without a key, I want cached chunks to still play and uncached ones to say "Add your ElevenLabs key to generate this chunk", so that I can still listen to what's already there.
41. As a user whose key ran out of credits, I want playback to stop with "Not enough ElevenLabs credits left for this key", so that I know why.
42. As a user returning to an old document whose server-side chunk data expired, I want the app to re-create it automatically and keep playing, so that old documents keep working. (Amended 2026-12-18 after REVIEW-003: the re-post is automatic and free, and playback keeps going only when what it is about to play is still cached; audio the server lost must be generated again, so playback stops with the cost and the next play asks as any other play does.)

### Verbose / developer view

43. As a reviewer, I want to see time-to-first-audio for my last plays (cold miss vs cache hit) on Home, so that I can see the streaming performance.
44. As a reviewer, I want the app to log time-to-first-audio and listen-through events to Logcat, so that I can inspect the measurements.
45. As a reviewer reading the code, I want a single module with about a dozen Kotlin files and no DI framework, so that I can understand the app in minutes.
46. As a reviewer, I want tests that run on the JVM and in CI, so that I can trust the app beyond a demo.

### Look and feel

47. As a user, I want the app to follow my phone's light/dark setting with a warm reading look in both, so that it is comfortable to use.
48. As a user, I want large, labelled touch targets and readable contrast, so that the app is easy to use one-handed.
49. As a user, I want a proper app icon, so that the app looks finished on my home screen.

### Developer experience

50. As the developer, I want a debug build that talks to my local backend on both the emulator and a real phone, so that I can develop without deploying.
51. As the developer, I want a mutation-check script for Kotlin tests like the Python one, so that every item's tests are proven to catch breakage.
52. As the developer, I want CI to run unit tests, lint, formatting, and a debug build on every pull request touching the app, so that regressions are caught before merge.

### Listening controls and feedback (added 2026-12-18)

53. As a user, I want to refresh my remaining credits from Home, so that the number is current after audio was generated on this or another device.
54. As a user, I want a key error that wraps onto two lines to stay aligned, so that it reads cleanly.
55. As a listener, I want to change speed from the mini player and from the notification, so that I don't have to go back to Home while listening.
56. As a listener, I want a 0.5× speed, so that I can follow difficult text slowly.
57. As a user, I want to hear a short sample of a voice before choosing it, without spending credits, so that I pick a voice I like.
58. As a user, I want female voices as well as male ones in the voice list, so that I can choose the voice I prefer.
59. As a user, I want to see that something is happening while the app waits for the server or for audio, so that I don't tap again or think it froze.

### Getting started (added 2026-12-19)

60. As a new user, I want a short About screen reachable from Home, so that I understand what Readout does without reading the README.
61. As a user, I want the About screen to explain when credits are spent and when replays are free, so that I'm not surprised by what generating costs.
62. As a user, I want the About screen to explain the shared server cache and what makes two chunks the same, so that I know why some audio plays at once and free, and what is stored.
63. As a curious user or reviewer, I want the About screen to explain the "rules" and "api" variant chip, so that the label on my documents makes sense.
64. As a reviewer, I want links from the About screen to the app's and the backend's READMEs, so that I can read the details when I want them.

### Sample documents (added 2026-12-21)

65. As a reviewer, I want to load a ready-made sample document into Home's text field with one tap, so that I can try Readout without writing or finding text.
66. As a reviewer, I want ten numbered sample documents that share some paragraphs, so that generating them in order shows some chunks as already cached and others as needing credits.
67. As a reviewer, I want the button to tell me which sample it loads next ("Load sample 4 of 10") and to remember that across restarts, so that I can work through the samples in order.
68. As a reviewer, I want a generated sample to be titled with its number in the Library, so that I can see which samples I have already generated.
69. As a reviewer, I want the samples to include numbers, a link, an email address and some Markdown, so that I can hear what the "rules" and "api" variants do differently.
70. As a reviewer, I want the About screen to explain that the samples share some paragraphs (each paragraph is a chunk), so some of a sample's chunks may show as cached while others are fresh, and that samples other people generated already play as cached unless I pick another voice, so that the mix of statuses makes sense.

## Implementation Decisions

**Project and stack**

- Single `:app` Gradle module, package and application id `dev.ehsanfahad.readout`, launcher label "Readout". Kotlin, Jetpack Compose with Material 3 (the plain Jetpack Compose BOM, not Compose Multiplatform artifacts), Media3 ExoPlayer + session + OkHttp data source, Room (with KSP), DataStore (preferences), Retrofit with kotlinx.serialization over OkHttp, Navigation Compose, lifecycle ViewModel.
- Toolchain versions follow the author's cached DarkChamber catalog where it overlaps: AGP 9.3.3, Kotlin 2.4.21, Gradle 9.7.1, Media3 1.11.1, lifecycle 2.11.0, activity-compose 1.13.0, core-ktx 1.19.1, coroutines 1.11.0, kotlinx-serialization 1.13.0, Robolectric 4.18.1 (for Room tests), JUnit 4.13.2, Spotless 8.12.0 with ktlint 1.8.0. Libraries not in that catalog (Room, KSP, DataStore, Navigation Compose, Retrofit, OkHttp MockWebServer, the Compose BOM, Media3 session and OkHttp data source) use their newest stable versions, checked against Maven when the project is scaffolded. AGP 9's built-in Kotlin support is used (no separate Kotlin Android plugin) if it works with KSP and Room at those versions; otherwise the scaffold item records what it used.
- `compileSdk` 37, `targetSdk` 36, `minSdk` 26.
- Manual dependency injection: one `AppContainer` created in the `Application`, holding the API client, database, repository, key vault, and settings. No Hilt, no use-case layer, no multi-module split. Target about 13 Kotlin source files, grouped as in design §7 (data, playback, ui).
- **Keep it minimal (author's decision, 2026-12-16):** the least code that does the job, written to be scanned quickly. No interfaces with a single implementation, no wrapper classes that only forward calls, no speculative options or configuration; inline small helpers rather than splitting them out. Where this PRD lists a "module", it can be a few functions in an existing file rather than a new class.
- **Base URL per build type:** debug uses `http://localhost:8000`, reached through `adb reverse tcp:8000 tcp:8000` so one debug build works on the emulator and on a real phone (changed from the design's `10.0.2.2`). Cleartext HTTP is allowed in debug only, and only for localhost, through a debug network security config. Release uses an HTTPS URL taken from a Gradle property, with a placeholder until the hosting feature provides the Cloud Run URL.

**Modules** (deep where it pays; each testable without a device):

- **API client:** a Retrofit interface for `GET /v1/voices`, `GET /v1/me`, `GET /v1/config`, `POST /v1/documents`, with serializable DTOs matching the backend contract in `backend/README.md` (manifest: `prep_version`, `variant`, `model_id`, `estimated_credits`, `chunks[]` with `index`, `hash`, `source_text`, `spoken_text`, `chars`, `cached`, `url`). An OkHttp interceptor adds `X-ElevenLabs-Key` when a key is stored. One error mapper turns HTTP failures into a small sealed set the UI understands: key rejected (401), out of credits (402), too long (413), rate limited (429, with the `Retry-After` seconds), unknown voice/invalid (422), upstream failed (502), not found (404), and unreachable (I/O). The same mapper is used for playback errors.
- **Database (Room):** two entities. *Document*: id, title (first non-blank line, trimmed), the original text (kept so the document can be re-posted), voice id, variant, prep version, model id, estimated credits, created time, resume chunk index, resume position. *Chunk*: document id, index, hash, source text, spoken text, chars, status (not fetched / cached / fresh), credits charged. A DAO with flows for the Library and suspend writes. Deleting a document deletes its chunks.
- **Repository:** the one place the UI and playback go for data. Creates a document (post text with voice and `install_id`, store the manifest, return the new id); observes the Library; records a chunk result from response headers; saves and reads the resume point; deletes a document; and re-posts a document after a chunk 404, replacing its chunk list with the new manifest. Each chunk's status comes from the new manifest (the server's cache decides what Play all must ask consent for); a chunk whose hash is unchanged keeps the credits it already cost, and "spent" is the sum of credits over all chunks. (Amended 2026-12-17 after REVIEW-001: keeping the old status let Play all spend credits without asking.)
- **Key vault:** stores the API key encrypted with AES-GCM under a non-exportable Android Keystore key; the ciphertext and IV live in DataStore. Jetpack security-crypto is not used (deprecated). The encrypt/decrypt step takes the secret key as a parameter so it can be tested on the JVM with a software key; obtaining the Keystore key is a thin wrapper checked on a device. The key is never logged, never put in a crash message, and never shown in full except when the user toggles visibility.
- **Settings:** DataStore preferences for the install id (random UUID, created once), voice id, speed, and the last TTFA readings.
- **Credits and consent (pure Kotlin):** functions for the live estimate of typed text, a document's estimate of uncached chunks, spent credits (sum of credits on fresh chunks), whether Play all needs confirmation and with what numbers, and each chunk's status line text.
- **Playback:**
  - `PlaybackService` is a `MediaSessionService` owning one ExoPlayer with audio focus and becoming-noisy handling on, a foreground service of type media playback, and the default Media3 notification. Media notifications are exempt from the Android 13 notification permission, so no runtime permission prompt is needed.
  - A player connection on the UI side wraps the `MediaController`: builds the queue (pure function: chunks + resume point → media items with `mediaId` = hash, the chunk URL, and the start index and position), plays all or one chunk, exposes now-playing and state as flows, saves the resume point on pause, on chunk transition, and every ~5 s while playing.
  - The chunk data source wraps Media3's OkHttp data source: it adds `X-ElevenLabs-Key`, reads `X-Readout-Cache` and `X-Readout-Credits` from each chunk response, and reports them to the repository. A 404 triggers the re-post and one retry; 401/402/429/502 stop playback with the mapped message; a miss with no key stored shows "Add your ElevenLabs key to generate this chunk".
  - Speed via `setPlaybackSpeed`, persisted; options 0.75×, 1×, 1.25×, 1.5×, 2×.
- **Measurements (small, fed by player events):** time-to-first-audio from the Play tap to the first `onAudioPositionAdvancing`, tagged with the first chunk's hit or miss, kept as the last cold and last hit reading and logged as `Log.i("TTFA", …)`; listen-through, logging each chunk that reached ≥90% without a skip and each replay of the same chunk, as `Log.i("Experiment", …)` with the variant. No analytics backend.
- **UI:** a `ReadoutViewModel` (one for both screens, created from the container) exposing screen state as `StateFlow`s; `HomeScreen` and `LibraryScreen` as stateless composables taking state and callbacks; Navigation Compose with two destinations, the Library taking an optional document id to expand. The Home key field checks the key via `/v1/me` when it is saved, showing "✓ N credits left", "✓ Key works · credits hidden" (restricted key, credits null), or the mapped error. The voice list comes from `/v1/voices`. The variant is fetched from `/v1/config` at start and shown in a small debug line with the TTFA readings; documents show the variant from their own manifest.
- **A/B contract:** `install_id` is sent on every `POST /v1/documents`, including re-posts after a 404 (the server otherwise falls back to `rules`, splitting the cache and the experiment group).

**Copy** (short and honest; the reviewer agent checks it against the code):

- Under the key field: "Stored only on this device, encrypted with Android Keystore. Sent with each request so the server can call ElevenLabs for you; the server never saves or logs it."
- Key permissions (collapsible, under the key field): grant **Text to Speech: Access** (required) and **Administration → User: Access** (optional, shows your remaining credits); nothing else is needed; consider setting a credit limit on the key.
- Under the text field: "Don't paste personal or sensitive information. Text and generated audio are cached on the server for up to 90 days and replay for anyone who submits the same text."
- Error and empty-state wording beyond these is the builder's, kept short and specific.

**Visual design ("Paper")**

- Material 3 colour schemes built from the chosen palette; dynamic colour (Material You) off so the look stays consistent. Light: cream background `#FBF7EE`, ink `#1C1917`, white surfaces, amber primary `#B45309`, a dark player bar with an amber `#F59E0B` play button. Dark ("Warm night"): espresso background `#16130F`, surfaces `#221D17`, text `#EDE6D8`, amber `#F59E0B`. Follows the system light/dark setting. Every text/background pair is checked for 4.5:1 contrast when the theme is built.
- Typography: Lora 600 for titles and document names, Work Sans 400/500/600 for everything else, bundled as font resources and mapped onto the Material 3 type scale.
- Icons: Material Symbols Rounded as vector drawables. The deprecated `material-icons-extended` artifact is not used.
- Layout follows the design §7 sketches and the approved mockup: rounded document cards, numbered chunk rows, a mini player bar at the bottom of the Library.
- Touch targets at least 48 dp, content descriptions on icon buttons.
- **Assets supplied by the author** (requested one item ahead of use): Lora and Work Sans font files and the Material Symbols icons from Google Fonts before the theme and screen items; the app icon (adaptive: foreground on a plain background) and the Library empty-state illustration, generated with Gemini or ChatGPT from prompts Claude writes.
- The ui-ux-pro-max skill's Jetpack Compose and UX guidelines are consulted when building screens, and its checklist (the Android-relevant parts) is run in the polish cycle.

**Tooling**

- The backend's mutation script is renamed `mutate-python.py`, with live references updated (the feature command, the `tdd` skill, `backend/README.md`, the backend mutations README); historical backend-core records are left unchanged.
- A new `mutate-android.py` starts from the author's DarkChamber script, adapted to the single `:app` module and its `testDebugUnitTest` task, and gains the `--update` re-anchoring the Python script has.
- Formatting: Spotless with ktlint, run in CI.
- CI: a GitHub Actions workflow on pull requests touching the app (and the workflow itself): JDK 17, Gradle cache, unit tests, Android lint, the Spotless check, and `assembleDebug`. Action versions are checked against their real tags when the workflow is written.

**Work order** (each cycle on its own branch with a draft PR, ending in a `readout-code-reviewer` review item):

1. **foundation:** mutation scripts; project scaffold and CI; theme; API client and error mapping; settings and install id; key vault; Room database; repository.
2. **screens:** navigation and ViewModel; Home (key check, permissions and trust copy, voices, speed, text field, estimate, Generate); Library (cards, chunk rows, spoken text, delete, empty state); a device run.
3. **playback:** playback service; chunk data source with header capture and errors; queue and resume; consent sheet; 404 re-post; TTFA and listen-through; a device run on the Pixel 7 Pro and the Poco X3, including background, notification, Bluetooth, and resume after the app is killed.
4. **polish:** app icon and empty-state illustration; UI checklist pass; one real-API check with an agreed small credit budget; README section for the app.

**Edge cases**

- Text that is only whitespace, or over 10,000 characters: Generate is disabled with the reason shown; a server 400/413 is still mapped if it happens.
- Key removed while a document plays: cached chunks keep playing; the next uncached chunk stops with the "add your key" message.
- A chunk 404 during Play all: re-post once with `install_id`; if the re-post fails or the hash disappears, stop with the mapped error rather than looping. (Amended 2026-12-18: after the re-post, continue only if nothing to be played needs generating; otherwise stop with "Expired on the server. Play again to generate it (~N credits)." A 404 means the audio is gone too, so continuing would spend credits without consent.)
- A document whose re-post produces different hashes (prep version changed on the server): its chunk list is replaced, statuses reset, the resume point is clamped to the new chunk count.
- Deleting the document that is currently playing stops playback first.
- Process death while playing: the resume point saved at the last transition/pause/5 s tick is used on the next play.
- Backend unreachable (debug without `adb reverse`, no network): a clear "Can't reach the Readout server" message, no crash.
- (Added 2026-12-18) **Key button:** one button under the key field reads Save while the field differs from the stored key and Refresh otherwise; Refresh re-checks `/v1/me` and shows the existing "Checking key…" state. A key error that wraps keeps its second line under its first, beside the icon.
- (Added 2026-12-18) **Speed everywhere:** speeds are 0.5×, 0.75×, 1×, 1.25×, 1.5×, 2×, one persisted setting. The mini player shows the current speed and opens the same list; the media notification has a speed button (a custom session command, offered only to Readout's own controllers, in line with the rule that other apps may play and pause but not change the queue) that moves to the next speed and wraps around. Speed stays purely in the player: nothing is sent to ElevenLabs and nothing is regenerated.
- (Added 2026-12-18) **Voice samples:** the backend's voice list gains a public `preview_url` per voice, fixed in the shortlist next to the voice id (the hosted server holds no key, so it can't look them up). They were checked with the ElevenLabs CLI on 2026-12-18: each answers without a key, so samples cost nothing. The app treats the field as optional, so an older server still works. A play/pause button beside the Voice field plays the selected voice's sample through the normal player (the notification and mini player read "Voice sample: <name>"). A sample is not a chunk: it is not timed as first audio, records no chunk result, saves no resume point and is never re-posted on a 404; the key is never sent with it (the key goes only to the Readout server).
- (Added 2026-12-18) **Voices:** eight premade narrators, a woman after each man: Brian, Bella, Eric, Sarah, Daniel, Alice, George, Lily (two American and two British of each). Brian stays first, so the default voice is unchanged.
- (Added 2026-12-18) **Progress:** the Generate button shows a spinner while the document is posted; the Voice field shows a spinner while the voice list loads; while audio is loading (a fresh chunk takes a few seconds), the mini player's button and the playing chunk's row show a spinner in place of the pause icon.
- (Added 2026-12-19; wording made exact after REVIEW-005) **About screen:** a third destination, opened from an info icon in Home's toolbar beside Library (it never opens by itself), with a back arrow. Static, scrollable text in short sections, only what a new user needs:
  - what Readout is: paste text, hear it read by an ElevenLabs voice, chunk by chunk;
  - your key: stored encrypted on this phone, sent only to the Readout server and never saved or logged there; Home lists which permissions to grant;
  - credits: generating a document is free and makes no audio; a chunk spends credits (at most one per character with `eleven_multilingual_v2`, often less on the user's plan) only the first time it is played; replaying a cached chunk is free; Play all asks first when it would spend credits;
  - cache: the server keeps the text and its generated audio for up to 90 days and replays the audio for anyone who sends the same text; a chunk's cache key is its spoken text, the voice, the model, the voice settings and the text-preparation version; playback speed and the neighbouring text are not part of it;
  - the A/B variant: each install is given "rules" (Readout's own rules rewrite numbers, maths, links and email addresses; ElevenLabs normalization off) or "api" (those are left to ElevenLabs normalization, on), half and half; both drop Markdown, skip code blocks and read code names, and the chip on each document shows which prepared it.
  Two links open the public repository's Android and backend READMEs in the browser. No live values (they are already on Home and in the Library).
- (Added 2026-12-21) **Sample documents:** ten sample documents built from a pool of about fifteen paragraphs, three paragraphs each, arranged so that each sample shares one or two paragraphs with earlier ones (for example sample 1 = A, B, C; sample 2 = B, D, E; sample 3 = C, E, F) and every paragraph appears in at least one sample.
  - Each paragraph is its own chunk: the server makes one chunk per paragraph, merges a paragraph under 200 spoken characters into its neighbour and splits one over 800, so every paragraph is written at 243–286 characters (237–313 once spoken), comfortably inside those limits under both variants (the "rules" variant lengthens numbers when it spells them out and shortens a link to its domain name). The cache key ignores neighbouring text, so a shared paragraph reuses the same audio in every sample with the same voice and variant. One sample costs about 750–830 credits; all ten about 4,000, because shared chunks are paid once. (Figures corrected after REVIEW-006: the plan said about 230 characters, 700 and 3,500.)
  - The paragraphs are short prose about listening and audio that also carries what text preparation handles: numbers, a year, a URL, an email address, a little Markdown (a heading marker, bold, a list), so the two variants sound different.
  - The number is never part of the text (it would be spoken and, being short, merged into the first paragraph, which could then never be shared). Instead, when the text being generated is exactly sample N, the Library title is "Sample N · " followed by the usual first-line title. Edited sample text is an ordinary document.
  - A text button under Home's text field reads "Load sample N of 10". Tapping it replaces the field's text with sample N and advances to the next number, wrapping from 10 to 1. The next number is kept in DataStore settings, so it survives restarts.
  - The About screen gains a short sample-documents note: the samples share some paragraphs, and each paragraph is a chunk, so a sample may show some chunks as cached and others as fresh; samples someone else already generated with the same voice and variant play as cached, and choosing another voice gives fresh chunks.
  - No backend change.

## Testing Decisions

- **Principle (author's decision, 2026-12-16): minimal code, only necessary tests.** A reviewer should be able to scan the whole app and its tests quickly. Test the logic that can silently go wrong (money, keys, data, resume); leave glue code, layouts and framework wiring to the device runs. No test for something the compiler or a library already guarantees, and no test written only to raise coverage.
- **What a good test is here:** it exercises behaviour through a module's public interface and survives refactors. The repository is tested with a real in-memory Room database and a MockWebServer standing in for the backend, not with mocks of its collaborators. Pure logic gets plain JUnit tests. No tests of private helpers or call order.
- **Where tests run:** all on the JVM (`testDebugUnitTest`), in CI and locally, with Robolectric only where the Android framework is needed (Room). No instrumented tests; device behaviour is covered by the device-run items.
- **What gets tests** (the necessary set):
  - error mapping: each status (and `Retry-After`) to its error, I/O failure to unreachable;
  - key vault encryption: round trip, and tampered ciphertext reads as no key;
  - repository (in-memory Room + MockWebServer): creating a document sends `install_id` and the key header and stores the manifest; a chunk result updates status and spent credits; a re-post keeps unchanged hashes' status and clamps the resume point;
  - credits and consent: estimate of uncached chunks, spent, when Play all needs confirmation;
  - queue building: play all from a resume point, and play one;
  - TTFA: measured from the Play tap to the first audio position advance, tagged hit or miss.
  - (Amended 2026-12-17, after FIX-016) a chunk's credit lifecycle as one sequence (generate, hit, re-post cached, hit, re-post not cached, generate again), since per-rule tests missed a bug in how the rules combine; the chunk data source's HTTP side (headers recorded, error messages, no retry of an HTTP error status, which would generate again); and the resume-point rule, moved out of the service into a pure function.
- (Added 2026-12-18) The speed list's next-speed rule (wraps after 2×) and the rule that a sample is not a chunk (no first-audio reading, no chunk recording) get small JVM tests; the backend's shortlist test covers the eight voices and that every voice has a preview URL. The buttons, spinners and notification button are checked on a device.
- (Added 2026-12-19) The About screen is static copy and navigation, so it gets no unit test: it is checked on a device (opens from Home, back returns, text readable in light, dark and large font, both links open), and its facts are checked against the backend by the reviewer agent.
- (Added 2026-12-21) Sample documents get one small JVM test: every sample paragraph stays inside the chunk limits (with room for the rules variant's expansion), samples after the first share at least one paragraph with an earlier sample and add at least one new paragraph, every pool paragraph is used, the next-sample number wraps from 10 to 1, and only exact sample text gets a sample title. While building, the samples are also run once through the backend's real chunker under both variants to confirm one chunk per paragraph and the shared hashes. The button, the Library titles and the About note are checked on a device against the fake backend.
- **What does not get unit tests:** the ViewModel and composables (thin; checked in device runs), the Retrofit interface and DTOs (exercised through the repository tests), the playback service's wiring (checked on a device, where real Media3 runs), listen-through logging (Logcat only), theme and copy (checked in device runs and by the reviewer agent).
- **Mutation checks:** every item that adds tested logic carries a mutation spec run with `mutate-android.py`; each mutation must be killed (or fail to compile, or hang). Items without tests (UI, playback wiring) are verified on a device instead.
- **Device runs:** the screens and playback cycles each end with a device-run item (emulator plus the Pixel 7 Pro; the Poco X3 for playback), against the local backend with the fake ElevenLabs client, so no credits are spent. One real-API check in the polish cycle, with a credit budget agreed beforehand and the credits logged in `progress.md`.
- **Prior art:** the backend's pytest suite in this repo (integration-style tests with a fake ElevenLabs client, mutation specs per item).

## Out of Scope

- Signed release APK, the release workflow and GitHub Release, the top-level README with measured TTFA numbers and the demo GIF: the **release** feature.
- Cloud Run, R2, and the real release base URL: the **hosting** feature.
- Design non-goals: word or paragraph highlighting synced to audio, offline download, LLM text preparation, real experiment analytics, KMP, URL scraping, user accounts.
- Editing a document after generating it, sharing documents, importing files.
- Tablet- or landscape-specific layouts (the app must work on the HONOR Pad X9, but gets no dedicated layout).
- Publishing to a store.

## Further Notes

- Test devices: Pixel 7 Pro (Android 17) as the main phone, Poco X3 (Android 12) as an older, aggressively battery-saving phone, HONOR Pad X9 (Android 13) available, plus an emulator. The author attaches them when an item needs them.
- Credits: development and device runs use the backend's fake ElevenLabs client. Any real-API check needs a budget agreed with the author first; the key goes only into the app on the device or the backend's gitignored `.env`, never into chat.
- The backend hand-off in `.claude/features/backend-core/progress.md` (REVIEW-004 entry) lists the contract details this app must honour: `install_id` on every post, `X-Readout-Credits` as the true charge, the error statuses, and restricted keys on `/v1/me`.
- Brainstorming mockups for the visual direction are in the gitignored `.superpowers/` folder.
- (Added 2026-12-19) The About screen links only to the Android and backend READMEs because the top-level README does not exist yet. When the **release** feature writes it, the About screen gains it as the first link (the Android and backend READMEs stay for details). The 90 days that the About screen and the warning under Home's text field promise is not enforced yet: the local store keeps everything, and the expiry is the storage lifecycle rule planned for the **hosting** feature, which must set it before any release build ships (found in REVIEW-005). If hosting chooses a different period, both texts change together.

## Update Log

### [2026-12-18] Listening controls, voice samples, female voices and progress feedback
- **Why:** the maintainer's requests after the real-API check (TASK-025): credits went stale on the second phone after generating on the first; speed could only be changed on Home; 0.5× was missing; there was no way to hear a voice before choosing it; the voice list was all male; loading had little visible feedback; and a wrapped key error was misaligned.
- **What changed:** added user stories 53–59 under "Listening controls and feedback"; appended five bullets to Implementation Decisions (key button, speed everywhere, voice samples, voices, progress); appended one bullet to Testing Decisions. The backend contract gains an optional `preview_url` per voice.
- **Superseded items:** none.

### [2026-12-19] About screen to get users started
- **Why:** the maintainer wants new users and reviewers to understand the app (credits, the shared cache and its key, the A/B variants) without reading the whole README.
- **What changed:** added user stories 60–64 under "Getting started"; appended an "About screen" bullet to Implementation Decisions; appended one bullet to Testing Decisions; appended one bullet to Further Notes (the root README link and the retention wording, for the release and hosting features). New cycle `about` (one task and its review). No backend change.
- **Superseded items:** none.

### [2026-12-21] Sample documents for reviewers
- **Why:** the maintainer wants reviewers to try the app without finding their own text, and to see the shared cache at work: generating overlapping samples in order shows some chunks cached and some needing credits, and the sample number in the Library shows which samples they have generated.
- **What changed:** added user stories 65–70 under "Sample documents"; appended a "Sample documents" bullet to Implementation Decisions (paragraph pool and overlap, chunk-size limits, content, title rule, button and saved next number, an About note on shared paragraphs and the shared cache); appended one bullet to Testing Decisions. New cycle `samples` (one task and its review). No backend change.
- **Superseded items:** none.
