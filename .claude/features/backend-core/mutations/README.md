# Mutation specs — backend-core

One spec per kanban item whose `verify` includes `mutation-checked`. Run any of them from the repo root:

```
python3 -I .claude/scripts/mutate.py .claude/features/backend-core/mutations/TASK-00N.json --dry-run
python3 -I .claude/scripts/mutate.py .claude/features/backend-core/mutations/TASK-00N.json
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

Last full run: 2026-12-14, all 41 killed, against the code at TASK-007.

Line numbers in a spec drift as later items add code. `mutate.py` then reports NOT-APPLIED instead of
mutating the wrong line; update the `line` to where the anchor now sits. Where an anchor appears on
several lines (e.g. `, re.IGNORECASE)` or `return _tidy_whitespace(text)`), pick the line in the
function the mutation is named after.
