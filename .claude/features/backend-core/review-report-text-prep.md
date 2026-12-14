# text-prep (backend-core cycle 1) — Review Report
2026-12-14 · Base ref `cc83b14` (merge-base with `main`, as given) · Branch `backend-core/text-prep`, 16 commits `05c14df..e1db998` plus the working tree.
Diff covered: 29 files, +2533/−94. Product code is `backend/app/textprep.py` (367 lines), 4 test files, `pyproject.toml`/`uv.lock`, `.env.example`, `.gitignore` and `.github/workflows/backend.yml`. The rest is `.claude/` tooling, which I checked only for obvious bugs. The one uncommitted change at the start was kanban bookkeeping.

## Verdict: PASS-WITH-FIXES

**Resolution (updated 2026-12-15, after the fixes landed):** every finding is closed. All of them went into one commit, `ffa2784` ("fix(textprep): address text-prep review findings"), merged with PR #1.
- #1 and #2: the reviewer's own fixes, checked and committed.
- #3: FIX-002. Timing each rule showed the URL regex had the same quadratic rescan, so it was fixed too (1.19 s → 0.005 s). Running `prepare_document` off the event loop is a TASK-016 note.
- #5: FIX-003. #6: folded into FIX-002.
- #4: deliberately not fixed (maintainer decision).
- The design doc's §8 wording was corrected; `textprep.py` stays one module, as recommended.

The sections below are the review as written on 2026-12-14.

Two P1 correctness bugs were found and fixed by the reviewer, with tests (committed in `ffa2784`). No P0. The P2/P3 items were resolved as above.

## Findings
| # | Severity | Category | Location (file:line) | Finding | Fix status |
|---|---|---|---|---|---|
| 1 | P1 | C correctness | `backend/app/textprep.py:174,192` | A digit run of 307 or more digits makes `num2words` raise `OverflowError`. This also applies to an ordinal such as `999…9th`. Text a user pastes can therefore crash `prepare_text`, `chunk_document` and `prepare_document` with an untyped error, which would become a 500 on `POST /v1/documents`. | fixed by the reviewer; committed in `ffa2784` |
| 2 | P1 | C correctness | `backend/app/textprep.py:365` | `prepare_document(text, "api")` gives an inconsistent document: the api rules and `prep_version="api-1"`, but `upstream_normalization=False`, because `variant is Variant.API` is False for a plain str. That pairing would cache audio made without normalization under the api cache key. The test `test_variant_can_be_given_as_a_string` hid this by passing `Variant("api")`, not a string. | fixed by the reviewer; committed in `ffa2784` |
| 3 | P2 | D performance | `textprep.py` `_EMAIL`, `_BOLD`/`_ITALIC`, `_URL` | Quadratic regex backtracking on adversarial input of up to 10,000 chars. `chunk_document` takes 2.4 s on `"a."*5000`, 3.3 s on `"1."*5000` and 1.2 s on `"**a "*2500`. Normal prose runs in milliseconds. This matters once `POST /v1/documents` calls it on the event loop. | fixed as FIX-002 in `ffa2784` (email **and URL** regexes; bold/italic left, bounded by the cap) |
| 4 | P3 | C | `textprep.py` `_words` | `num2words(Decimal(...))` runs at 28-digit precision. Integers over 30 digits are read with wrong trailing digits, for example `1234567890123456789012345678901` ends "…nine hundred" instead of "…nine hundred and one". | won't fix (maintainer decision, 2026-12-14) |
| 5 | P3 | C | `textprep.py` `speak_numbers` | Year ranges and signs: "from 2020-2024" becomes "from twenty twenty-two thousand and twenty-four", and "-5" becomes "-five". These are the limits of the documented year heuristic, so they're not defects. Listed in case they matter for the A/B comparison. | fixed as FIX-003 in `ffa2784` |
| 6 | P3 | G naming | `textprep.py:1-5`, `chunk_document` docstring | The module docstring describes only rules. The module now also holds chunking, variants and `prepare_document`, which its own docstring calls "the module's entry point". `chunk_document` says "Lengths are measured on the spoken text", but the 10,000 cap is (deliberately) checked on the pasted text. | fixed as FIX-002 in `ffa2784` |

### 1 (P1): number overflow crashes the pipeline
Evidence: a probe on the committed code, `chunk_document("1"*10000)`, raised `OverflowError: abs(...) must be less than 10**306`. The threshold is 307 digits for both `Decimal` and `int`. The fix was applied with TDD:
- The new test `test_number_too_long_for_words_is_left_as_written[cardinal|ordinal]` failed first, then passed.
- `_words` and a new `_speak_ordinal` catch `OverflowError` and leave the digits as written, which is the same output the `api` variant gives.

I kept TASK-007's mutation anchors intact on purpose, and TASK-007 still has 9 of 9 killed. A nicer reading (digit by digit past about 15 digits, for IDs and card-like numbers) is a design choice left to you. It would also fix #4.

### 2 (P1): string variant gives an inconsistent document
Evidence: `prepare_document('Hello there, 50% off.', 'api')` returned `api api-1 False` on the committed code. TASK-018 will set `apply_text_normalization` from this flag, and the variant will probably arrive from a request body or `/v1/config` as a string. The fix:
- `prepare_document` coerces with `variant = Variant(variant)`, which also rejects unknown values with `ValueError`.
- The test now passes `"api"` and asserts `variant`, `prep_version` and `upstream_normalization`. It failed first, then passed.

TASK-009 still has 8 of 8 killed, and the strengthened test now also kills "shared prep_version" and "normalization flag inverted".

## Auto-fixes applied (by the reviewer; committed in `ffa2784`)
- `backend/app/textprep.py`:
  - `_words` returns the number unchanged on `OverflowError`.
  - The ordinal lambda became `_speak_ordinal`, with the same guard.
  - `prepare_document` coerces `variant` to `Variant`.
- `backend/tests/test_textprep.py`: added `test_number_too_long_for_words_is_left_as_written` (cardinal and ordinal rows).
- `backend/tests/test_variants.py`: `test_variant_can_be_given_as_a_string` now really passes a string and checks all three variant-derived fields.
- Mutation specs TASK-007 and TASK-009 now report `[moved: …]` for lines shifted by these edits. Run `mutate.py <spec> --update` before committing if you want the line numbers rewritten.

## Left for the maintainer (all resolved: see Resolution above)
- **#3 regex cost.** Two parts:
  - Anchor `_EMAIL` so it can't restart inside a local part: replace the leading `\b` with `(?<![\w.+-])`. This keeps `@handle` safe, because the local part is still `+`.
  - For `TASK-016`/`POST /v1/documents`, declare the route as a plain `def`, or wrap `prepare_document` in `asyncio.to_thread`, so a pathological 10k paste never blocks the event loop.

  The bold and italic `.+?` scans are per line and bounded by the 10k cap, and the thread offload covers them. Changing the regexes would also mean re-anchoring the TASK-003/006 specs, so I didn't auto-fix.
- **#4/#5:** decide whether long digit runs should be read digit by digit, and whether `YYYY-YYYY` after a year word should be read as "to". Each is a small rule plus one test row. Bump `rules-1` to `rules-2` if this lands after audio has been cached.
- **#6 wording:**
  - Module docstring: add "It also splits a document into chunks (`chunk_document`) and builds the per-variant result (`prepare_document`), the entry point the API uses."
  - `chunk_document` docstring: change to "Chunk lengths are measured on the spoken text…; the document cap is on the pasted text, so it can be rejected before any preparation."
- **Should textprep.py be split (now 378 lines)?** Keep it as one module for now. The design's layout names `textprep.py` as "rules + chunking". The three sections are clearly marked, and the tests are already split by concern (`test_textprep`, `test_chunking`, `test_variants`). Moving chunking and variants out would make one dependency chain across three files (`prepare_document` → `chunk_document` → `prepare_text`) for little gain. Revisit if a rules-2 pass grows the rules section noticeably (past about 450 lines in total). At that point, move "Chunking" and "Variants" together into `chunks_prep.py`, or rename, but don't use `chunks.py`, which the design reserves for streaming.
- The known decisions in progress.md (regexes, year words, importable helpers, British "and") look sound. Nothing to re-flag.

## Hard rules and contract (applicable subset)
- **A1/A2:** `git grep -nE 'sk_[A-Za-z0-9]{20,}|xi-api-key'` only matches docs and the kanban, with no key literals. `.env` is gitignored, and only `.env.example` is tracked, with no key value and comments saying never to set `ELEVENLABS_KEY` on a hosted server. CI has no secrets and uses `permissions: contents: read`.
- **A4:** `PREP_VERSIONS` is per variant (`rules-1`/`api-1`), so the variant reaches the future cache key. Neighbour text sits on `Chunk`, apart from `spoken_text`, as the design requires.
- **A6:** `.env.example` defaults to `ELEVENLABS_FAKE=1`.
- **A8:** there's one module and no extra abstractions. `respx` and `pytest-asyncio` are dev dependencies only, for later items.
- **Design:** the `api` variant also removes code, where the design says "Markdown stripping only". That's a reasonable refinement and is recorded in the PRD/kanban, but §8 of the design doc wasn't updated. This is minor; update the sentence when the doc is next touched.
- **Tooling:** I read `.claude/scripts/mutate.py` and `kanban.py` for obvious bugs. Restore runs in `finally` with a byte-for-byte check, each run gets its own pycache prefix, and the process group is killed on timeout. Nothing found.

## Checks run
- `cd backend && uv run ruff check`: All checks passed. `uv run ruff format --check`: 6 files already formatted. `uv run pytest -q`: 90 passed on the committed code, and 92 passed after the fixes (the new tests failed first).
- `git grep -nE 'sk_[A-Za-z0-9]{20,}|xi-api-key'`: no key literals. `git ls-files | grep -i env` shows only `backend/.env.example`.
- Edge and timing probes (in the scratchpad) found the overflow, the string-variant bug, the precision loss and the regex timings above.
- `python3 -I .claude/scripts/mutate.py mutations/TASK-007.json`: 9/9 killed. `TASK-009.json`: 8/8 killed. Both were re-run after the fixes, and every file was restored byte for byte.
- No commit made.
