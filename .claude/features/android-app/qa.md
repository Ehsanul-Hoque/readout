# android-app — QA instructions

Readout for Android: paste text, hear it read by an ElevenLabs voice, chunk by chunk, with the credits and the cache visible. These cases cover the whole feature (foundation, screens, playback, polish and about cycles).

## Setup

- **Devices.** At least one recent phone (Android 14+) and one older or battery-saving phone (e.g. Android 12 on MIUI). An emulator is fine for UI cases. Bluetooth headphones for the media-control cases.
- **Backend, fake mode (default; spends nothing).** Run it from a folder *outside* `backend/`, so a `backend/.env` with a real key is never loaded:
  ```sh
  cd /tmp && ELEVENLABS_FAKE=1 ELEVENLABS_KEY= \
    uv run --project <repo>/backend uvicorn app.main:app --app-dir <repo>/backend --port 8000
  ```
  Every chunk then plays the same one-second tone. Check that `curl -i localhost:8000/v1/me` answers `401` (no fallback key).
- **Connect each device:** `adb reverse tcp:8000 tcp:8000`, then `cd android && ./gradlew installDebug`.
- **Keys.** Fake mode accepts any well-formed key, e.g. `sk_local_test_key_000000` (16–128 letters, digits, `_` or `-`). Real-API cases need your own restricted ElevenLabs key with **Text to Speech: Access** (and optionally **User: Access**), a credit limit on the key, and a budget agreed before testing. Never paste a real key anywhere but the app.
- **Error states** (402, 429, 404, 502, unreachable) need either a small stub server in front of the backend that answers the chosen status for `/v1/chunks/…`, or stopping the backend. A proxy that delays chunk responses by ~5 s makes loading states visible. Keep delays under 10 s: the app's read timeout is 10 s.
- **Logs.** `adb logcat -s TTFA:I Experiment:I` shows the measurements.

## Test cases

### Key and account

1. **Save a key.** Home → paste a key → Save. *Expected:* "Checking key…", then "10,000 credits left" (fake) or your real balance; the button now reads Refresh. Kill and reopen the app: the key is still there, hidden as dots.
2. **Show/hide.** Tap the eye icon. *Expected:* the key toggles between dots and plain text.
3. **Refresh.** Tap Refresh. *Expected:* "Checking key…" again, then the current credits (the button is disabled while checking).
4. **Restricted key (real API, no User access).** *Expected:* "Key works · credits hidden", not an error.
5. **Rejected key.** Paste a malformed key (e.g. `abc`) and Save, or a revoked real key. *Expected:* "ElevenLabs rejected this key." beside an error icon; a message that wraps keeps its second line aligned under the first.
6. **Permissions help.** Expand "Which permissions does the key need?". *Expected:* Text to Speech (required), User access (optional, for credits), nothing else, and the advice to set a credit limit. TalkBack announces it as expanded or collapsed.
7. **Trust copy.** *Expected* under the key field: stored only on this device, encrypted with Android Keystore, sent with each request, never saved or logged by the server.
8. **Clear.** Tap Clear. *Expected:* the key is removed; the field is empty after a restart.

### Writing and generating

9. **Voices.** Open the Voice list. *Expected:* eight voices in this order with descriptions: Brian, Bella, Eric, Sarah, Daniel, Alice, George, Lily. A spinner shows in the field while the list loads.
10. **Voice sample.** Tap the play button inside the Voice field. *Expected:* the voice's sample plays (a real ElevenLabs preview even in fake mode), the mini player and notification read "Voice sample: <name>", the button shows a spinner while loading, then pause. Choosing another voice stops the sample. No credits change.
11. **Speed.** Pick each speed: 0.5×, 0.75×, 1×, 1.25×, 1.5×, 2×. *Expected:* the choice persists after a restart.
12. **Character count.** Paste text. *Expected:* a live "N chars · ~N credits" line; the warning about personal information and the 90-day shared cache is visible.
13. **Generate.** Paste a few paragraphs → Generate. *Expected:* a spinner in the button, then the Library opens with the new document expanded at the top. Credits on Home are unchanged (Generate is free).
14. **Generate without a key.** Clear the key and paste text. *Expected:* Generate is disabled, with "Add your ElevenLabs key to generate." under it.

### Library

15. **Empty state.** Fresh install (or delete all documents) → Library. *Expected:* an illustration with "Nothing here yet" and a line explaining that documents appear here after Generate.
16. **Document card.** *Expected:* title from the first line, "N chunks · ~X cr to play · Y spent", a "rules" or "api" chip (TalkBack reads "A/B variant: …"), Play all, Show/Hide chunks, and a delete icon. Newest first.
17. **Chunk rows.** Expand a document. *Expected:* each row shows its first words, size and status: "not fetched · ~N cr", "fresh · N cr" or "cache · 0 cr".
18. **Spoken text.** Tap a chunk's text. *Expected:* the spoken form appears (with the "rules" variant, numbers, URLs, emails and maths are written out as words; code blocks read "Code sample skipped.").
19. **Delete.** Delete a document, including the one that is playing. *Expected:* it disappears; if it was playing, playback stops first.

### Playback

20. **Play one chunk.** Tap a chunk's play button. *Expected:* no confirmation (its row shows its estimate); a spinner shows on the row and in the mini player while it loads; it plays; the row and mini player show it as playing. Its status becomes "fresh · N cr" on a first play, and "spent" grows by that amount.
21. **Replay a chunk.** Play the same chunk again. *Expected:* "cache · 0 cr" behaviour: plays at once, "spent" does not change.
22. **Play all, uncached.** Play all on a document with uncached chunks. *Expected:* a sheet "N chunks not cached · ~X credits" asking to confirm. Cancel spends nothing; Confirm plays every chunk in order without noticeable gaps.
23. **Play all, all cached.** *Expected:* plays straight away, no sheet.
24. **Card button while loading.** With the chunk list hidden, Play all. *Expected:* the Play all button shows a spinner and reads Pause while audio loads; tapping it pauses.
25. **Mini player.** *Expected:* title, "Chunk n of m", a speed button (opens the same speed list) and play/pause.
26. **Background and screen off.** Start Play all on a long document, lock the phone, wait a few minutes (also on the battery-saving phone). *Expected:* playback continues; the notification shows title and controls.
27. **Notification controls.** *Expected:* play/pause, next/previous, and a speed button whose icon shows the current speed; each tap moves to the next speed (2× wraps to 0.5×) and the mini player follows.
28. **Headphones.** Use Bluetooth headphone play/pause (and next/previous if available). Disconnect them while playing. *Expected:* controls work; playback pauses on disconnect.
29. **Audio focus.** Play something in another app while Readout plays. *Expected:* Readout pauses or ducks like a normal media app.
30. **Resume.** Stop partway through a document; force-stop the app; reopen and Play all on it. *Expected:* it resumes at the same chunk and close to the same position (within ~5 s). After the last chunk finished, Play all starts over.
31. **Pause while loading.** Tap Pause while a chunk is still loading. *Expected:* the chunk still finishes downloading and its credits/status are recorded; Play again starts at once.

### Credits and consent (fake mode unless noted)

32. **Spent is the real charge (real API).** Play an uncached chunk. *Expected:* its row shows the credits ElevenLabs actually charged (often less than the ~1/character estimate), and Home's balance drops by that amount after Refresh.
33. **No key while playing.** Clear the key, then play a document with a mix of cached and uncached chunks. *Expected:* cached chunks play; the first uncached one stops with "Add your ElevenLabs key to generate this chunk."
34. **Out of credits (stub 402, or a real key at its credit limit).** *Expected:* playback stops with "Not enough ElevenLabs credits left for this key." The request is not retried.
35. **Expired chunk (stub: one 404, then normal).** Play a chunk the server reports as gone. *Expected:* the app re-creates the document silently and keeps playing only if what follows is cached; otherwise it stops with "Expired on the server. Play again to generate it (~N credits)." and the next Play asks as usual.

### Measurements

36. **Time to first audio.** Play a fresh chunk, then a cached one. *Expected:* Home shows "Time to first audio: fresh X ms · cached Y ms · variant …"; Logcat has a `TTFA` line per play (hit or miss, variant). Pausing before audio starts, or playing a voice sample, produces no reading.
37. **Listen-through.** Let a chunk play to its end, then replay it. *Expected:* `Experiment` lines "heard chunk …" and "replayed chunk …" with the variant; a voice sample logs nothing.

### About

38. **Open and back.** Tap the info icon on Home (left of Library). *Expected:* "About Readout" with sections What it is, Your key, Credits, Cache, Rules or api, and More detail; the back arrow returns to Home. It never opens by itself.
39. **Links.** Tap "Android app README" and "Backend README". *Expected:* each opens in the browser on the repository's `main` branch.
40. **Copy accuracy.** *Expected:* Credits says at most one per character, often less, and that Generate makes no audio; Cache says the server keeps the text and audio for up to 90 days and lists the cache-key fields (spoken text, voice, model, voice settings, text-preparation version; not speed or neighbouring text).

### Look and feel

41. **Themes.** Switch the phone between light and dark. *Expected:* "Paper" (cream, ink, amber) and "Warm night" (dark brown, off-white, amber) on every screen, readable contrast, including the About links and chips.
42. **Large font.** Set the system font to the largest size. *Expected:* nothing clipped; the card's buttons wrap to a second line instead of squeezing.
43. **App icon.** *Expected:* Readout's icon on the launcher, centred; with themed icons on, it takes the theme colour.
44. **TalkBack.** *Expected:* every icon button has a label (About, Library, Back, Show key, Delete document, Play/Pause chunk n, Speed n×, Loading); error and status messages are announced; section titles on About are headings.

## Edge cases

- Text of only spaces: Generate disabled. Over 10,000 characters: the field shows an error and Generate is disabled with "The text is over 10,000 characters; shorten it to generate."
- Backend stopped (or no `adb reverse`): Home and Library show "Can't reach the Readout server." with no crash. On a chunk, a network failure is retried for ~15 s with the spinner and the banner both visible, then stops.
- Rate limited (stub 429 with `Retry-After: 30`): "Too many requests; try again in 30 s."
- Server error (stub 502): "ElevenLabs couldn't complete the request; try again.", shown once; the request is not retried (a retry would generate again).
- A re-created document whose chunks changed on the server: the chunk list is replaced, statuses reset, the resume point is kept within the new chunk count.
- Force-stop during playback: the next Play all resumes from the last saved point (pause, chunk change, or 5 s tick).
- Tapping a voice sample while a chunk is still loading: the sample plays and no time-to-first-audio reading is recorded.
- Another app on the phone may play and pause Readout's session but cannot queue audio through it, and the notification's speed button is Readout's own.
- A fresh chunk has no seekbar until it is cached (known limitation).
- A chunk left before its first bytes arrive may be charged by ElevenLabs but show "cache · 0 cr" later (known limitation; the ElevenLabs balance is always right).

## Regression checks

- After any backend change: the voice list (eight voices, preview URLs), `X-Readout-Cache` and `X-Readout-Credits` on chunk responses, and the 401/402/404/413/429/502 mappings above.
- Credits: across generate → replay → expired re-create → replay, "spent" never drops and never counts a chunk twice.
- The key is never sent to any host but the Readout server (voice samples come from ElevenLabs' public storage without it).
- Playback in the background on the battery-saving phone, and resume after force-stop.
- Light and dark theme and large font on Home, Library and About.
- `cd android && ./gradlew testDebugUnitTest lintDebug spotlessCheck assembleDebug` passes (what CI runs).

## Update [2026-12-21] — Sample documents for reviewers

**What changed in this update:** Home gained a "Load sample N of 10" button that fills the text field with one of ten sample documents. The samples are built from fifteen paragraphs, each its own chunk, and share paragraphs with earlier samples, so generating them in order shows some chunks already cached and others still to be paid for. A generated sample is titled "Sample N · …" in the Library, and the About screen has a "Sample documents" section. Separately, a failed voice list now shows its error and Retry under the Voice field instead of under Generate.

### New test cases

45. **Load a sample.** On Home, tap "Load sample 1 of 10". *Expected:* the text field holds three paragraphs (the first starts "In 1877, Thomas Edison"), the count reads about 830 characters, and the button now says "Load sample 2 of 10". Tapping it again replaces the text rather than adding to it.
46. **Wrap and memory.** Tap the button until it reads "Load sample 10 of 10", tap once more, then force-stop and reopen the app. *Expected:* after sample 10 the button says "Load sample 1 of 10", and the number survives the restart (the text field does not).
47. **Sample titles.** Generate sample 1. Then load sample 2, add a word, and generate it. *Expected:* the first document is titled "Sample 1 · In 1877, Thomas Edison…"; the edited one has an ordinary title (its first line).
48. **Shared chunks.** With a voice not used before (or the local fake backend), generate sample 1 and play its second chunk, then generate sample 2. *Expected:* sample 2's first chunk (the same paragraph) shows "cache · 0 cr" and its other two "not fetched", and the document's "to play" estimate leaves the cached chunk out.
49. **About.** *Expected:* a "Sample documents" section between Cache and Rules or api, saying the samples share paragraphs (one chunk each), so some chunks show as cached and others as not fetched, and that another voice gives fresh chunks.
50. **Voice list failure.** Start the app with the backend stopped. *Expected:* "Can't reach the Readout server." with Retry on its right sits directly under the Voice and Speed fields; Generate's hint reads "The voice list didn't load; retry above." Start the backend and tap Retry: the error goes away while it loads (the Voice field shows a spinner), then the voices and the key's credits appear.
51. **Generate failure.** With the voices loaded, stop the backend and tap Generate. *Expected:* the error shows under Generate with no Retry button; tapping Generate again is the retry.

### New edge cases

- A Retry that fails again: the error disappears while loading and comes back, so the tap visibly did something.
- With a large font, the count line under the text field wraps only after its middle dot ("827 chars ·" / "~827 credits") and the button stays on the right.
- On the hosted server, samples other people already played with the same voice and variant show as cached from the start; a different voice gives fresh chunks.
- A sample paragraph edited in the code becomes a new chunk with a new cache key; the length test fails if a paragraph leaves the 220–500 character band.

### Regression checks for this update

- Generate with ordinary pasted text: title from the first line, unchanged.
- Key Refresh and Clear beside the key status, and the key-error message, unchanged.
- The Voice field's loading spinner at start-up and the voice-sample button once the list loads.
- About screen in light and dark and at a large font, with the new section.
