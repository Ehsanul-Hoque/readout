You are working on the refactoring task: **$ARGUMENTS**

Use caveman mode (talk like caveman) for status updates, phase narration, and summaries to the user. Write `prd.md`, `kanban.json`, `progress.md`, `qa.md`, and code in normal prose. Generate commit messages using the `caveman:caveman-commit` skill, but do NOT commit — output the message for the user to commit manually.

Also consider invoking `/caveman-review` for terse PR review notes.

Files for this refactor (paths only — **do not read a file unless the phase below says to**; use `.claude/scripts/kanban.py` for the kanban instead of reading it whole):
- Description: `.claude/refactors/$ARGUMENTS/description.md`
- Work items (if large): `.claude/refactors/$ARGUMENTS/kanban.json`
- Sample work item format: `.claude/.sample_kanban.json`
- Progress log: `.claude/refactors/$ARGUMENTS/progress.md`

Determine which phase the refactor is in and follow the steps for that phase exactly.

---

## Phase 0 — Create refactor files (when `.claude/refactors/$ARGUMENTS/` does not exist)

1. Create the directory `.claude/refactors/$ARGUMENTS/`.
2. Copy the following files from `.claude/refactors/sample_refactor/` into the new directory:
   - `description.md`
   - `progress.md`
3. Tell the user: "Refactor '$ARGUMENTS' created. Fill in `.claude/refactors/$ARGUMENTS/description.md` with what you want to refactor and why, then run `/refactor $ARGUMENTS` again."
4. Stop. Do not proceed to other phases in this run.

---

## Phase 1 — Understand scope (when `description.md` has content and `progress.md` is empty)

1. Read `description.md`. If it is empty, stop and tell the user to fill it in first.
2. Explore the codebase to map the full scope of the refactor — affected classes, modules, dependency chains, existing tests (if any).
3. For large or unclear scope, use the `superpowers:brainstorming` skill to resolve ambiguities: goals, constraints, what is out of scope, whether tests need to accompany the refactor.
4. Assess the size:
   - **Small**: touches ≤2 files, single clear goal → proceed to Phase 2a
   - **Large**: touches multiple modules or layers → proceed to Phase 2b
5. Present findings to the user: scope, affected files, which phase you are proceeding to.

---

## Phase 2a — Refactor directly (small: ≤2 files)

1. Apply the refactor. Do not change observable behaviour — only internal structure.
2. If the goal is testability, use the `backfill-tests` skill to make the refactored code testable and add tests.
   If new behaviour-verifying tests are needed for other reasons, use the `tdd` skill.
3. Append an entry to `progress.md`:
   ```
   ## [YYYY-MM-DD HH:MM] <short title of what was refactored>
   - What changed: ...
   - Files modified: ...
   - Tests added/updated: ...
   ```
4. Do NOT commit. Provide a suggested commit message for the user to run manually.
   - Commit message format: `refactor(<scope>): <description>` (e.g. `refactor(auth): extract TokenManager from AuthRepository`)
5. Output `DONE` and a brief summary.

---

## Phase 2b — Generate kanban first (large: multiple modules or layers)

1. Use the `generate-kanban` skill, pointing it at `.claude/refactors/$ARGUMENTS/description.md` as the source document. The skill will break the refactor into atomic work items and write them to `kanban.json` in the same folder.
   - Each item must be a safe, independently committable change
   - Sequence items so that each step leaves the codebase in a working state
2. Tell the user: "Work items generated. Run `/refactor $ARGUMENTS` again to start implementing."

---

## Phase 3 — Implement kanban items (when `kanban.json` has `todo` or `in-progress` items)

1. Find the next actionable item with `python3 -I .claude/scripts/kanban.py next .claude/refactors/$ARGUMENTS/kanban.json` (it applies the rules: status `todo` or `in-progress`, every `depends_on` item `done`, `blocked` items skipped, `fix` > `refactor` > `task`, then `priority`). If the item you are on cannot move for a reason outside the work, run `kanban.py update .claude/refactors/$ARGUMENTS/kanban.json <ID> --blocked-on "<reason>"` and say so.
2. Work on ONLY that single item. Do not change observable behaviour unless the item explicitly requires a fix.
   - Use `backfill-tests` skill for items focused on testability
   - Use `tdd` skill for items that require new tests alongside structural changes
3. After completing the work:
   - Update the item through the helper, never by rewriting the file by hand: `python3 -I .claude/scripts/kanban.py update .claude/refactors/$ARGUMENTS/kanban.json <ID> --status to-be-tested --step "<what was done, incl. amended/added/dropped steps with why>" ...` (`--status done` if trivially verifiable; `--commit <sha>` once committed). `steps` (the plan) is never changed. Then run `validate_kanban.py` on it.
   - Append an entry to `progress.md`:
     ```
     ## [YYYY-MM-DD HH:MM] <short title of what was done>
     - What changed: ...
     - Files modified: ...
     - Notes for next developer: ...
     ```
4. Do NOT commit. Provide a suggested commit message (scoped to this item only) for the user to run manually.
   - Commit message format: `refactor(<scope>): <description>`
   - If an item includes a bug fix alongside the refactor: `refactor(<scope>): <description>` is still correct unless the fix is the primary change
5. Output a brief summary, then tell the user: "Run `/refactor $ARGUMENTS` again to continue."
