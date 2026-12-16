# android-app

Source: `docs/plans/2026-12-13-readout-v1-design.md` (approved 2026-12-13), mainly §2, §7 and §8. That doc wins if this file disagrees with it, except where this file records a later decision (marked **Later decision**).

## What

The Readout Android app: paste text, see it split into chunks with a credit estimate, and play the whole document or any single chunk as streamed ElevenLabs narration from the Readout backend (`backend/`, finished in the backend-core feature). Past documents live in an on-device Library with per-document resume, and playback continues in the background with notification and Bluetooth controls.

## Why

The CV is strong on Android, so the app must look like the work of an experienced Android engineer who keeps things simple: idiomatic Compose, Media3 streaming audio (a bonus skill in the job ad), Room, and tests. A reviewer must be able to scan it in minutes. It is also the only way a reviewer will see the backend in action: they install the APK, enter their own ElevenLabs key, and use it.

The app is deliberately **verbose**: it shows how the system works (chunks, cache hit vs fresh, credits estimated and spent, the spoken-form text, time-to-first-audio).

## In scope

- **Project setup:** `android/` Gradle project, single `:app` module, Kotlin, Jetpack Compose + Material 3, version catalog. `applicationId` `dev.ehsanfahad.readout`, launcher label "Readout". Manual DI with one `AppContainer` in the `Application`; no Hilt, no use-case layer. Target about 13 Kotlin files (layout in design §7).
- **Networking:** Retrofit + kotlinx.serialization over OkHttp, matching the backend contract in `backend/README.md`: `GET /v1/voices`, `GET /v1/me`, `GET /v1/config?install_id=`, `POST /v1/documents`, `GET /v1/chunks/{hash}.mp3`. `BASE_URL` per build type: debug → `http://10.0.2.2:8000` (cleartext allowed in debug only); release → the Cloud Run URL, a placeholder until the hosting feature exists.
- **Key storage:** the ElevenLabs key encrypted with an Android Keystore AES-GCM key, ciphertext in DataStore (Jetpack security-crypto is deprecated). Never logged.
- **Install id and A/B variant:** a random install id generated once and kept in DataStore. Fetch the variant from `/v1/config`, and send `install_id` on **every** `POST /v1/documents`, including re-posts after a 404. Show the variant on the document header.
- **Home screen:**
  - API key field, checked via `/v1/me`, showing remaining credits. A restricted key without User read access is valid with credits `null`: show "credits hidden" rather than an error.
  - Voice dropdown from `/v1/voices`; speed control.
  - Text area with a live character count and credit estimate; Generate; Library button; a small time-to-first-audio readout.
- **Trust and warning copy** (design §7 wording):
  - Under the key field: "Stored only on this device, encrypted with Android Keystore. Sent with each request so the server can call ElevenLabs for you; the server never saves or logs it."
  - Under the text field: "Don't paste personal or sensitive information. Text and generated audio are cached on the server for up to 90 days and replay for anyone who submits the same text."
- **Later decision (2026-12-16): API key permissions.** Next to the key field, tell people which permissions to grant when they create a restricted ElevenLabs key:
  - **Text to Speech: Access** (required).
  - **Administration → User: Read** (optional; lets the app show remaining credits).
  - Nothing else is needed.
  - Suggest setting a per-key credit limit.
- **Generate:** posts the document (free), saves the manifest to Room, opens the Library with the new document expanded at the top.
- **Library screen (Room):**
  - Expandable document headers: title (first line), chunk count, estimated vs spent credits, variant, play-all, delete.
  - Chunk rows: index, first words, characters, a status line (*not fetched · ~N cr* / *fresh · N cr* / *cache · 0 cr*), play button, now-playing indicator. Tap a chunk to show its spoken text.
  - A clear empty state.
- **Playback (Media3):**
  - `PlaybackService : MediaSessionService` owns the ExoPlayer; the UI talks to it through a `MediaController`.
  - Play all = queue every chunk (`mediaId` = hash), starting at the saved chunk and position. Play one = a queue of that chunk.
  - Now-playing from `onMediaItemTransition`. Resume point per document (chunk index + position) saved on pause, on transition and every ~5 s; resume survives killing the app.
  - Speed via `setPlaybackSpeed`, persisted in DataStore; costs no credits.
  - Audio focus, becoming-noisy, notification and Bluetooth controls from ExoPlayer and the media session.
  - A thin `DataSource.Factory` around `OkHttpDataSource` adds `X-ElevenLabs-Key` and reads `X-Readout-Cache` and `X-Readout-Credits`, writing hit/miss and credits to Room.
- **Credit consent:** Play-all on a document with uncached chunks first shows a confirm sheet ("N chunks not cached · ~X credits"); confirming covers the whole document, including ExoPlayer preloading the next chunk. Tapping a single chunk's play button is consent for that chunk alone, since its row shows the estimate. "Spent" = the sum of `X-Readout-Credits` on completed misses (what ElevenLabs actually charged; the manifest estimate is an upper bound).
- **Errors** (from the backend hand-off):
  - No key: hits still play; a miss shows "Add your ElevenLabs key to generate this chunk".
  - 401 rejected key; 402 no credits left for this key; 429 with `Retry-After`; 502 upstream failure; 413 over 10,000 characters.
  - 404 on a chunk: the chunk spec expired on the server, so re-post the document (with `install_id`) and retry.
- **Time-to-first-audio:** from tapping Play to the first `AnalyticsListener.onAudioPositionAdvancing`, recorded with the first chunk's hit/miss, shown on Home and logged as `Log.i("TTFA", …)`.
- **Experiment events (local only):** log chunk listen-through (played to ≥90% without skipping) and replays, for the A/B metric in design §8. No analytics backend.
- **UI quality:** stock Material 3, one accent colour, generous spacing, good typography. No custom design system or animation work.
- **Later decision (2026-12-16): UI assets supplied by the author.** Claude asks for what it needs; the author supplies it and puts the files in the project:
  - fonts and icons from Google Fonts (name the family, weights and icon names);
  - the app icon, generated with Gemini or ChatGPT from a prompt Claude writes (adaptive icon: foreground on a plain background, readable at small sizes);
  - illustrations, such as the Library's empty state, generated the same way from Claude's prompts.
  Ask for each asset before the item that uses it, so the item isn't blocked waiting for it.
- **Tests:** JVM unit tests for the logic worth testing (repository, manifest → Room mapping, header capture, consent and estimate maths, resume, error mapping), with fakes instead of the network. Exact choice settled in the PRD.
- **CI:** `.github/workflows/android.yml` on pull requests touching `android/`: unit tests, lint, `assembleDebug`.

## Out of scope (later features)

- Signed release APK, `release.yml` and GitHub Release: the **release** feature, which also writes the top-level README (with the key permissions list and measured TTFA numbers) and the demo GIF.
- Cloud Run, R2 and the real release `BASE_URL`: the **hosting** feature.
- Design §2 non-goals: word or paragraph highlighting, offline download, LLM text prep, real experiment analytics, KMP, URL scraping, user accounts.
- Publishing to a store.

## Open points for the PRD

- How to split the work into cycles (for example: project and data layer, screens, playback, polish and CI).
- Minimum SDK (proposal: 26, which Keystore AES-GCM and Media3 both support comfortably).
- Whether to add a few Compose UI tests or keep to JVM tests plus the device run.
