You are amending an existing Readout project feature (Android app in `android/`, Python FastAPI backend in `backend/`). The arguments to this command are: **$ARGUMENTS**

## Argument parsing

Parse `$ARGUMENTS` as `<feature-name> [<instruction>...]`:
- The first whitespace-separated token is the **feature name**. Use it everywhere this document references `<feature-name>` (file paths, messages back to the user).
- Everything after the first token (if any) is the **instruction** — the change request in plain prose. May be empty.

If `$ARGUMENTS` is empty, stop and tell the user: "Usage: `/update-feature <feature-name> [<instruction>]`."

Use caveman mode (talk like caveman) for status updates, phase narration, and summaries to the user. Write `prd.md`, `kanban.json`, `progress.md`, `qa.md`, and code in normal prose. Generate commit messages using the `caveman:caveman-commit` skill, but do NOT commit — output the message for the user to commit manually.

This command handles **scope amendments** to an existing feature — adding scope, changing decisions, superseding shipped items, or fixing gaps discovered post-implementation. For greenfield work, use `/feature <feature-name>` instead.

Files for this feature (substitute `<feature-name>` with the parsed first token):
- Feature idea: `.claude/features/<feature-name>/idea.md`
- PRD: `.claude/features/<feature-name>/prd.md`
- Work items: `.claude/features/<feature-name>/kanban.json`
- Sample work item format: `.claude/.sample_kanban.json`
- Progress log: `.claude/features/<feature-name>/progress.md`
- QA instructions: `.claude/features/<feature-name>/qa.md`

Determine which phase the update is in and follow the steps for that phase exactly.

Phase detection (in order — first match wins):
- `prd.md` empty OR `kanban.json` empty → Phase 0
- The change request is NOT yet captured in `prd.md`'s `## Update Log` section → Phase 1 + 2
- Latest `## Update Log` entry exists in `prd.md` AND `kanban.json` has no items with `created` matching today (or no items past the prior max id) → Phase 3
- All kanban items have terminal status (`done`, `to-be-tested`, or `superseded`) AND `qa.md` is non-empty AND no `## Update [today]` heading exists in `qa.md` → Phase 4
- Otherwise: tell the user "Implementation in progress. Run `/feature <feature-name>` to continue picking up new items."

---

## Phase 0 — Validate (when `prd.md` or `kanban.json` is empty)

1. Stop immediately.
2. Tell the user: "Feature `<feature-name>` has no PRD or kanban yet — `/update-feature` only amends existing features. Run `/feature <feature-name>` instead to create it from scratch."

---

## Phase 1 + 2 — Capture change request and update PRD (when no matching Update Log entry exists)

1. Read `prd.md`, `kanban.json`, `progress.md`, and `qa.md` to understand the current state of the feature.
2. Resolve the change request:
   - **If the instruction was provided in `$ARGUMENTS`:** treat that text as the change request. Skip asking the user. Briefly echo the parsed instruction back to the user so they can correct it if it was malformed before you proceed.
   - **If no instruction was provided:** ask the user in plain prose: "What change do you want to make to this feature?" Wait for their answer.
3. Use the `superpowers:brainstorming` skill to stress-test the change request. Cover at minimum: scope, edge cases, which existing items become obsolete, breaking changes for shipped behavior, whether any shipped behavior must be reverted. Explore the codebase to answer questions yourself where possible instead of asking the user.
4. Use the `update-feature-prd` skill to surgically amend `prd.md` and append a new `## Update Log` entry.
5. Tell the user: "PRD updated. Run `/update-feature <feature-name>` again to generate new work items."

---

## Phase 3 — Append kanban items (when latest Update Log entry has no corresponding new kanban items)

1. Use the `append-kanban-items` skill to break the latest Update Log entry into atomic items, continuing the existing ID sequence and marking superseded items.
2. Tell the user: "New items added. Run `/feature <feature-name>` to continue implementation."

(Note: implementation logic is identical to `/feature` Phase 3 and lives there. Do not duplicate it here.)

---

## Phase 4 — Append to QA (when all items terminal, `qa.md` non-empty, no `## Update [today]` heading)

1. Read `prd.md` (especially the latest `## Update Log` entry), `kanban.json` (focus on items with `created: <today>` or `status: superseded`), and `progress.md` (entries since the last QA write).
2. Append a new section to `qa.md`:
   ```
   ## Update [YYYY-MM-DD] — <one-line title matching the Update Log entry>

   **What changed in this update:** <one-paragraph summary>

   ### New test cases
   <numbered list, continuing from the last test case number, each with steps and expected result>

   ### New edge cases
   <bullet list>

   ### Regression checks for this update
   <bullet list of existing flows that the amended scope could affect>
   ```
3. Output `COMPLETE` and tell the user the updated feature is ready for QA.
