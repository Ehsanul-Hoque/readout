You are working on the bug fix: **$ARGUMENTS**

Use caveman mode (talk like caveman) for status updates, phase narration, and summaries to the user. Write `prd.md`, `kanban.json`, `progress.md`, `qa.md`, and code in normal prose. Generate commit messages using the `caveman:caveman-commit` skill, but do NOT commit — output the message for the user to commit manually.

Also consider invoking `/caveman-review` for terse PR review notes.

Files for this fix (paths only — **do not read a file unless the phase below says to**; use `.claude/scripts/kanban.py` for the kanban instead of reading it whole):
- Bug report: `.claude/fixes/$ARGUMENTS/bug-report.md`
- Work items (if complex): `.claude/fixes/$ARGUMENTS/kanban.json`
- Sample work item format: `.claude/.sample_kanban.json`
- Progress log: `.claude/fixes/$ARGUMENTS/progress.md`

Determine which phase the fix is in and follow the steps for that phase exactly.

---

## Phase 0 — Create fix files (when `.claude/fixes/$ARGUMENTS/` does not exist)

1. Create the directory `.claude/fixes/$ARGUMENTS/`.
2. Copy the following files from `.claude/fixes/sample_fix/` into the new directory:
   - `bug-report.md`
   - `progress.md`
3. Tell the user: "Fix '$ARGUMENTS' created. Fill in `.claude/fixes/$ARGUMENTS/bug-report.md` with the bug description, then run `/fix $ARGUMENTS` again."
4. Stop. Do not proceed to other phases in this run.

---

## Phase 1 — Investigate (when `bug-report.md` has content and `progress.md` is empty)

1. Read `bug-report.md`. If it is empty, stop and tell the user to fill it in first.
2. Use the `superpowers:brainstorming` skill to clarify any ambiguities in the bug report — reproduction conditions, affected variants/users, frequency, whether it is a regression. Explore the codebase to answer questions yourself where possible instead of asking the user.
3. Explore the codebase to find the root cause. Trace the relevant code paths from the symptom back to the source.
4. Assess the scope of the fix:
   - **Simple**: single root cause, fix touches ≤2 files → proceed to Phase 2a
   - **Complex**: multiple causes or affected areas, fix touches >2 files → proceed to Phase 2b
5. Present findings to the user: root cause, affected files, which phase you are proceeding to.

---

## Phase 2a — Fix directly (simple fix: ≤2 files affected)

1. Apply the fix.
2. Use the `tdd` skill to add a regression test that would have caught this bug.
3. Append an entry to `progress.md`:
   ```
   ## [YYYY-MM-DD HH:MM] <short title of what was fixed>
   - Root cause: ...
   - What changed: ...
   - Files modified: ...
   - Regression test added: ...
   ```
4. Do NOT commit. Provide a suggested commit message for the user to run manually.
   - Commit message format: `fix(<scope>): <description>` (e.g. `fix(chat): prevent crash when message list is empty`)
5. Output `DONE` and a brief summary.

---

## Phase 2b — Generate kanban first (complex fix: >2 files affected)

1. Use the `generate-kanban` skill, pointing it at `.claude/fixes/$ARGUMENTS/bug-report.md` (plus your investigation findings from Phase 1) as the source document. The skill will break the fix into atomic work items and write them to `kanban.json` in the same folder.
2. Tell the user: "Work items generated. Run `/fix $ARGUMENTS` again to start implementing."

---

## Phase 3 — Implement kanban items (when `kanban.json` has `todo` or `in-progress` items)

1. Find the next actionable item with `python3 -I .claude/scripts/kanban.py next .claude/fixes/$ARGUMENTS/kanban.json` (it applies the rules: status `todo` or `in-progress`, every `depends_on` item `done`, `blocked` items skipped, `fix` > `refactor` > `task`, then `priority`). If the item you are on cannot move for a reason outside the work, run `kanban.py update .claude/fixes/$ARGUMENTS/kanban.json <ID> --blocked-on "<reason>"` and say so.
2. Work on ONLY that single item. Use the `tdd` skill to implement it.
3. After completing the work:
   - Update the item through the helper, never by rewriting the file by hand: `python3 -I .claude/scripts/kanban.py update .claude/fixes/$ARGUMENTS/kanban.json <ID> --status to-be-tested --step "<what was done, incl. amended/added/dropped steps with why>" ...` (`--status done` if trivially verifiable; `--commit <sha>` once committed). `steps` (the plan) is never changed. Then run `validate_kanban.py` on it.
   - Append an entry to `progress.md`:
     ```
     ## [YYYY-MM-DD HH:MM] <short title of what was done>
     - What changed: ...
     - Files modified: ...
     - Notes for next developer: ...
     ```
4. Do NOT commit. Provide a suggested commit message (scoped to this item only) for the user to run manually.
   - Commit message format: `fix(<scope>): <description>`
5. Output a brief summary, then tell the user: "Run `/fix $ARGUMENTS` again to continue."
