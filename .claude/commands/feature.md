You are working on the Readout project feature (Android app in `android/`, Python FastAPI backend in `backend/`): **$ARGUMENTS**

Use caveman mode (talk like caveman) for status updates, phase narration, and summaries to the user. Write `prd.md`, `kanban.json`, `progress.md`, `qa.md`, and code in normal prose. Generate commit messages using the `caveman:caveman-commit` skill, but do NOT commit — output the message for the user to commit manually.

Also consider invoking `/caveman-review` for terse PR review notes.

Files for this feature (paths only — **do not read a file unless the phase below says to**; the kanban and PRD are long, and reading them whole every run wastes context):
- Feature idea: `.claude/features/$ARGUMENTS/idea.md`
- PRD: `.claude/features/$ARGUMENTS/prd.md`
- Work items: `.claude/features/$ARGUMENTS/kanban.json`
- Sample work item format: `.claude/.sample_kanban.json`
- Progress log: `.claude/features/$ARGUMENTS/progress.md`
- QA instructions: `.claude/features/$ARGUMENTS/qa.md`
- Kanban helper: `.claude/scripts/kanban.py` (`phase`, `next`, `list`, `show`, `update`; run it with `--help`)

**First, find the phase** without reading the files:

```
python3 -I .claude/scripts/kanban.py phase .claude/features/$ARGUMENTS
```

It prints `phase 0`–`phase 4`; for phase 3 it also prints the next actionable item as JSON. Follow the steps for that phase exactly.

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

1. The `phase` command already printed the next actionable item. (It applies these rules: status `todo` or `in-progress`; every `depends_on` item `done`; `blocked` items skipped; `fix` > `refactor` > `task` > `review`, then `priority`.) If it reports nothing actionable, say which items are blocked or waiting, and stop.
   - If an earlier item is `to-be-tested` with a `commit` of `null` and `git log` now shows its commit, record it first: `kanban.py update <kanban> <ID> --commit <sha> --status done --step "Committed <message>."` (keep `to-be-tested` if its proof is still pending, e.g. CI).
2. Read **only what the item needs**:
   - the item JSON printed above;
   - the PRD sections it touches, found with `grep -n` on `prd.md` and read with a line range (never the whole PRD unless the item is about the PRD itself);
   - the **last** entry of `progress.md` (`tail -n 25`) for notes from the previous item;
   - the code files the item changes.
3. Work on ONLY that single item. Do not touch other items. Use the `tdd` skill to implement it. For items whose `verify` includes `mutation-checked`, write the mutations to `.claude/features/$ARGUMENTS/mutations/<ID>.json` and run them with `.claude/scripts/mutate-python.py` for `backend/` or `.claude/scripts/mutate-android.py` for `android/` (see the `tdd` skill).
4. After completing the work, update the kanban **through the helper**, never by rewriting the file by hand:
   ```
   python3 -I .claude/scripts/kanban.py update .claude/features/$ARGUMENTS/kanban.json <ID> \
       --status to-be-tested --step "<what was done>" --step "<amended/added/dropped, with why>" ...
   ```
   - `--status done` instead when trivially verifiable; `--commit <sha>` once the work is committed. `steps` (the plan) is never changed.
   - Append an entry to `progress.md` (append with a heredoc; don't read the whole file):
     ```
     ## [YYYY-MM-DD HH:MM] <short title of what was done>
     - What changed: ...
     - Files modified: ...
     - Notes for next developer: ...
     ```
   - Validate: `python3 -I .claude/scripts/validate_kanban.py .claude/features/$ARGUMENTS/kanban.json --repo .` (prints one summary line).
5. Do NOT commit. Provide a suggested commit message (scoped to this item only) for the user to run manually.
   - Commit message format: `<type>(<scope>): <description>` (e.g. `fix(messaging): update send button color`)
   - If the change is large, suggest multiple small commit messages.
6. Output a brief summary of what was done, then tell the user: "Run `/feature $ARGUMENTS` again to continue."

---

## Phase 4 — Write QA instructions (when all `kanban.json` items are `done`, `to-be-tested`, or `superseded`, and `qa.md` is empty)

1. Read `prd.md`, `kanban.json` (use `kanban.py list`, then `kanban.py show` for the items you need), and `progress.md`.
2. Write `qa.md` with:
   - **Setup**: any preconditions or test account setup required
   - **Test cases**: numbered list, each with steps and expected result
   - **Edge cases**: boundary conditions and error states to verify
   - **Regression checks**: existing flows that could be affected and should be re-verified
3. Output `COMPLETE` and tell the user the feature is ready for QA.
