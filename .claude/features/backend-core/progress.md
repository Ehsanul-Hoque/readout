## Progress log

## [2026-12-14 10:00] TASK-001: scaffold backend uv project
- What changed: new `backend/` Python 3.12 project managed by uv, with FastAPI, uvicorn, Pydantic, pydantic-settings, httpx and num2words; dev tools pytest, pytest-asyncio, respx and ruff. Smoke test, `.env.example`, and root `.gitignore` rules for secrets, Python and Android.
- Files modified: `.gitignore`, `backend/pyproject.toml`, `backend/uv.lock`, `backend/.python-version`, `backend/.env.example`, `backend/app/__init__.py`, `backend/tests/test_smoke.py`.
- Notes for next developer: run everything from `backend/` with `uv run ...`. `pythonpath = ["."]` lets tests import `app` without packaging it. The project is a virtual (non-installed) uv project on purpose. `uv` was installed with Homebrew on 2026-12-14; CI will use `astral-sh/setup-uv`. Resolved versions are in `uv.lock` (FastAPI 0.168, Pydantic 2.14, ruff 0.17.7).

## [2026-12-14 10:30] TASK-002: backend CI workflow
- What changed: GitHub Actions workflow `backend` with one job ("lint and test") that installs with `uv sync --locked`, then runs ruff check, ruff format --check and pytest from `backend/`.
- Files modified: `.github/workflows/backend.yml`.
- Notes for next developer: the workflow only triggers on changes under `backend/` or to itself, so Android-only PRs won't run it. `--locked` fails the build if `uv.lock` is out of date with `pyproject.toml`: run `uv lock` locally and commit the lock. Verified locally only; the first real run is the text-prep PR (REVIEW-001 step). If GitHub branch protection is added later, require the check named "backend / lint and test".

## [2026-12-14 11:15] TASK-003: text-prep pipeline and Markdown stripping
- What changed: new `app/textprep.py` with a `Rule` type alias, an ordered `RULES` list and `prepare_text()`, which applies the rules in order. The first rule, `strip_markdown`, removes headings, emphasis (bold, italic, strikethrough), list markers, blockquotes and horizontal rules, turns links into their text and drops images, then tidies the leftover spaces while keeping paragraph breaks (the chunker needs blank lines).
- Files modified: `backend/app/textprep.py`, `backend/tests/test_textprep.py`, `backend/pyproject.toml` (pytest-asyncio loop scope).
- Mutation results (each restored afterwards):
  - Link rule removed: the `link` case failed.
  - Image rule removed: the `image` case failed.
  - Italic regex made naive (`\*(.+?)\*|_(.+?)_`): `underscores-inside-words` failed, because snake_case got mangled.
  - List-marker regex not anchored to the line start: `lone-asterisk` and `star-emphasis` failed.
  - Blank-line collapse removed: `horizontal-rule` failed.
  - Blank lines squashed to one newline: `paragraphs-kept` and `horizontal-rule` failed.
- Notes for next developer: rules are plain regexes, not a Markdown parser. That's deliberate: the input is pasted prose, and a parser would add a dependency and hide the rules from a reader. Code fences and inline code are not handled yet (TASK-004), and the code rules must run before `strip_markdown`, because emphasis and list rules would mangle code. `_tidy_whitespace` is private; later rules can call it if they leave gaps.

## [2026-12-14 12:00] TASK-004: code blocks and inline code
- What changed: two new rules run before `strip_markdown`.
  - `replace_code_blocks`: fenced blocks (``` or ~~~, with or without a language, unclosed to the end of the text) become "Code sample skipped.".
  - `speak_inline_code`: drops backticks and speaks identifiers. `max_size` becomes "max size", `client.stream` becomes "client dot stream", `run()` becomes "run", and `__init__` becomes "dunder init". Expressions like `x == 1` or `timeout = 2.5` keep their text for the math and number rules.
- Files modified: `backend/app/textprep.py`, `backend/tests/test_textprep.py`.
- Mutation results (each restored afterwards):
  - Markdown rules before the code rules: `dunder` failed (the bold rule eats `__init__`).
  - No end-of-text close for fences: `unclosed` failed.
  - Keeping the `()`: `call-parens-dropped` and `two-spans` failed.
  - Identifier guard removed: survived at first, because no case exercised it. Added `expression-keeps-decimal` and it then failed (`2.5` would become "2 dot 5").
  - Inline-code rule before the fence rule: survived. That's correct, not a test gap: the inline regex `` `([^`\n]+)` `` can't match across a fence, so only "code before Markdown" is load-bearing, and the code comment now says exactly that.
- Notes for next developer: "dunder" is the community spoken form for Python magic names. Identifier speech only covers ASCII-style identifiers (`[A-Za-z_][\w.]*`, optional `()`). The math rule (TASK-006) will speak operators inside kept expressions, and the number rule (TASK-007) the decimals.

## [2026-12-14 13:00] TASK-005: URLs read as their domain
- What changed: new rule `speak_urls`, run after `strip_markdown` so Markdown links have already become their text. Only unmistakable URLs count (an `http(s)://` scheme or a `www.` prefix). Each one is spoken as its host, with `www.` dropped and the port, path and query removed, and dots read as "dot". Sentence punctuation right after a URL (`.`, `,`, `;`, `:`, `!`, `?`, quotes) is kept.
- Files modified: `backend/app/textprep.py`, `backend/tests/test_textprep.py`, `.claude/features/backend-core/mutations/TASK-005.json` (first saved mutation spec).
- Mutation results: 7 of 7 killed. Path kept, `www.` kept, punctuation swallowed, a naive "any dotted word" regex (breaks `not-a-url` and `port-and-parens`), parentheses allowed inside URLs, the link rule dropped (breaks `link`), and the rule removed from the pipeline.
- Notes for next developer: bare domains without a scheme or `www.` (e.g. "example.com") are deliberately left alone, because a dotted-word rule would mangle "e.g.", "Node.js" and file names. The number rule (TASK-007) runs after this one. Ports and paths are already gone by then, but a digit inside a host (`s3.amazonaws.com` becomes "s3 dot amazonaws dot com") still reaches it, so TASK-007 should only convert standalone numbers, not digits inside words.

## [2026-12-14 13:30] TASK-005 amended: URLs with any scheme
- What changed: the maintainer asked for schemes beyond http(s). A URL is now any `scheme://…` (standard scheme syntax: a letter, then letters, digits, `+`, `-` or `.`; matched case-insensitively) or a `www.` prefix. It's still spoken as its host: `ftp://files.example.com/…` becomes "files dot example dot com", and `ssh://git@github.com:22/r.git` becomes "github dot com" (user and port dropped). A URL with no host is named by its last path segment: `file:///Users/me/notes.txt` becomes "notes dot txt".
- Files modified: `backend/app/textprep.py`, `backend/tests/test_textprep.py`, `mutations/TASK-005.json`.
- Mutation results: 10 of 10 killed (the 7 earlier ones plus scheme limited back to http(s), scheme matched case-sensitively, and no path fallback).
- Notes for next developer: emails (`me@example.com`) are not URLs and are still untouched; speaking them ("me at example dot com") would be a small separate rule, a candidate for TASK-006's symbol work if wanted.

## [2026-12-14 14:30] TASK-006: math, symbols and emails
- What changed: two new rules after `speak_urls`.
  - `speak_emails`, added at the maintainer's request: `me@example.com` becomes "me at example dot com", `mailto:` is dropped, `_` in the local part is read as a space, and `@handle` stays as it is.
  - `speak_math`: `O(n)` becomes "O of n" (word boundary, so `FOO(n)` is untouched); `^2` becomes "squared", `^3` "cubed", and other powers "to the power of"; `50%` becomes "50 percent"; and `==`, `!=`, `≠`, `<=`, `≤`, `>=`, `≥`, `->`, `→` and `&` become words.
  - TASK-004's inline-expression case now expects "x equals 1", which is the hand-off that item planned.
- Files modified: `backend/app/textprep.py`, `backend/tests/test_textprep.py`, `mutations/TASK-006.json`, `mutations/TASK-005.json` (re-anchored), `.claude/scripts/mutate.py`, `.claude/skills/tdd/SKILL.md`.
- Mutation results: 12 of 12 killed. The email guard (a word boundary and a non-empty local part together; removing only the `+` survived, because `\b` alone still protects `@handle`), mailto, the underscore, the Big-O boundary, Big-O not spoken, squared falling through to power, percent, `<=`, `&`, spacing not tidied, and each rule removed from the pipeline.
- **mutate.py bug found and fixed:** Python reuses a cached `.pyc` when the source's mtime (in whole seconds) and size match. The "squared missing" and "percent missing" mutants are byte-for-byte the same length and ran within a second, so the percent run silently tested the squared mutant (it reported the squared cases as the killers). Every run now gets its own empty bytecode cache via `PYTHONPYCACHEPREFIX`. TASK-005's spec was re-run under the fix, and all 10 verdicts still hold.
- Notes for next developer: "O(1)" is "O of 1" until TASK-007 turns digits into words; that test row will change then, which is expected. Operators are matched as plain substrings, so `->` inside a word (`x->y`) also becomes "x to y", which is fine for speech. There's no single `<` or `>` rule on purpose: they appear in prose and HTML-ish text too often.

## [2026-12-14 15:30] TASK-007: numbers as words
- What changed: `speak_numbers`, the last rule, uses `num2words`.
  - Order: versions (`v2.5` becomes "version two point five", `1.2.3` becomes "one point two point three"), then ordinals (`21st` becomes "twenty-first"), then years, then every other standalone number (`1,234` becomes "one thousand two hundred and thirty-four", `3.14` becomes "three point one four").
  - The comma `num2words` puts inside big numbers is stripped, so the narrator doesn't pause mid-number.
  - Digits inside words (`s3`, `mp3`) are untouched, thanks to word boundaries on both sides.
- **Design decision, years:** a 4-digit number (1100–2099) is read as a year only right after *in, since, by, from, until, of, circa* or *year*. "2048 bytes" stays "two thousand and forty-eight", and "1999 was…" at the start of a sentence reads as a plain number (correct, just formal). This is a heuristic; widening the word list is a one-line change.
- Files modified: `backend/app/textprep.py`, `backend/tests/test_textprep.py`, `mutations/TASK-007.json`.
- Mutation results: 9 of 9 killed. Year handling off, every 4-digit number treated as a year, version guard off, "version" not said, ordinals off, word boundary dropped (breaks `digits-inside-words`), thousands separator not recognised, num2words comma kept, and the rule removed from the pipeline.
- Notes for next developer: `num2words` uses British English ("one hundred **and** five"); `lang` can be changed if a US voice sounds odd. Units glued to digits (`100ms`) are left as they are for now. The older mutation specs (TASK-005/006) anchor a few lines in `RULES` that moved; re-anchor them if they're re-run (see the `tdd` skill).

## [2026-12-14 16:45] TASK-008: chunking
- What changed: `chunk_document(text) -> list[Chunk]` in `textprep.py`. `Chunk` is a frozen Pydantic model (`index`, `source_text`, `spoken_text`, `previous_text`, `next_text`). The typed errors are `EmptyDocument` and `DocumentTooLong`, both subclasses of `DocumentError(ValueError)`.
  1. Reject pasted text over 10,000 characters.
  2. Split on blank lines, keeping each fenced code block whole.
  3. Prepare each paragraph with `prepare_text`, and drop paragraphs with nothing to say (a lone image or rule).
  4. Pack paragraphs over 800 spoken characters into whole sentences of at most 800.
  5. Merge pieces under 200 into the next piece (or the last into the previous one) only when the result stays within 800.
  6. Attach the neighbours' spoken text for `previous_text`/`next_text`.
- Files modified: `backend/app/textprep.py`, `backend/tests/test_chunking.py` (new), `mutations/TASK-008.json`.
- Mutation results: 8 of 8 killed. The merge threshold off, the last piece not merged back, merging past the maximum, long paragraphs not split, fences split on their blank lines, empty paragraphs kept, the cap off by one (survived at first: the at-cap test only reached about 9,990 characters; fixed to exactly 10,000), and `previous_text` pointing at the chunk itself.
- Notes for next developer:
  - Thresholds are module constants (`MIN_CHUNK_CHARS`, `MAX_CHUNK_CHARS`, `MAX_DOCUMENT_CHARS`).
  - When a long paragraph is split, the whitespace between its sentences is normalised to single spaces in `source_text`.
  - The sentence splitter only breaks before a capital, digit, quote or bracket, so "e.g. this" stays together. A single sentence longer than 800 stays one chunk.
  - Stability under edits holds as long as the edited paragraph stays on the same side of the thresholds. Crossing them can change how its neighbours merge, which is acceptable: only the chunks around the edit change.
  - `textprep.py` is now about 340 lines. If REVIEW-001 finds it too long, chunking could move to its own module behind the same public names.

## [2026-12-14 18:00] TASK-009: text-prep variants (the A/B flag's server side)
- What changed:
  - `Variant` (`rules`, `api`).
  - `API_RULES`, which keeps only code and Markdown removal.
  - `PREP_VERSIONS`: `rules-1` and `api-1`. These are part of the future cache key; bump one whenever its rules change.
  - `prepare_document(text, variant) -> PreparedDocument(variant, prep_version, upstream_normalization, chunks)`.
  - The variant reaches every place text is prepared, including the splitting of long paragraphs into sentences.
- Files modified: `backend/app/textprep.py`, `backend/tests/test_variants.py` (new), `mutations/TASK-009.json`, `.claude/scripts/mutate.py` (drift), every older spec (re-anchored), `mutations/README.md`, `.claude/skills/tdd/SKILL.md`.
- Mutation results: 8 of 8 killed. The api variant running every rule, a shared prep_version, the normalization flag inverted, the variant not passed to sentence splitting, the variant not passed to paragraph prep, `prepare_document` ignoring the variant, the api variant keeping Markdown, and the reported variant always being `rules`.
- **Tooling:** TASK-009's one new import shifted every line, so all six older specs went NOT-APPLIED. `mutate.py` now follows drift: an anchor no longer on its line moves to its only occurrence, or to the one nearest the old line, and the result says `[moved: …]`. `--update` writes the new lines back. The three shared anchors I had pinned by hand earlier resolved to the same lines automatically. After `--update`, all 57 mutations across TASK-003 to TASK-009 were re-run and killed. (A false "moved" count in my check came from grepping "moved" inside the word "removed"; the real marker is `[moved:`.)
- Notes for next developer:
  - `upstream_normalization` maps straight to ElevenLabs' `apply_text_normalization` ("on" when True, "off" when False) in TASK-018.
  - The A/B assignment by install id (`/v1/config`) is TASK-026, and that item can be cut without touching this one: without it, everything uses `rules`.
  - The text-prep cycle is complete; next is REVIEW-001.

## [2026-12-14 18:20] FIX-001: CI could not resolve setup-uv@v10
- Root cause: the first CI run on PR #1 failed in "Set up job" with `Unable to resolve action astral-sh/setup-uv@v10`. TASK-002 took the latest release's major version as a tag, but setup-uv publishes only full version tags (`v10.4.2`, `v10.4.1`, …). `actions/checkout` does publish `v7`.
- What changed: `.github/workflows/backend.yml` pins `astral-sh/setup-uv@v10.4.2`, with a comment.
- Notes for next developer: running the workflow's commands locally can't catch a bad action reference; only GitHub resolves them. When adding an action, list its tags (`gh api repos/<owner>/<repo>/tags`) before choosing a ref. TASK-002 stays `to-be-tested` until this fix's run is green.

## [2026-12-14 19:10] REVIEW-001 findings, part 1: reviewer's P1 fixes and FIX-002
- The reviewer's fixes (P1, already in the working tree, checked by me):
  1. Numbers past `num2words`' range (307+ digits, including ordinals) raised an uncaught `OverflowError`; they're now left as written.
  2. `prepare_document(text, "api")` with a plain string got api rules but `upstream_normalization=False`, because `"api" is Variant.API` is false. It now coerces to `Variant`, and the test passes a plain string and checks all three fields.
- FIX-002, crafted input was quadratic: a 10k paste like `a.a.a.…@` took 1.19 s. The email regex retried a match from every letter, and timing each rule showed the URL scheme pattern did the same. Both got a lookbehind so a match can only start at the start of a local part or word. The time is now 0.0054 s, and a test holds it under 0.1 s. Bold and italic can still take 0.4–0.6 s on crafted 10k input, bounded by the cap.
- **For TASK-016:** run `prepare_document` off the event loop (`await asyncio.to_thread(prepare_document, text, variant)`), so one slow paste can't stall other requests on the single instance.
- Files modified: `backend/app/textprep.py`, `backend/tests/test_textprep.py`, `backend/tests/test_variants.py`, `mutations/FIX-002.json`.

## [2026-12-14 19:40] REVIEW-001 findings, part 2: FIX-003 and the rest
- FIX-003: "from 2020-2024" read as "twenty twenty-two thousand and twenty-four", and "-5" read as "-five". Two years joined by a hyphen or en dash are now a range ("twenty twenty to twenty twenty-four"), handled before the year-word rule. A hyphen or minus sign directly before a number at the start of a word is "minus". A hyphen after a word or a digit (`x-5`, `555-1234`) is still a hyphen. 5 of 5 mutations killed.
- Left on purpose (maintainer's call, 2026-12-14): integers over about 30 digits read with wrong trailing digits. Nobody pastes those into narration.
- `textprep.py` stays one module: the reviewer agreed at 378 lines. Revisit around 450.
- Design doc §8 corrected: the api variant removes Markdown **and code**.
- Files modified: `backend/app/textprep.py`, `backend/tests/test_textprep.py`, `mutations/FIX-003.json`, every older spec (re-anchored with `--update`).

## [2026-12-14 20:30] TASK-010: content-hash chunk key (cycle 2 starts)
- What changed: new `app/store.py` with `chunk_key(*, spoken_text, voice_id, model_id, voice_settings, prep_version) -> str`. It's sha256 over a canonical JSON array (sorted settings keys, compact separators, UTF-8), truncated to 16 hex characters, the same scheme as the portfolio pipeline's `cache.ts`. Neighbour text and playback speed are deliberately not parameters.
- Files modified: `backend/app/store.py` (new), `backend/tests/test_store.py` (new), `mutations/TASK-010.json`.
- Mutation results: 6 of 6 killed. voice_id left out, settings order mattering, a 12-character truncation, a `|`-joined (ambiguous) encoding, neighbour text added as a parameter, and a non-deterministic key.
- Notes for next developer:
  - `test_key_format_is_pinned` freezes `0894611e30a46317` for the test inputs. It's a self-frozen value on purpose: not proof of correctness, but an alarm. Any change to the encoding orphans every cached chunk, so if it fails, the change has to be deliberate (and should probably come with a `prep_version` bump instead).
  - The 16-character prefix is 64 bits, collision-safe for this cache's size by a wide margin.
  - TASK-012's `ChunkSpec` should hold exactly these key inputs plus `previous_text`/`next_text`, and compute its key with this function.

## [2026-12-14 21:00] TASK-011: typed settings
- What changed: `app/config.py` `Settings`, built with pydantic-settings. It reads environment variables, plus a `.env` in the working directory.
  - `STORE_DIR`: default `.audio-cache`.
  - `ELEVENLABS_FAKE`: default **on**, so nothing spends credits unless asked.
  - `ELEVENLABS_KEY`: a `SecretStr`, optional, and a local fallback only.
  - `DOCUMENTS_PER_MINUTE` (20) and `MISSES_PER_MINUTE` (30): must be positive.
  - `.env.example` now lists the rate limits too.
- Files modified: `backend/app/config.py` (new), `backend/tests/test_config.py` (new), `backend/.env.example`, `mutations/TASK-011.json`, `mutations/README.md`.
- Mutation results (unplanned, 4 of 4 killed): key typed as a plain `str`, `.env` not read (survived at first; the test overrode the env file, so it now `chdir`s and calls plain `Settings()`), fake off by default, and a zero rate limit allowed.
- Notes for next developer: tests must build `Settings(_env_file=None)` (or chdir to a temp dir) so a developer's real `.env` never leaks into a test. The config tests also clear the five variables with an autouse fixture. The key is only ever read with `.get_secret_value()`, at the point of the upstream call.

## [2026-12-14 22:00] TASK-012: ChunkSpec, AudioStore and DiskStore
- What changed, in `app/store.py`:
  - `ChunkSpec`: frozen. It holds the five sound inputs, `upstream_normalization`, and `previous_text`/`next_text`. Its `key` property is `chunk_key` of the sound inputs only.
  - The async `AudioStore` protocol: `put_spec`, `get_spec`, `audio_size`, `read_audio(start, end)` and `write_audio(key, pieces)`.
  - `DiskStore` keeps `specs/<key>.json` and `audio/<key>.mp3` under `STORE_DIR`.
  - Audio is written to a uniquely named `.part` file and renamed into place only after the last piece. A failed stream deletes the `.part` file. Spec files are written atomically too. All file work runs in a worker thread, so the event loop never blocks.
  - Keys that aren't 16 lowercase hex characters are refused with `ValueError`.
- Files modified: `backend/app/store.py`, `backend/tests/test_store.py`, `mutations/TASK-012.json`, `mutations/TASK-010.json` (re-anchored), `mutations/README.md`.
- Mutation results: 6 of 6 killed. Audio written straight to its final path, no cleanup after a failure, the key guard removed, a range read one byte long, neighbour text leaking into the key, and missing audio reported as size 0.
- Notes for next developer:
  - Route handlers should turn the store's `ValueError` for a bad key into a 404, not a 500.
  - `read_audio` reads `[start, end)`, so an HTTP `Range: bytes=a-b` (inclusive) maps to `read_audio(key, a, b + 1)`.
  - `upstream_normalization` lives on the spec but isn't part of the key: it's implied by `prep_version`.
  - The chunk service (TASK-018) can feed `write_audio` from an `asyncio.Queue`-backed async generator while it streams the same pieces to the client.

## [2026-12-14 22:45] TASK-013: ElevenLabs client protocol, errors and the fake
- What changed, in `app/eleven.py`:
  - Typed errors: `ElevenLabsError`, with subclasses `InvalidKey`, `OutOfCredits`, `RateLimited` and `UpstreamError`.
  - A `Subscription` model: `valid`, `remaining_credits`, `resets_at`.
  - The `ElevenLabsClient` protocol: `stream_speech(spec, key)` is an async iterator of MP3 bytes; `subscription(key)`.
  - `FakeElevenLabs`: streams the bundled MP3 in pieces. Knobs: `delay`, `fail_after` (0 = before the first byte), `error`, and `invalid_keys`. `calls` counts generations; rejected keys don't count.
- Asset: `app/assets/fake-speech.mp3` (16,718 bytes, 1.04 s, a quiet 440 Hz tone, mp3 44.1 kHz mono 128 kbps, no ID3 tag). Regenerate with:
  `ffmpeg -f lavfi -i "sine=frequency=440:duration=1" -af "volume=0.2" -ar 44100 -ac 1 -c:a libmp3lame -b:a 128k -map_metadata -1 -id3v2_version 0 -write_xing 0 -y app/assets/fake-speech.mp3`
- Files modified: `backend/app/eleven.py` (new), `backend/app/assets/fake-speech.mp3` (new), `backend/tests/test_eleven.py` (new), `mutations/TASK-013.json`, `mutations/README.md`.
- Mutation results: 6 of 6 killed. Generations not counted, the failure point ignored, invalid keys accepted (stream, and separately subscription), audio sent as a single piece, and a rejected key counted.
- Notes for next developer:
  - The Dockerfile (hosting feature) must copy `app/assets/`.
  - TASK-019's concurrency test needs the fake to record peak concurrent streams. Add a counter then, not now.
  - A local dev server should use a small `delay` (e.g. 0.05 s) so the app sees audio arrive progressively, like the real API.

## [2026-12-14 23:45] TASK-014: the real ElevenLabs client
- What changed: `HttpElevenLabs` in `app/eleven.py`.
  - Speech: `POST /v1/text-to-speech/{voice_id}/stream?output_format=mp3_44100_128` with an `xi-api-key` header. The body has `text`, `model_id`, `voice_settings`, `apply_text_normalization` ("on" for the api variant, "off" for rules), and `previous_text`/`next_text`, each omitted when absent.
  - Audio is yielded piece by piece as it arrives.
  - Subscription: `GET /v1/user/subscription`. Remaining credits are `character_limit - character_count`, and the reset date comes from `next_character_count_reset_unix`.
- Error mapping, checked against the current docs (https://elevenlabs.io/docs/eleven-api/resources/errors):
  - 401 or 403 → `InvalidKey`; 402 → `OutOfCredits`; 429 → `RateLimited`; anything else, or a network failure, → `UpstreamError`.
  - The `code` field is read first; the `status` field, which the docs call legacy, is a fallback. As a precaution (not in the current docs; based on older responses I remember and a help-center article titled "400 or 401"), `quota_exceeded` also means out of credits and `missing_permissions` also means a restricted key. TASK-025's real call will show what a real invalid key returns.
  - On `/subscription`, a restricted key (`insufficient_permissions` or `missing_permissions`) counts as valid with unknown credits.
  - Error messages carry the status and the code, never the key.
  - **The PRD had assumed quota was a 401 and didn't mention 403.**
- Files modified: `backend/app/eleven.py`, `backend/tests/test_eleven_http.py` (new), `mutations/TASK-014.json`, `mutations/TASK-013.json` (re-anchored), `mutations/README.md`.
- Mutation results: 11 of 11 killed.
  - The request: `previous_text` dropped, normalization inverted, the wrong output format, the wrong key header, an absent neighbour sent as null.
  - The mapping: 402 (survived until a 402-without-code case was added), the `quota_exceeded` precaution, and 429.
  - Restricted keys, network errors not wrapped, and remaining credits miscomputed.
- Notes for next developer:
  - Nothing has called the real API yet; that's TASK-025, with a real key and a short text.
  - The app factory (TASK-015) owns the `HttpElevenLabs` instance and must `await aclose()` on shutdown, through the lifespan.
  - The read timeout is 60 s between pieces, deliberately generous for long chunks. Connect is 5 s.

## [2026-12-15 09:30] REVIEW-002 and FIX-004: non-object error bodies
- REVIEW-002 verdict: PASS-WITH-FIXES. 0 P0, 0 P1, 2 P2, 2 P3; every applicable hard rule holds. The report is `review-report-store-client.md`. At the maintainer's request, each fix is its own item and its own commit: FIX-004, FIX-005 and FIX-006.
- FIX-004 (the reviewer's P2, fixed by the reviewer): `_error_code` assumed the error body was a JSON object, so a proxy's `["bad gateway"]` or `null` raised `AttributeError` instead of an `ElevenLabsError`. It now reads `detail` only from an object. There's a new test case, `502-non-object-body`, and a mutation spec: 1 of 1 killed.
- Files modified: `backend/app/eleven.py`, `backend/tests/test_eleven_http.py`, `mutations/FIX-004.json`, `mutations/README.md`.

## [2026-12-15 10:00] FIX-005: a voice id can no longer change the request path
- Root cause: `voice_id` went into `/v1/text-to-speech/{voice_id}/stream` unescaped, and httpx resolves dot segments. So `../../user` sent the request, with the user's key, to `https://api.elevenlabs.io/user/stream`.
- Why not quoting: `quote(voice_id, safe="")` handles `/`, but leaves `..` as it is (dots are safe URL characters), and `/v1/text-to-speech/../stream` still resolves to `/v1/stream`. Checked before choosing the fix.
- What changed: `HttpElevenLabs.stream_speech` accepts only letters and digits as a voice id (`_VOICE_ID.fullmatch`) and raises `ValueError` otherwise, before any request is made.
- Files modified: `backend/app/eleven.py`, `backend/tests/test_eleven_http.py`, `mutations/FIX-005.json`, three re-anchored specs, `mutations/README.md`.
- Notes for next developer: cycle 3's `POST /v1/documents` must also reject voice ids outside the shortlist (422), so a client never reaches this check. This check is the last line of defence, not the first.

## [2026-12-15 10:40] FIX-006: one key for one chunk, whatever the number type
- Root cause: `ChunkSpec` validates `voice_settings` as `dict[str, float | bool]`, so `stability: 1` is stored as `1.0`. `chunk_key` hashed the raw values, and JSON writes `1` and `1.0` differently, so `spec.key` and `chunk_key(...)` disagreed for integer settings. If cycle 3 built manifest hashes one way and looked up specs the other way, every chunk would 404.
- What changed: `chunk_key` normalises non-bool numbers to `float` before hashing, matching `ChunkSpec`, so the two paths agree by construction. This is the root fix, rather than the reviewer's "always hash through `ChunkSpec.key`". Booleans stay booleans. The pinned key `0894611e30a46317` is unchanged, because its settings were already floats.
- Also: the `DiskStore` docstring no longer says file work "never" blocks; the cleanup after a failed write runs inline.
- Files modified: `backend/app/store.py`, `backend/tests/test_store.py`, `mutations/FIX-006.json`, `mutations/TASK-010.json` (re-anchored), `mutations/README.md`.
- Mutation results: 2 of 2 killed (numbers not normalised; booleans turned into numbers).

## [2026-12-15 11:30] TASK-015: app factory, /healthz and /v1/voices
- What changed:
  - New branch `backend-core/api`, created from `main` after PR 2 was merged.
  - `create_app(settings, store, eleven)` builds the FastAPI app. Each collaborator is optional: when it is left out, the factory builds it from the settings (`DiskStore(settings.store_dir)`, then `FakeElevenLabs` or `HttpElevenLabs` depending on `elevenlabs_fake`). The three are kept on `app.state` for the routes. A lifespan calls `eleven.aclose()` on shutdown.
  - `app.main:app` is the module-level instance that uvicorn serves.
  - `GET /healthz` returns `{"status": "ok"}`.
  - `GET /v1/voices` returns the static shortlist in `app/voices.py`: Brian, Eric, Daniel and George, with the ids from the portfolio `voices.md`.
  - `aclose()` was added to the `ElevenLabsClient` protocol. `FakeElevenLabs` got an `aclose()` that sets a `closed` flag, so a test can prove the shutdown hook ran.
  - `tests/conftest.py` adds the shared fixtures for every API test: `fake`, `api` (a `DiskStore` on `tmp_path`) and `client` (an httpx `AsyncClient` over `ASGITransport`).
- Files modified: `backend/app/main.py` (new), `backend/app/voices.py` (new), `backend/app/eleven.py`, `backend/tests/conftest.py` (new), `backend/tests/test_api_basics.py` (new), `mutations/TASK-015.json` (new), and four specs re-anchored with `--update` because `eleven.py` grew (FIX-004, FIX-005, TASK-013, TASK-014, all still fully killed).
- Mutation results: 8 of 8 killed. The mutations were: settings ignored when picking the client, an injected client replaced by the default, the store in the wrong folder, the client not closed on shutdown, a different health body, a missing voice, a wrong voice id, and an empty description.
- Checked by hand: `uv run uvicorn app.main:app` serves both routes (200, voice JSON).
- Notes for next developer:
  - `ASGITransport` doesn't run the lifespan. Tests that need shutdown use `api.router.lifespan_context(api)`.
  - Routes read their collaborators from `request.app.state`, which `create_app` sets.
  - TASK-016 validates `voice_id` against `VOICES`, giving 422 for any other id.

## [2026-12-15 13:00] TASK-016: POST /v1/documents returns the manifest
- What changed:
  - `app/documents.py`: `DocumentRequest` (`text`, `voice_id`; `voice_id` must be on the shortlist, otherwise 422), `Manifest` and `ManifestChunk`, and `build_manifest(request, store)`. It runs `prepare_document` in a worker thread, builds one `ChunkSpec` per chunk (with its neighbours and the variant's `upstream_normalization`), stores every spec, checks which chunks already have audio, and estimates credits from the uncached chunks' spoken characters.
  - `app/voices.py`: `MODEL_ID = eleven_multilingual_v2` and `VOICE_SETTINGS` (stability 0.5, similarity_boost 0.75, style 0.0, use_speaker_boost true), the same values the portfolio pipeline used. Speed is deliberately left out, because the phone applies it.
  - `app/keys.py`: `caller_key` returns the `X-ElevenLabs-Key` header, or the local `ELEVENLABS_KEY` fallback when there's no header, or None. A header that is present but malformed gives 401 and is never swapped for the fallback. `required_key` turns None into a 401.
  - The key check is a shape check only: `[A-Za-z0-9_-]{16,128}`, which covers today's `sk_` + 48 hex keys and older 32-hex keys. No upstream call is made.
  - Route: `EmptyDocument` maps to 400 and `DocumentTooLong` to 413 (the message says "10,000").
  - The test client now uses `raise_app_exceptions=False`, so an unhandled error shows up as a 500, as a real client would see it, and RED fails on an assertion.
- Decisions made while building (the maintainer can overrule any of them):
  - The variant is always `rules`. The request has no variant or install id field yet; TASK-026 adds `install_id`.
  - Credits are counted on the spoken text, which is what ElevenLabs is sent. Whether neighbour text is billed too is still open until TASK-025.
  - The 422 for an unknown voice uses FastAPI's standard validation body, with the message "unknown voice; pick one from GET /v1/voices".
- Files modified: `backend/app/documents.py` (new), `backend/app/keys.py` (new), `backend/app/voices.py`, `backend/app/main.py`, `backend/tests/conftest.py`, `backend/tests/test_api_documents.py` (new), `mutations/TASK-016.json` (new), `mutations/TASK-015.json` (re-anchored), `mutations/README.md`.
- Tests: 15 new, 183 in total.
  - Three cases passed against the stub: "spends nothing", "same hashes" and "fallback key". Each has a mutation that kills it.
  - The cached-chunk test passed on its first run, because GREEN already handled it. The kanban's planned mutation (counting cached chunks in the estimate) kills it.
- Mutation results: 18 of 18 killed, after one fix. "chars counted on the pasted text" survived at first, because every test text was plain prose. A Markdown and number case was added (`**Uptime** rose to 99.9% in 2024.`).
- Checked by hand: under uvicorn, a POST returned the manifest and a POST without a key returned 401.
- Notes for next developer:
  - TASK-017 serves chunks. `caller_key` (an optional key) is the dependency for hits; misses need a key, so they use `required_key` or check for None.
  - `request.app.state.settings` holds the settings, and `caller_key` reads it.

## [2026-12-15 14:30] TASK-017: GET /v1/chunks/{hash}.mp3 for hits, unknown hashes and keyless misses
- What changed:
  - `app/chunks.py`: `ChunkService(store, eleven).serve(hash, api_key, range_header)` returns a `ChunkAudio` (status, headers and an async byte iterator). Otherwise it raises `ChunkNotFound`, `KeyRequired` or `RangeNotSatisfiable`, and the route maps those to 404, 401 and 416. The 416 carries `Content-Range: bytes */<size>`.
  - Order of checks: a malformed hash (not 16 lowercase hex) is a 404 before the store sees it, because the store's own check would otherwise raise a 500. Audio present means a hit. Then: no spec gives 404, and no key gives 401.
  - A miss with a key raises `NotImplementedError` (a 500) until TASK-018.
  - Hit headers: `Content-Length`, `Accept-Ranges: bytes`, `X-Readout-Cache: hit`, `X-Readout-Credits: 0`, and `Content-Range` on a 206. A hit needs no key, but a malformed key header is still a 401, through `caller_key`.
  - `requested_span(range_header, size)` follows RFC 9110 for a single range. It handles `a-b`, `a-` and `-n`. The end is clamped to the audio, and a suffix longer than the audio means the whole audio. Malformed headers, inverted ranges (`30-20`) and multi-range headers are ignored, so the reply is a 200 with everything. A start past the end, or `-0`, gives 416.
- Files modified: `backend/app/chunks.py` (new), `backend/app/main.py`, `backend/tests/test_api_chunks.py` (new), `mutations/TASK-017.json` (new), `mutations/README.md`, and TASK-015 and TASK-016 specs re-anchored.
- Tests: 18 new, 201 in total. The `..%2F..%2Fsecret` hash case passed against the stub, because the router already refuses it (404). It's kept as a guard.
- Mutation results: 18 of 18 killed, after one fix. "Suffix not clamped" survived until a `bytes=-99999999` case was added.
- Checked by hand under uvicorn:
  - A keyless miss gives 401.
  - After the audio was copied in, it's a hit: 200 with the same bytes and the hit and credits headers.
  - `Range: bytes=0-99` gives 206 with `bytes 0-99/16718`.
  - An unknown hash gives 404.
- Notes for next developer:
  - TASK-018 replaces the `NotImplementedError` in `ChunkService.serve` with the miss path. The miss headers are `X-Readout-Cache: miss` and `X-Readout-Credits: <len(spec.spoken_text)>`, with no `Content-Length` and no `Range`.
  - A hit reads the requested span in a single `read_audio` call. Chunks are at most about 1 MB, so that's fine for disk; R2 may want streaming reads later.

## [2026-12-15 15:45] TASK-018: a miss streams fresh audio and caches it only when complete
- What changed:
  - `ChunkService._miss` opens `eleven.stream_speech(spec, api_key)` with the stored spec, so the neighbours and `upstream_normalization` come from it, and with the caller's key (or the local fallback).
  - It waits for the first piece before returning a response. An `InvalidKey`, `OutOfCredits`, `RateLimited` or other `ElevenLabsError` raised before then becomes a JSON 401, 402, 429 or 502. An empty stream counts as `UpstreamError`, so 502.
  - The route maps errors by `isinstance`, with fixed messages. Nothing ElevenLabs sends back is passed on, so a key can never leak through an error.
  - `_tee` yields each piece to the caller and keeps it in a list. Only after the upstream stream has ended does it call `store.write_audio` with the full list.
  - A failure mid-stream propagates out of the body iterator, so the client's response is cut short and nothing is stored. The next GET is a miss again.
  - Miss headers: `X-Readout-Cache: miss` and `X-Readout-Credits: <len(spoken_text)>`. The response is chunked, with no `Content-Length` and no `Range` support.
  - `FakeElevenLabs` now records `requests` (each generation's spec and key).
- Decision while building: the audio is buffered in memory instead of going to `write_audio` through a queue, which the TASK-012 notes had suggested. That's what the PRD describes, and it's simpler to read. Memory stays bounded: a chunk is at most 800 characters (about 1 MB of MP3), and TASK-019 caps concurrent generations at 2.
- Files modified: `backend/app/chunks.py`, `backend/app/main.py`, `backend/app/eleven.py`, `backend/tests/test_api_misses.py` (new), `mutations/TASK-018.json` (new), `mutations/README.md`, and seven specs re-anchored (TASK-013, 014, 015, 016, 017, FIX-004, FIX-005), all still fully killed.
- Tests: 11 new, 212 in total. The mid-stream test passed against the first GREEN, because buffering then storing was written in one step. The planned "store before the stream completes" mutation kills it.
- Mutation results: 13 of 13 killed. The first run reported "empty stream accepted" as surviving. That was a spec error: `if not first:` also occurs in `requested_span`, and the generated spec pointed at that line. Once re-pointed at `_miss`, the mutation is killed.
- Checked by hand under uvicorn with the fake: the first GET is a chunked miss (credits 12, the same bytes as the asset), and the second is a hit with `Content-Length: 16718`.
- Notes for next developer:
  - TASK-019 (dedupe plus a semaphore of 2) and TASK-020 (finish after a disconnect) will move generation out of the response's body iterator into a task the service owns, which late joiners can read from the start. `_tee` is the piece that changes.
  - Today a client disconnecting mid-miss cancels the generation, and nothing is cached. TASK-020 fixes that.

## [2026-12-15 17:15] TASK-019: concurrent misses share one generation; at most 2 upstream streams
- What changed, in `app/chunks.py`:
  - A miss now starts a `_Generation`: an object holding the pieces so far, plus `done` and `error`, with an `asyncio.Event` that is replaced on every change.
  - `_Generation.read()` yields every piece from the first one and then waits for more. Readers that join late get the same bytes.
  - `ChunkService._start` registers the generation in `_in_flight[hash]` and runs `_generate` as a background task that the service holds in `_tasks`.
  - `_generate`, under `asyncio.Semaphore(MAX_UPSTREAM = 2)`:
    - It streams from ElevenLabs into the generation. An empty stream becomes `UpstreamError`.
    - It writes the full audio to the store, then marks the generation done.
    - Any exception is recorded on the generation. A cancellation is recorded as `UpstreamError`, then re-raised.
    - It always removes the generation from `_in_flight`.
  - `serve` checks `_in_flight` once, after the store reads and the key check, with no await before `_start`. Two requests for the same chunk therefore can't both start a generation.
    - A request that joins gets `X-Readout-Credits: 0`, since it spends nothing new; the one that started the generation reports the chunk's chars.
    - A joiner still needs a key, like any miss.
  - `_listen` waits for the generation's first piece, so pre-stream failures still become JSON errors, then streams the rest.
- `FakeElevenLabs` gained `active` and `peak`, which count concurrent streams. They're tested directly in `test_eleven.py`.
- Checked against the docs: the free plan runs 2 concurrent `eleven_multilingual_v2` requests (4 for Flash and Turbo) and queues the rest (ElevenLabs help center, "How many Text to Speech requests can I make"). The code comment says so, and that the cap is global across all callers' keys.
- Simplified before finishing: a first `_in_flight` lookup before the store reads was redundant, because the later lookup dedupes anyway. Removing it left one lookup. The remaining gap: a generation that starts and finishes entirely during another request's spec read would be generated twice. That takes seconds against milliseconds, so it's accepted.
- Side effect, ahead of TASK-020: generation no longer runs inside the response body, so a client disconnecting no longer cancels it. TASK-020 adds the test that proves it.
- Files modified: `backend/app/chunks.py`, `backend/app/eleven.py`, `backend/tests/test_api_concurrency.py` (new), `backend/tests/test_eleven.py`, `mutations/TASK-019.json` (new), `mutations/TASK-018.json` (rewritten for the new code), `mutations/README.md`, and seven specs re-anchored.
- Tests: 5 new, 217 in total.
  - The slot-release test passed before the semaphore existed. The "slot never released" mutation catches it: with the slot test alone, it fails with a TimeoutError.
  - The late-join test exists because "late joiner skips earlier pieces" survived the first run: in the dedupe test, both requests joined before any piece arrived. It's timing-based (a join at 20 ms into an 85 ms stream) and asserts `miss` with 0 credits, so if it ever ran too late it would fail loudly rather than pass silently. It passed 5 runs out of 5.
- Mutation results:
  - TASK-019: 8 killed and 2 HUNG, which counts as caught (see the mutations README).
  - TASK-018, rewritten: 12 of 12 killed.
  - Re-anchored specs: all still killed.
- Checked by hand under uvicorn: two simultaneous curls for one uncached chunk. One reported 12 credits and the other 0, both got the same bytes, the next GET was a hit, and the log had no errors.
- Notes for next developer:
  - Shutdown doesn't cancel running generations. The lifespan only closes the ElevenLabs client, so any running generation fails on the closed client. Acceptable for now; REVIEW-003 may want `ChunkService.aclose()`.

## [2026-12-15 18:00] TASK-020: generation finishes and is cached after a client disconnects
- What changed: one test, `tests/test_api_disconnect.py`. No production code changed, because TASK-019 already moved generation into a task the service owns (`_start` and `_generate`, held in `ChunkService._tasks`). The response only reads from it.
- The test drives the app over raw ASGI:
  - It sends the request, waits for the first body piece, then answers `receive()` with `http.disconnect`. That's needed because httpx's `ASGITransport` reads whole responses before returning, so it can't leave halfway.
  - It asserts that the client received part of the audio but not all of it.
  - It polls the store until the audio appears, then checks that a plain GET is a hit with the full asset, and that `fake.calls == 1`.
- Passed on its first run, as expected after TASK-019. It ran 3 times out of 3.
- Mutation results: 1 of 1 killed. The mutation is the kanban's planned "tie generation to the response lifetime", written as a three-edit mutation: the generation keeps its task, and the response body is wrapped in a generator whose `finally` cancels that task. A second mutation (cancelling every task at once) was tried and dropped, because it proved nothing specific.
- Not checked by hand: with the default fake, generation finishes faster than curl could hang up, so a live run wouldn't exercise the disconnect.
- Files modified: `backend/tests/test_api_disconnect.py` (new), `mutations/TASK-020.json` (new), `mutations/README.md`.
- Notes for next developer: next is REVIEW-003. Points to raise with the reviewer:
  - shutdown doesn't cancel running generations;
  - the rare double generation when a whole generation finishes during another request's spec read;
  - a joiner still needs a key.

## [2026-12-15 19:30] REVIEW-003 findings and FIX-007: join a finishing generation instead of paying again
- REVIEW-003 verdict: PASS-WITH-FIXES. 0 P0, 1 P1, 1 P2, 4 P3. The report is `review-report-api.md`. CI passed on draft PR 3 before the review.
- The maintainer's decisions on the open findings:
  - P2 (shutdown cuts off generations already paid for): fix now, as FIX-009.
  - P3 (duplicated test setup): REFACTOR-001.
  - P3 (a joiner inherits the starter's 401 or 402): accept it and document it in `serve`'s docstring, which is part of FIX-007.
  - P3 (Cloud Run request-based CPU throttles generation after a client disconnects): a note for the hosting feature's `docs/deploy.md`.
  - Each fix is its own item and commit: FIX-007, FIX-008, FIX-009, REFACTOR-001.
- FIX-007 (the reviewer's P1, fixed by the reviewer and verified by me):
  - Root cause: my TASK-019 note understated known gap 2. A second payment doesn't need a generation to start and finish during another request's store reads; it only needs it to *finish* then. `audio_size` runs before the store write, then the generation leaves `_in_flight` during `get_spec`, and the late lookup finds nothing. With R2's roughly 100 ms reads, a request arriving near the end of a generation pays again.
  - Fix: `serve` also looks up `_in_flight` before any await. A request with a key joins at 0 credits; a keyless one falls through to the store, and so to 401 or a hit. The late lookup stays, for generations that start during the reads.
  - Test: `test_request_arriving_as_a_generation_finishes_does_not_pay_again`, with a `SpecReadOutlastsGeneration` store driven by events. I confirmed it fails without the fix (`'311' == '0'`). It passed 5 runs out of 5 with the fix.
  - Mutation spec: 1 of 1 killed. TASK-017 to TASK-020 were re-anchored. TASK-019's "in-flight lookup removed" had drifted onto the new early lookup, because both lines read the same; it was re-pointed at the late one and is killed by the dedupe test.
- Files modified: `backend/app/chunks.py`, `backend/tests/test_api_concurrency.py`, `mutations/FIX-007.json` (new), and the TASK-017 to TASK-020 specs, `mutations/README.md`, `kanban.json` (FIX-007 to FIX-009 and REFACTOR-001 added; priorities from REVIEW-003 on shifted by 4).
- For the hosting feature: on Cloud Run, use instance-based CPU allocation (CPU always allocated), or accept that generation continuing after a client disconnects is throttled. Put this in `docs/deploy.md`.

## [2026-12-15 19:50] FIX-008: overlong Range positions are ignored, not a 500
- Root cause: `_BYTE_RANGE` accepted any number of digits. Python's `int()` refuses strings over 4300 digits (`ValueError`), so `Range: bytes=<5000 digits>-` gave a 500.
- Fix (the reviewer's, verified by me): both positions are capped at 18 digits. A longer header no longer matches, so it's ignored per RFC 9110, and the reply is 200 with the whole audio.
- Test: a 5000-digit case in `test_range_that_cannot_be_read_serves_the_whole_audio`. Re-applied separately from FIX-007, it failed first (`500 == 200`), then passed with the fix. 220 tests pass.
- Mutation spec `FIX-008.json`: 1 of 1 killed. FIX-007 and TASK-017 to TASK-020 were re-anchored and are all still killed. TASK-019's lookup mutation stays on the late lookup.
- Files modified: `backend/app/chunks.py`, `backend/tests/test_api_chunks.py`, `mutations/FIX-008.json` (new), re-anchored specs, `mutations/README.md`.

## [2026-12-15 20:30] FIX-009: running generations finish before shutdown
- Root cause (REVIEW-003, P2): the lifespan closed the ElevenLabs client while generations could still be streaming, for example one left running by a disconnected client. They failed and weren't cached, although ElevenLabs had already charged for them.
- What changed:
  - `ChunkService.aclose(grace_seconds=SHUTDOWN_GRACE_SECONDS)` waits for the service's generation tasks with `asyncio.wait`. It cancels any still running after the grace period and gathers them.
  - `SHUTDOWN_GRACE_SECONDS = 8.0`, because Cloud Run allows 10 s between SIGTERM and SIGKILL.
  - The lifespan calls `chunks.aclose()` before `eleven.aclose()`. `create_app` now builds the `ChunkService` before the lifespan and exposes it as `app.state.chunks`.
  - The parameter is `grace_seconds`, not `timeout`. ruff's ASYNC109 flags async functions that take a `timeout`, and this value is a grace period that cancels whatever is left rather than raising.
  - `FakeElevenLabs` now raises `UpstreamError("client closed")` when it is asked for a piece after `aclose`, like a closed httpx client. That makes the shutdown order observable in tests.
- Tests, in `tests/test_api_shutdown.py`:
  - A generation still streaming when the lifespan ends is stored, and the client is closed afterwards.
  - With a 50 ms grace period, a slow generation is cancelled: nothing is stored, `fake.active` drops to 0, and `aclose` returns in under a second.
  - RED failed on assertions, after the first test was changed to check `audio_size` before reading.
- Mutation spec `FIX-009.json`: 4 of 4 killed. The mutations: no wait, no cancel, the service not closed, and the client closed before the service. Twelve older specs were re-anchored and are all still killed. TASK-019's lookup mutation stays on the late lookup.
- Files modified: `backend/app/chunks.py`, `backend/app/main.py`, `backend/app/eleven.py`, `backend/tests/test_api_shutdown.py` (new), `mutations/FIX-009.json` (new), re-anchored specs, `mutations/README.md`.

## [2026-12-15 21:10] REFACTOR-001: one app-and-client factory for the API tests
- What changed:
  - `tests/conftest.py` has a `build_app` fixture. It returns a `build(eleven=None, store=None, **settings)` function that gives back `(api, client)`, and it closes every client it built when the test ends, through an `AsyncExitStack`.
  - The `api` and `client` fixtures are now built from it.
  - `slow_app`, `failing_client`, `local_client` and three inline copies are gone, along with their `async with client:` blocks.
  - `test_api_basics.py` still calls `create_app` directly on purpose, because it tests the factory's own defaults.
- A side benefit: the factory defaults `elevenlabs_key=None` and `elevenlabs_fake=True`. Several of the old copies built `Settings(store_dir=...)` only, so a developer's `backend/.env` with `ELEVENLABS_KEY` would have leaked into them, and the 401 tests could have passed or failed depending on the machine.
- Tests import the `BuildApp` type from `conftest`. ruff's isort sorts it among the third-party imports; that's left as it is.
- Checks: 222 passed, ruff clean. Every API mutation spec (TASK-015 to TASK-020, FIX-007 to FIX-009) has the same results as before the refactor.
- Files modified: `backend/tests/conftest.py`, `test_api_concurrency.py`, `test_api_misses.py`, `test_api_documents.py`, `test_api_disconnect.py`, `test_api_shutdown.py`. 128 lines added, 143 removed.

## [2026-12-16 10:00] TASK-021: GET /v1/me checks the key and reports credits
- What changed:
  - New branch `backend-core/hardening`, created from `main` after PR 3 was merged (`dd38bf8`).
  - `GET /v1/me` needs a key (`required_key`: the header, or the local fallback). It returns `eleven.subscription(key)` as `{valid, remaining_credits, resets_at}`.
  - A restricted key (the client maps `insufficient_permissions` to it) comes back as `valid: true` with credits and reset date set to `null`.
  - ElevenLabs errors map as for chunks: 401, 402, 429, else 502.
  - The mapping is now one helper in `main.py`, `_upstream_error(error) -> HTTPException`, used by the chunk route and `/me`.
  - The fallback message is now "ElevenLabs couldn't complete the request; try again." It used to say "generate this chunk", which no longer fits `/me`.
  - `FakeElevenLabs` gained `restricted_keys`, mirroring what `HttpElevenLabs` returns for a restricted key.
- Tests: `tests/test_api_me.py`, 4 cases (valid key, rejected key with no key leaking into the error, restricted key, missing header). All 4 failed on assertions against the stub. 226 in total.
- Mutation results: TASK-021 4 of 4 killed. TASK-018's "upstream message passed on" anchor moved into the helper and was re-pointed. Every other spec was re-anchored and is still fully killed.
- Checked by hand under uvicorn: with a key, `/v1/me` returns the fake's 10,000 credits; without one, 401.
- Notes for next developer: TASK-022's rate limits apply to `POST /v1/documents` (per IP) and to misses (per key hash). `/me` is not rate-limited by the plan; the reviewer may want it.

## [2026-12-16 11:30] TASK-022: in-memory rate limits on documents (per IP) and misses (per key)
- What changed:
  - `app/limits.py`: `SlidingWindow(limit, window=60, clock=time.monotonic)`. `take(name)` returns None when the request is allowed and counts it; otherwise it returns the seconds until the oldest request leaves the window, and the refused request isn't counted.
  - Once there are more than 10,000 names, names with nothing in the window are swept, so one-off IPs can't grow memory without bound.
  - Documents: the `documents_budget` dependency depends on `required_key`, so a keyless request gets its 401 without using up anyone's budget. It then calls `take(request.client.host)` with `DOCUMENTS_PER_MINUTE` (default 20).
  - Misses: `ChunkService(store, eleven, misses)` calls `take(sha256(key)[:16])` only just before `_start`, with `MISSES_PER_MINUTE` (default 30). Hits and requests joining a running generation are never limited, and the limiter never holds a raw key.
  - A refusal is a 429 with "Too many requests; try again shortly." and `Retry-After` (the wait rounded up). It comes from `_too_many` in `main.py`.
- Tests:
  - `tests/test_limits.py` (5, with a fake clock): the limit and the wait; the window sliding; refused requests not counted (refusals spaced 10 s apart, so a version that counted them would fail); separate names; and the sweep, which looks inside the limiter because memory is its only observable effect.
  - `tests/test_api_limits.py` (5): the per-IP document limit, which a second key doesn't reset; `Retry-After`; the per-key miss limit; separate key budgets; unlimited hits.
  - Three passed against the stub (refused not counted, separate key budgets, unlimited hits). A mutation kills each one.
- Mutation results: TASK-022 11 of 11 killed, including the planned "not keyed by key" mutation and a "hits limited too" mutation.
- Re-anchoring after this change:
  - TASK-016's "key not required" had to be retargeted at `documents_budget`'s `required_key`.
  - TASK-021's "/me error mapping" and TASK-019's late lookup had drifted onto duplicate lines and were re-pointed.
  - The mutations README now warns about duplicate lines.
  - All specs are killed.
- Checked by hand under uvicorn with `DOCUMENTS_PER_MINUTE=1`: the first POST gave 200; the second gave 429 with `Retry-After: 60`.
- For the hosting feature: behind Cloud Run's proxy, `request.client.host` is the proxy, so every user would share one budget. **Corrected in REVIEW-004:** do *not* use `--forwarded-allow-ips='*'`. In uvicorn 0.56 that takes the leftmost `X-Forwarded-For` entry, which the client writes, so the per-IP limit could be dodged. Trust only the front end's peer address range, so uvicorn reads from the right; see the REVIEW-004 hand-off entry below.

## [2026-12-16 13:00] TASK-023: log time to first byte per generation; no raw key in any log
- What changed:
  - `app/keys.py`: `key_fingerprint(key)` is the first 8 hex characters of the key's sha256. The miss limiter now uses it too, replacing TASK-022's inline 16-character hash.
  - `app/chunks.py`, logger `readout.chunks`, three lines:
    - At the first piece: `first byte chunk=<hash> key=<fp> queued_ms=<wait for an upstream slot> ttfb_ms=<ElevenLabs' own time to first byte>`.
    - After the store write: `stored chunk=<hash> bytes=<n> total_ms=<n>`.
    - On failure, at WARNING: `generation failed chunk=<hash> key=<fp> error=<exception type>`. The type only: error messages are written to be safe, but the log shouldn't depend on that.
  - `app/main.py`: `_log_to_stderr()`, called by `create_app`, gives the `readout` logger an INFO StreamHandler once, because uvicorn configures only its own loggers. Cloud Run collects stderr.
- Tests, in `tests/test_logging.py` (6):
  - the fingerprint's shape, stability and distinctness;
  - a miss logs first byte (chunk, fingerprint, `queued_ms`, `ttfb_ms`) and stored;
  - a failed generation logs exactly the expected line with `error=InvalidKey`;
  - `ttfb_ms` is at least 20 with a fake that waits 20 ms;
  - the handler is attached;
  - with every logger at DEBUG, across a POST, a miss that fails mid-stream, `/me`, and `/me` with a malformed header that contains the key, no record's message or args contain the raw key.
  - The raw-key test passed against the stub, as expected; the planned mutation kills it. Two tests were added after GREEN to give mutations something to fail on: ttfb at least 20, and the stderr handler.
- Mutation results: TASK-023 7 of 7 killed. TASK-022's two hash-based mutations were rewritten for `key_fingerprint`.
- Re-anchoring after this change: two mutations drifted onto duplicate lines and were re-pointed. They were TASK-021's `/me` except, again, and TASK-019's "empty stream accepted", now that `if not generation.pieces:` occurs twice. The README's duplicate-lines note lists both. All specs are killed.
- Checked by hand under uvicorn: a miss printed `INFO: readout.chunks first byte chunk=cf5bfd290323d06c key=4cfafaec queued_ms=0 ttfb_ms=0` and `stored ... bytes=16718`, and the raw key appeared 0 times in the whole log.

## [2026-12-16 14:00] TASK-024: backend README
- What changed: new `backend/README.md`, with these sections:
  - what the service does;
  - running it locally (`cp .env.example .env`, `uv sync`, `uv run uvicorn app.main:app --reload`, then curl examples for voices, a document, a miss and a hit);
  - the tests and lint, plus how to run a mutation spec;
  - switching to the real API (credits warning, `ELEVENLABS_FAKE=0`, the header or the local-only `ELEVENLABS_KEY`, never on a hosted server);
  - an API table with keys and status codes, plus the manifest, chunk and rate-limit behaviour;
  - a configuration table;
  - a draft privacy note;
  - a code map.
- Privacy wording: it follows the design doc's in-app copy. The key sentence matches what the code does: never saved or logged, only an 8-character fingerprint. The cache sentence says the 90-day expiry belongs to the hosted storage, set up with the hosting feature, and that a local server keeps its cache until the folder is deleted. The design doc's single sentence would have overclaimed for a local run.
- Checked by following every command from a fresh clone of `backend-core/hardening` (with the new README copied in):
  - `uv sync`; pytest (242 passed); ruff check and format;
  - uvicorn: `/v1/voices`, the README's POST (84 credits estimated, "Version two point one shipped in twenty twenty-four"), a miss then a hit with identical bytes, `/docs` 200, and `/v1/me`.
  - The mutation command runs from the repository root, which the README now says.
- Not in this README yet, deliberately: the architecture diagram, measured TTFA, the A/B metric and the APK install. Those belong to the top-level README in the release feature.

## [2026-12-16 15:40] TASK-025: one check against the real ElevenLabs API
- Setup:
  - The maintainer created a restricted key (Text to Speech access, User read, a 2,000-credit cap) and put it in the gitignored `backend/.env` with `ELEVENLABS_FAKE=0`. The key never appeared in chat or in a command: requests relied on the local `ELEVENLABS_KEY` fallback, and probe scripts read `.env` without printing it.
  - The server ran on a fresh `STORE_DIR` in the scratchpad.
- The text: the planned 150 characters would have merged into one chunk, because paragraphs under 200 characters merge. So it had two paragraphs: 209 and 207 spoken characters, two chunks, each with the other as its neighbour.
- Results:
  - **Streams playable MP3:** chunk 0 is 187,707 bytes and 11.73 s; chunk 1 is 211,113 bytes and 13.19 s. Both are MP3, 44.1 kHz, mono, 128 kbps (checked with ffprobe), and the maintainer could listen to them.
  - **Replays as hits:** about 2 ms each, byte-identical, `X-Readout-Credits: 0`.
  - **Time to first byte** (Readout's log): 1,961 ms for the first request, which includes the TLS connection, and 896 ms for the second. ElevenLabs' dashboard shows 1.71 s TTFB and 1.67 s latency for chunk 0.
  - **Neighbour text is not billed:** a 59-character text cost `character-cost: 24` both with no neighbours and with 200 characters of `next_text`. The estimate formula stays as it is.
  - **Credits:** 167 for the 416-character document (84 + 83; the dashboard shows 84 for chunk 0), 48 for the two probes, 215 in total.
- Finding, the rate: this account pays about 0.4 credits per character for `eleven_multilingual_v2` (24/59, 84/209, 83/207). Yet `GET /v1/models` gives the model `character_cost_multiplier` 1.0 and `cost_discount_multiplier` 1.0, and the docs and pricing page say 1 credit per character. The dashboard confirms the model. The cause isn't visible to the key; probably an account-specific discount. Conclusion: only the `character-cost` response header is reliable, which became FIX-010.
- Finding, real error bodies, checked for free:
  - A restricted key on `/v1/user/subscription` gives `401 {"detail": {"type": "authentication_error", "code": "unauthorized", "status": "missing_permissions", "message": "... missing the permission user_read ..."}}`. Readout reads `code` first, so it called this an invalid key. That became FIX-012.
  - A made-up key gives **400** `{"detail": {"type": "authentication_error", "code": "invalid_api_key", "status": "invalid_api_key", ...}}` on both subscription and speech. Readout maps by status (401 or 403), so a wrong key became a 502. That became FIX-011.
- Afterwards: the maintainer set `ELEVENLABS_FAKE=1` again. The key's Models permission was turned on to read `/v1/models`; the maintainer was advised to turn it off again.

## [2026-12-16 16:40] FIX-010: a miss reports what ElevenLabs actually charged
- Root cause (from TASK-025): `X-Readout-Credits` on a miss assumed 1 credit per spoken character. This account was charged about 0.4 per character, so the app would have shown 2.5 times the real spend. ElevenLabs reports the real charge in each speech response's `character-cost` header.
- What changed:
  - `app/eleven.py`: `stream_speech` returns a `Speech`. It's still an async iterator of MP3 pieces, so callers and tests that loop over it are unchanged, and it gains a `cost` attribute.
  - `HttpElevenLabs` sets `cost` from `character-cost` once the response has started, before the first piece. A missing or non-numeric header gives None.
  - `FakeElevenLabs(cost_per_char=1.0)` reports `ceil(characters × rate)`; `None` reports no cost.
  - `app/chunks.py`: a `_Generation` starts with `cost = len(spoken_text)`, the upper bound, and the reported cost replaces it at the first piece (`_first_piece`, which also writes the first-byte log line). `_listen(generation, starter)` builds the miss headers after the first piece: the starter reports `generation.cost`, a joiner 0.
  - `_generate` closes the `Speech` with `contextlib.aclosing`, so the upstream response is released on any exit.
  - The stored log line now includes `credits=`.
  - The manifest's `estimated_credits` is documented as an upper bound, in `documents.py` and the README. The README's miss section and real-API section now say what a miss reports, and that neighbour text isn't billed.
- Tests: 7 new (3 HTTP header cases, 2 fake cost cases, 2 API cases: the reported cost, and the fallback to characters), 249 in total. Four passed against the stub, because they expect "no cost": a missing header, a malformed header, a fake with no cost, and the fallback. A mutation kills each one.
- Mutation results: FIX-010 8 of 8 killed.
- Re-anchoring after this change:
  - Four older mutations whose code changed were rewritten: FIX-007's early lookup, TASK-018's "miss reported as free" (now targets the `credits =` line), TASK-019's "joiner charged credits", and TASK-023's stored-log anchor.
  - Every spec was re-anchored and is killed. The duplicate-line targets were checked by eye: TASK-019's lookup on 175, its joiner on 177, its empty stream on 235; TASK-021's `/me` except on 160; FIX-007's lookup on 162.
- Files modified: `backend/app/eleven.py`, `backend/app/chunks.py`, `backend/app/documents.py`, `backend/README.md`, `backend/tests/test_eleven.py`, `backend/tests/test_eleven_http.py`, `backend/tests/test_api_misses.py`, `mutations/FIX-010.json` (new), the rewritten and re-anchored specs, `mutations/README.md`, and `progress.md` (the TASK-025 entry is included in this commit).

## [2026-12-16 17:00] FIX-011: a wrong key is an invalid key, not a 502
- Root cause (from TASK-025): the live API answers a made-up key with **400** `{"detail": {"code": "invalid_api_key", "status": "invalid_api_key", ...}}`, on both speech and subscription. `_error_for` mapped `InvalidKey` from status 401 or 403 only. So a reviewer's mistyped key became `UpstreamError`, and Readout's 502 "couldn't complete the request", instead of 401 "ElevenLabs rejected the API key".
- Fix: `_error_for` also maps code `invalid_api_key` to `InvalidKey`, whatever the status. The `HttpElevenLabs` docstring now says where the live API differs from the docs.
- Tests: the real response is kept as the `REAL_INVALID_KEY` fixture in `test_eleven_http.py`. It's used in a new mapping-table row, `400-invalid-key-real`, for speech, and in a new subscription test. Both raised `UpstreamError` before the fix. 251 tests pass.
- Mutation spec `FIX-011.json`: 1 of 1 killed. The `eleven.py` specs were re-anchored and are all killed.

## [2026-12-16 17:30] FIX-012: a restricted key is recognised from either error field
- Root cause (from TASK-025): the live API answers a key without `user_read` with `401 {"detail": {"code": "unauthorized", "status": "missing_permissions", ...}}`. `_error_code` returned `code` and fell back to `status` only when `code` was missing, so it saw "unauthorized". `/v1/me` then answered 401 "rejected the API key" for a key that works for speech.
- Fix: `_error_codes(response)` returns both fields, `code` then `status`, skipping absent ones. The restricted-key check and the out-of-credits check now match either field, `invalid_api_key` (FIX-011) is looked up in both, and the error message still names the first.
- Tests: the real response is kept as the `REAL_RESTRICTED_KEY` fixture, a new case in the restricted-key test. It raised `InvalidKey` before the fix. 252 tests pass.
- Mutation spec `FIX-012.json`: 2 of 2 killed (the old "code, else status" reading; checking one field only). Two older anchors were rewritten for the new helper: TASK-014's "restricted key treated as invalid" and FIX-011's check. The client specs were re-anchored and are all killed.
- Checked live, free (no speech generated, `/v1/me` only, `ELEVENLABS_FAKE=0` for that run):
  - A made-up key now gets 401 "ElevenLabs rejected the API key" (it was 502 before FIX-011).
  - The maintainer's key returned credits (65,591, which is 65,639 minus the 48 probe credits), so its User permission was evidently on again. The restricted path couldn't be repeated live and rests on the recorded response.
  - Re-checked after the maintainer turned User read off again: `/v1/me` returned `200 {"valid": true, "remaining_credits": null, "resets_at": null}`, and the raw reply was the same 401 `unauthorized` / `missing_permissions` body. The fix is confirmed live.
- Out-of-credits check, at the maintainer's request (the key's per-period limit was set to 10 after 215 credits had been spent):
  - The raw ElevenLabs reply was `401 {"detail": {"type": "invalid_request", "code": "quota_exceeded", "status": "quota_exceeded", "message": "This request exceeds your API key (...) quota of 10. You have 0 credits remaining, while 24 credits are required ..."}}`. There was no `character-cost` header, so nothing was charged.
  - That differs from the docs, which say 402 `insufficient_credits`. It is the `quota_exceeded` precaution added in TASK-014: without it, the 401 would have been reported as a rejected key.
  - Through Readout: the chunk request answered 402 "The ElevenLabs account is out of credits." and logged `generation failed ... error=OutOfCredits`.
  - The real response is now the `REAL_KEY_QUOTA_EXCEEDED` fixture, as a `401-key-quota-real` row in the mapping table (253 tests pass). TASK-014's "quota_exceeded precaution not recognised" mutation is killed by it too.
- Summary of live error responses: all three differ from the docs. Wrong key: 400, not 401. Restricted key: 401 `unauthorized`/`missing_permissions`, not 403 `insufficient_permissions`. Key quota: 401 `quota_exceeded`, not 402 `insufficient_credits`. Each carries both `code` and `status`. Rate limits (429) weren't triggered (it would take more than 10 paid concurrent generations); they are mapped by status.

## [2026-12-16 18:10] FIX-013: the 402 message fits both causes
- Why: the live quota check showed a key can be refused for its own credit limit while the account still has credits (65,591 left). "The ElevenLabs account is out of credits." would have been wrong for that case. The maintainer chose the new wording.
- What changed: `OutOfCredits` now maps to 402 "Not enough ElevenLabs credits left for this key.", which is true for both the key's limit and the account's balance.
- Test: `test_out_of_credits_says_so_for_the_key` in `test_api_misses.py`. It was RED on the old wording. 254 tests pass.
- Mutation spec `FIX-013.json`: 1 of 1 killed (the old wording restored).

## [2026-12-16 18:40] TASK-027: docs/elevenlabs-error-responses.md
- Why: the maintainer may report the live-versus-documented error mismatches to ElevenLabs, by email or through this public repository.
- Sources checked (fetched 2026-12-16): the API reference's [Errors](https://elevenlabs.io/docs/eleven-api/resources/errors) page and the help-centre article [API - Error Code 400 or 401](https://elevenlabs.io/docs/help-center/technical/api-error-code-400-or-401). Key facts from them:
  - `invalid_api_key` is `authentication_error`, 401.
  - `insufficient_permissions` is `authorization_error`, 403.
  - `unauthorized` is documented as "Authentication is required".
  - `insufficient_credits` is `payment_required`, 402.
  - `quota_exceeded` isn't in the Errors page, only in help-centre prose without a status.
  - `missing_permissions` isn't documented at all.
  - `status` is "a legacy field that is no longer used", although the page's own example still includes it.
- Content:
  - a summary table, then one section per case: documented, sent (the recorded bodies with full request ids), why it matters, suggested fix;
  - smaller observations: the legacy `status` field, the account's 0.4 rate against `character_cost_multiplier` 1.0, the `character-cost` / `x-character-count` naming in the docs, and neighbour text not being billed;
  - curl reproduction commands with placeholders;
  - how Readout handles each case.
  - Linked from `backend/README.md`.
- What it leaves out: no key, no email address, no account details beyond the key's display name, which appears in the API's own quota message.
- Checked: reproduction command 1 run as written gave 400 `invalid_api_key`. Cases 2 and 3 need a configured restricted key and were recorded during TASK-025 and FIX-012.

## [2026-12-16 19:20] TASK-026: server-driven text-prep A/B flag
- What changed:
  - `app/experiments.py`: `assign_variant(install_id)` takes `sha256("text_prep:" + install_id)` and returns `api` when the first byte is odd, else `rules`. Salting with the experiment name keeps a future experiment's split independent of this one.
  - `GET /v1/config?install_id=…` returns `{"text_prep_variant": ...}`. It needs no key, since it costs nothing. `install_id` is required and 1 to 128 characters; otherwise 422.
  - `POST /v1/documents` takes an optional `install_id`, with the same length limits. With one, the install's variant is used; without one, `rules`. The client can't choose a variant directly, so the split stays the server's.
  - The variant was already part of `prep_version` (`rules-1` or `api-1`), so it is already in the cache key. The `api` variant's specs set `upstream_normalization`, which becomes `apply_text_normalization=on`.
  - The README API table gained `/v1/config` and `install_id`, plus a paragraph on the experiment and its metric (chunk listen-through rate, measured in the app).
- Tests, `tests/test_experiments.py` (7):
  - the assignment is stable, and splits 45–55% over 1,000 fixed install ids (deterministic, so CI can't flake);
  - `/v1/config` returns each install's variant, and needs an install id;
  - documents follow the install's variant (`prep_version`, spoken text, `upstream_normalization` on the stored spec);
  - no install id means `rules`;
  - the same plain text gets different hashes per variant.
  - Three passed against the stub, which always returned `rules`: stable, needs an id, no id means rules. A mutation kills each one.
  - The module-level lookup of an install per variant crashed collection against the stub, so it became a lazy `install_for(variant)` helper.
- Mutation results: TASK-026 8 of 8 killed, including the planned "variant left out of prep_version". Every other spec was re-anchored and is killed; TASK-021's `/me` except is still on the right duplicate line.
- Checked by hand under uvicorn: install-0, 2 and 3 got `api`, install-1 `rules`. An `api` install's document kept "Version 2.1 shipped in 2024." as written, with `prep_version` `api-1`.

## [2026-12-16 20:30] REVIEW-004 findings and FIX-014: character-cost parsed as ASCII digits only
- REVIEW-004 verdict: PASS-WITH-FIXES. 0 P0, 0 P1, 1 P2, 11 P3. The report is `review-report-hardening.md`. Every Implementation Decision in prd.md is covered. CI passed on draft PR 4 before the review.
- I verified the reviewer's claims before acting:
  - `'²'.isdigit()` is True, and `int('²')` raises.
  - uvicorn 0.56's `proxy_headers.py` (lines 176–177) returns the leftmost `X-Forwarded-For` entry when trusting `'*'`.
  - The two new limiter tests fail under the mutations they target: budget checked before the key; the limit moved above the late lookup (5 runs out of 5).
- The maintainer's plan, one item and one commit each:
  - FIX-014: the cost header;
  - FIX-015: the keyless-budget test;
  - FIX-016: the joiner test;
  - FIX-017: sweep once per window;
  - FIX-018: `documents_budget` as `async def`;
  - FIX-019: wording.
  - The hand-off notes (the corrected proxy note, `install_id` on every post) go in the review-close commit. The design doc's `install_id` is edited without a commit, because the file is gitignored.
- FIX-014 (the reviewer's fix):
  - `character-cost` must satisfy `isascii()` as well as `isdigit()`. Otherwise a header such as `"²"` (Latin-1 `\xb2`) reached `int()` and the chunk request became a 500.
  - Test: a new `b"\xb2"` case in `test_speech_carries_the_credits_elevenlabs_charged`. I confirmed it raises `ValueError` without the fix.
  - Mutation spec `FIX-014.json`: 1 of 1 killed. The reviewer had re-anchored FIX-010's three cost mutations by hand; all eight are still killed, and the client specs were re-anchored.

## [2026-12-16 20:45] FIX-015: test that keyless posts spend no document budget
- The reviewer's test (REVIEW-004), re-applied on its own: with a budget of 1, three keyless POSTs get 401, and a keyed POST still gets 200.
- It guards the order that TASK-022 chose (`documents_budget` depends on `required_key`), which had no test of its own.
- Mutation spec `FIX-015.json`: one two-edit mutation (the budget no longer depends on the key, and the route checks the key after it) is killed. Test-only change.

## [2026-12-16 21:00] FIX-016: test that joiners are never rate-limited
- The reviewer's test (REVIEW-004), re-applied on its own. With a miss budget of 1 and a slow fake, two simultaneous requests for one chunk with the same key both get 200, and ElevenLabs is called once.
- It guards TASK-022's choice to apply the miss limit only after the late in-flight lookup. TASK-022's "hits limited too" mutation covered hits but not joiners.
- Mutation spec `FIX-016.json`: one two-edit mutation (the limiter block moved above the late lookup) is killed. The test passed 3 runs out of 3; the reviewer reported 5 out of 5 failures under the mutation, and so did my own check. Test-only change.

## [2026-12-16 21:20] FIX-017: the limiter sweeps idle names at most once per window
- Root cause (REVIEW-004, P3): above 10,000 names, every allowed request ran `_sweep`, a scan of the whole map. The reviewer measured about 1.66 ms per request, against 0.8 µs normally. Made-up keys are free, so one client could create the names.
- Fix: `SlidingWindow` remembers `_last_sweep` (starting at −∞), and sweeps only when it's above the threshold and a whole window has passed since the last sweep. Memory is still bounded: an idle name lasts at most two windows.
- Test: `test_many_names_are_swept_at_most_once_per_window` wraps `_sweep` to count calls. That looks inside the limiter, as the existing sweep test does, because the sweep's only effects are memory and time. With 100 names it now sweeps once, again 60 s later, and not at 59 s. RED first: one sweep per request. 265 tests pass.
- Mutation spec `FIX-017.json`: 2 of 2 killed (sweep on every request; sweep only once ever). TASK-022's spec is still killed.

## [2026-12-16 21:35] FIX-018: documents_budget is an async dependency
- Why (REVIEW-004, P3): FastAPI runs a plain `def` dependency in a worker thread. The document limiter was then used from threads while the miss limiter ran on the event loop, so `SlidingWindow` would only be safe with a lock. The reviewer couldn't make a race happen, so this is hardening, not a fixed bug.
- Fix: `async def documents_budget`, so every limiter call runs on the event loop and needs no lock. The comment says why.
- Tests: no new test, because which thread runs the dependency isn't observable through the API. The existing limit tests (TASK-022, FIX-015) all pass, 265 in total.
- Re-anchoring: FIX-015's two-edit mutation now anchors on the signature's second line. TASK-016's "key not required" still targets line 93, and TASK-021's `/me` except is on 171. All the `main.py` specs are killed.

## [2026-12-16 21:55] FIX-019: comments and docs match the code
- Four P3 wording findings from REVIEW-004:
  - `app/eleven.py`: the comment and the `HttpElevenLabs` docstring no longer call `missing_permissions` and `quota_exceeded` "a precaution". They name what the live API sends (400 `invalid_api_key`, 401 `quota_exceeded`, 401 with `missing_permissions` in `status`) and point to `docs/elevenlabs-error-responses.md`.
  - `backend/README.md`: the code map gained `app/config.py` and `app/experiments.py`.
  - `docs/elevenlabs-error-responses.md`: the restricted-key bullet now says it means "valid, credits unknown" only on the subscription endpoint (`/v1/me`). Elsewhere the same refusal is a rejected key (401), which is what `_error_for` does.
  - `app/chunks.py`: the reviewer's reflow of the `serve` docstring, which broke mid-sentence.
- No behaviour change: 265 tests pass. All `eleven.py` and `chunks.py` specs were re-anchored and are killed, and the duplicate-line targets were checked (TASK-019 on 175, 177 and 235; FIX-007 on 162).

## [2026-12-16 22:15] REVIEW-004 closed: hand-off for the hosting and Android features
- The cycle and the feature are complete: every item is done, and the review report is in its final state (`review-report-hardening.md`).
- **Hosting (Cloud Run):**
  - **Client IP for the per-IP document limit.** Run uvicorn with `--proxy-headers`, trusting only Cloud Run's front-end peer address range. Find it by logging `request.client.host` and `X-Forwarded-For` once on the deployed service; it is often in `169.254.0.0/16`. uvicorn then reads `X-Forwarded-For` from the right, where Cloud Run appends the real client IP. `'*'` is wrong: it takes the leftmost entry, which the client controls (uvicorn 0.56, `proxy_headers.py` lines 176–187).
  - **CPU allocation** (REVIEW-003): a generation that keeps running after its client disconnects runs outside any request. Use instance-based CPU allocation (CPU always allocated), or accept that it is throttled.
  - **Shutdown:** `ChunkService.aclose` waits up to 8 s for running generations, inside Cloud Run's 10 s SIGTERM grace period.
  - **Storage:** the R2 store needs the same write-then-rename guarantee as `DiskStore` (store on completion only), streaming ranged reads for hits, and the 90-day lifecycle rule the README's privacy note promises.
  - **Never set `ELEVENLABS_KEY`** on the hosted service.
- **Android:**
  - Send `install_id` on **every** `POST /v1/documents`, including re-posts after a 404. Without it the server uses `rules`, which would split an `api` install's cache and its experiment group.
  - `X-Readout-Credits` on a miss is what ElevenLabs actually charged; the manifest's `estimated_credits` is an upper bound.
  - Error statuses: 401 for a rejected key, 402 for no credits for this key, 429 with `Retry-After`. A restricted key is valid on `/v1/me` with `remaining_credits: null`.
