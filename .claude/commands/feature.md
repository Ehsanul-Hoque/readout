You are working on the Readout project feature (Android app in `android/`, Python FastAPI backend in `backend/`): **$ARGUMENTS**

Use caveman mode (talk like caveman) for status updates, phase narration, and summaries to the user. Write `prd.md`, `kanban.json`, `progress.md`, `qa.md`, and code in normal prose. Generate commit messages using the `caveman:caveman-commit` skill, but do NOT commit — output the message for the user to commit manually.

Also consider invoking `/caveman-review` for terse PR review notes.

Files for this feature:
- Feature idea: @.claude/features/$ARGUMENTS/idea.md
- PRD: @.claude/features/$ARGUMENTS/prd.md
- Work items: @.claude/features/$ARGUMENTS/kanban.json
- Sample work item format: @.claude/.sample_kanban.json
- Progress log: @.claude/features/$ARGUMENTS/progress.md
- QA instructions: @.claude/features/$ARGUMENTS/qa.md

Determine which phase the feature is in and follow the steps for that phase exactly.

---

## Phase 0 — Create feature files (when `.claude/features/$ARGUMENTS/` does not exist)

1. Create the directory `.claude/features/$ARGUMENTS/`.
2. Copy the following files from `.claude/features/sample_feature/` into the new directory:
   - `idea.md`
   - `prd.md`
   - `kanban.json`
   - `progress.md`
   - `qa.md`
3. Tell the user: "Feature '$ARGUMENTS' created. Fill in `.claude/features/$ARGUMENTS/idea.md` with your feature description, then run `/feature $ARGUMENTS` again."
4. Stop. Do not proceed to other phases in this run.

---

## Phase 1 — Generate PRD (when `prd.md` is empty)

1. Read `idea.md`. If it is also empty, stop and tell the user to fill in `idea.md` first.
2. Use the `superpowers:brainstorming` skill to interview the user about the feature until you have enough clarity on goals, scope, edge cases, and implementation approach. Explore the codebase to answer questions yourself where possible instead of asking the user.
3. Use the `write-feature-prd` skill to write `prd.md`. The skill will handle any remaining open questions, codebase exploration, and writing the PRD in the correct format.
4. Tell the user: "PRD written. Run `/feature $ARGUMENTS` again to generate work items."

---

## Phase 2 — Generate work items (when `prd.md` is filled but `kanban.json` is empty)

1. Use the `generate-kanban` skill, pointing it at `.claude/features/$ARGUMENTS/prd.md` as the source document. The skill will break the PRD into atomic work items and write them to `kanban.json` in the same folder.
2. Tell the user: "Work items generated. Run `/feature $ARGUMENTS` again to start implementation."

---

## Phase 3 — Implement next work item (when `kanban.json` has `todo` or `in-progress` items)

1. Find the next actionable item:
   - Status is `todo` or `in-progress`
   - Every item in its `depends_on` (one id or a list; none if `null`) has status `done`
   - A `blocked` item is skipped until its `blocked_on` reason is cleared; if the item you are on cannot move for a reason outside the work, set it to `blocked` with that reason in `blocked_on` and say so
   - Among eligible items: `fix` > `refactor` > `task` by category; break ties by `priority` (lower = higher priority), then by your judgement of impact
2. Work on ONLY that single item. Do not touch other items. Use the `tdd` skill to implement it.
3. After completing the work:
   - Update that item's `status` in `kanban.json` to `to-be-tested` (or `done` if trivially verifiable)
   - Fill its `actual_steps` with what was actually done — amended, added and dropped steps with why — and leave `steps` (the plan) untouched; set `commit` to the SHA (or list of SHAs) once the work is committed
   - Append an entry to `progress.md`:
     ```
     ## [YYYY-MM-DD HH:MM] <short title of what was done>
     - What changed: ...
     - Files modified: ...
     - Notes for next developer: ...
     ```
4. Do NOT commit. Provide a suggested commit message (scoped to this item only) for the user to run manually.
   - Commit message format: `<type>(<scope>): <description>` (e.g. `fix(messaging): update send button color`)
   - If the change is large, suggest multiple small commit messages.
5. Output a brief summary of what was done, then tell the user: "Run `/feature $ARGUMENTS` again to continue."

---

## Phase 4 — Write QA instructions (when all `kanban.json` items are `done`, `to-be-tested`, or `superseded`, and `qa.md` is empty)

1. Read `prd.md`, `kanban.json`, and `progress.md`.
2. Write `qa.md` with:
   - **Setup**: any preconditions or test account setup required
   - **Test cases**: numbered list, each with steps and expected result
   - **Edge cases**: boundary conditions and error states to verify
   - **Regression checks**: existing flows that could be affected and should be re-verified
3. Output `COMPLETE` and tell the user the feature is ready for QA.
