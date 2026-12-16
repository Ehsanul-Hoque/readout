# Mutation specs — backend-core

One spec per kanban item whose `verify` includes `mutation-checked`. Run any of them from the repo root:

```
python3 -I .claude/scripts/mutate-python.py .claude/features/backend-core/mutations/TASK-00N.json --dry-run
python3 -I .claude/scripts/mutate-python.py .claude/features/backend-core/mutations/TASK-00N.json
```

| Item | Spec | Mutations | Notes |
|---|---|---|---|
| TASK-001 scaffold | — | — | `host-test` only: a smoke test of the project setup; there is no logic to mutate. |
| TASK-002 CI workflow | — | — | `host-test` only: workflow YAML; proven by the check going green on the PR, not by tests. |
| TASK-003 Markdown | `TASK-003.json` | 6 | Mutated by hand at the time; recreated as a spec on 2026-12-14 against the current code. |
| TASK-004 code rules | `TASK-004.json` | 4 | Recreated the same way. The "inline-code rule before the fence rule" mutation is left out on purpose: it survives because that order can't matter (see progress.md). |
| TASK-005 URLs | `TASK-005.json` | 10 | |
| TASK-006 math, emails | `TASK-006.json` | 12 | |
| TASK-007 numbers | `TASK-007.json` | 9 | |
| TASK-008 chunking | `TASK-008.json` | 8 | |
| TASK-009 variants | `TASK-009.json` | 8 | |
| FIX-002 linear regexes | `FIX-002.json` | 2 | From REVIEW-001. |
| FIX-003 ranges, minus | `FIX-003.json` | 5 | From REVIEW-001. |
| TASK-010 cache key | `TASK-010.json` | 6 | |
| TASK-011 settings | `TASK-011.json` | 4 | Planned as `host-test` only; checked anyway because three tests passed against the stub. |
| TASK-012 store | `TASK-012.json` | 6 | |
| TASK-013 fake client | `TASK-013.json` | 6 | |
| TASK-014 HTTP client | `TASK-014.json` | 11 | |
| FIX-004 non-object error body | `FIX-004.json` | 1 | From REVIEW-002 (fix written by the reviewer). |
| FIX-005 voice id in the path | `FIX-005.json` | 3 | From REVIEW-002. |
| FIX-006 numeric settings | `FIX-006.json` | 2 | From REVIEW-002. |
| TASK-015 app factory | `TASK-015.json` | 8 | `verify` is `host-test` only, but the wiring is cheap to mutate, so it has a spec anyway. |
| TASK-016 documents | `TASK-016.json` | 18 | One mutation deliberately adds an ElevenLabs call to the route, to prove the "spends nothing" test can fail. |
| TASK-017 chunk hits | `TASK-017.json` | 18 | Includes the kanban's planned "miss served without a key" mutation. |
| TASK-018 chunk misses | `TASK-018.json` | 12 | Rewritten in TASK-019 when the miss path moved into `_generate`/`_listen`; "empty stream accepted" now lives in TASK-019.json. |
| TASK-019 dedupe and cap | `TASK-019.json` | 10 | Two verdicts are HUNG, which counts as caught: "slot never released" (the slot test alone fails with a TimeoutError; tests making 3 or more misses wait forever) and "generation never finishes" (every reader waits forever). |
| TASK-020 disconnect | `TASK-020.json` | 1 | A three-edit mutation: it ties the generation task to the response, so closing the response cancels it. |
| FIX-007 finishing generation | `FIX-007.json` | 1 | From REVIEW-003. `running = self._in_flight.get(key)` now occurs twice in `chunks.py`; TASK-019's "in-flight lookup removed" targets the second (late) one, so check it after any `--update`. |
| FIX-008 overlong range | `FIX-008.json` | 1 | From REVIEW-003. |
| FIX-009 shutdown | `FIX-009.json` | 4 | From REVIEW-003. "Client closed before the service" is a two-line anchor that swaps the lifespan's order. |
| TASK-021 /v1/me | `TASK-021.json` | 4 | TASK-018's "upstream message passed on" was re-pointed at the shared `_upstream_error` helper. |
| TASK-022 rate limits | `TASK-022.json` | 11 | Includes the planned "miss budget not per key" mutation, written as one budget shared by every key, since the service never sees the IP. |
| TASK-023 logging | `TASK-023.json` | 7 | Includes the planned "raw key logged when a generation fails" mutation. |
| TASK-024 backend README | — | — | Docs only: checked by following every command from a fresh clone. |
| TASK-025 real API | — | — | `real-api`: checked once against ElevenLabs; results in progress.md. |
| FIX-010 real cost | `FIX-010.json` | 8 | From TASK-025. Four older mutations were rewritten for the changed code (FIX-007, TASK-018, TASK-019, TASK-023). |
| FIX-011 400 invalid key | `FIX-011.json` | 1 | From TASK-025; the test uses the real recorded response. |
| FIX-012 restricted key | `FIX-012.json` | 2 | From TASK-025; the test uses the real recorded response. The first mutation restores the old "code, else status" reading. |
| FIX-013 402 wording | `FIX-013.json` | 1 | From the maintainer, after the live quota check. |
| TASK-027 error-response doc | — | — | Docs only. |
| TASK-026 A/B flag | `TASK-026.json` | 8 | Includes the planned "variant left out of prep_version" mutation. |
| FIX-014 cost header digits | `FIX-014.json` | 1 | From REVIEW-004 (the reviewer's fix). |
| FIX-015 keyless budget test | `FIX-015.json` | 1 | From REVIEW-004 (the reviewer's test). A two-edit mutation that checks the budget before the key. |
| FIX-016 joiner test | `FIX-016.json` | 1 | From REVIEW-004 (the reviewer's test). A two-edit mutation that moves the limit above the late lookup. |
| FIX-017 sweep once per window | `FIX-017.json` | 2 | From REVIEW-004. |

Last full run: 2026-12-14, all 64 killed, against the code after REVIEW-001's fixes.

Line numbers drift as later items add code. `mutate-python.py` follows the drift: when an anchor is no
longer on its stated line, the edit moves to the anchor's only occurrence, or to the occurrence
nearest the stated line, and the result says `[moved: ...]`. Check moved mutations with `--dry-run`,
then run with `--update` to write the new lines into the spec. If an item *changes* the anchored code
itself, the mutation is NOT-APPLIED: update its `old` text by hand.

**Duplicate lines.** When an anchor's text occurs more than once in a file, `--update` moves a drifted
mutation to the *nearest* occurrence, which may be the wrong one. This has happened four times:
TASK-018's `if not first:`, TASK-019's `running = self._in_flight.get(key)` and
`if not generation.pieces:`, and TASK-021's `except ElevenLabsError as error:`. After every
`--update`, run `--dry-run` on specs that touch `chunks.py` or `main.py` and check those lines by eye.
Since FIX-010, `return await self._listen(running, starter=False)` occurs twice as well: TASK-019's
"joiner charged credits" targets the second (late) one, FIX-007's early lookup the first.
