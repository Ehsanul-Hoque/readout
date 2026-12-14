---
name: generate-kanban
description: Break a source document (PRD, bug report, refactor description, etc.) into atomic, ordered kanban work items and write them to kanban.json. The caller tells the skill which source document to read.
user-invocable: false
---

> Inspired by [Matt Pocock's skills](https://www.skills.sh/mattpocock/skills), modified for this project.

This skill generates work items from a source document. The caller tells it which document to read — typically `prd.md` for `/feature`, `bug-report.md` (plus prior investigation findings) for `/fix`, or `description.md` for `/refactor`. You may skip steps if you don't consider them necessary.

1. Read the source document the caller named to understand the full scope of work. Read `.claude/.sample_kanban.json` for the expected item format.

2. Explore the codebase to identify affected files, modules, and any existing patterns relevant to the implementation. Use this to inform how items are scoped and sequenced.

3. Break the source into concrete, atomic work items. Rules for good items:
   - Each item must be small enough to implement and commit independently
   - Each item must have a single, clear definition of done
   - Items that depend on each other must be ordered via `depends_on`; avoid circular dependencies
   - Prefer more smaller items over fewer large ones

4. Assign each item the following fields:
   - `id`: unique identifier prefixed by category — `TASK-001`, `FIX-001`, `REFACTOR-001` (zero-padded, sequential per category)
   - `category`: `task` (new functionality), `fix` (bug or broken behaviour), or `refactor` (structural improvement with no behaviour change)
   - `priority`: integer starting at 1 (lower = higher priority); items in the same dependency chain should have sequential priorities
   - `depends_on`: the item(s) that must reach status `done` before this item can start — a single `id` string (`"TASK-003"`), a list of ids when it needs several (`["TASK-003", "TASK-005"]`), or `null` if no dependency. Use the list form whenever an item genuinely needs more than one earlier item (e.g. it uses an API one item adds and a type another adds); do not pick just one of them.
   - `cycle` (optional): the name of the cycle the item belongs to (`"text-prep"`), when the work is too big for one PR and is split into cycles. Each cycle is built on its own branch, reviewed, and merged as one PR before the next starts. Use it when the kanban would otherwise exceed roughly 10–12 items. Once one item has a `cycle`, every item must have one (the validator enforces it). Keep all cycles in one `kanban.json` in plan order; the first item of each cycle creates its branch and `depends_on` the previous cycle's review item.
   - `description`: one sentence describing what this item does
   - `steps`: the **planned** steps — ordered list of concrete sub-steps needed to complete the item, as planned now. The final step of every item must be a git commit (e.g. `"Commit the change with a scoped <type>(<scope>): <description> message"`) so the work is committed before moving on to the next item. **Never edit `steps` after the kanban is approved** — it is the record of what was planned.
   - `actual_steps`: `[]` at creation. Filled while and after the item is built: the steps actually followed, in order, as short past-tense entries — including what was **amended** (a planned step done differently, and why), **added** (a step the plan missed), or **dropped** (a planned step not done, and why), plus the device or review checks that ran and the commit made. This replaces writing "Amended while building" entries into `steps`. Name every amendment that a later reader would need: a changed API, a decision the maintainer made, a deferred piece and where it went.
   - `commit`: `null` at creation. When the item is done, the short SHA of the commit that completed it (`"a25738a"`), or a list of SHAs when the item landed as more than one commit (e.g. a `feat` plus a `fix` the device run found). Stays `null` for an item that makes no commit by design (the review item, a records-only item) — say so in `actual_steps` with the words "no commit".
   - `verify`: a non-empty list of how this item is proven done, chosen from `host-test` (pytest for `backend/`, JVM unit tests for `android/`), `mutation-checked` (its tests were each broken on purpose and failed), `device` (needs a check on a real device or emulator — the device-run item is built from every item carrying this), `real-api` (checked once against the real ElevenLabs API; spends credits, so keep the text short and log the credits used in progress.md), `deployed` (checked against the live Cloud Run service), `docs-only`, `review` (the review item). Most code items carry at least `host-test` and `mutation-checked`.
   - `found_in` (`fix` items only): where the defect was found — the id of the item whose work found it (`"REVIEW-001"`, `"TASK-024"` for a device run), `"maintainer"` when the maintainer reported it, or `"planning"` when the spec named it up front.
   - `status`: `"todo"`. Valid values: `todo`, `in-progress`, `to-be-tested`, `done`, `superseded`, and `blocked` — an item that cannot move for a reason outside the work, which must be named in **`blocked_on`** (e.g. `"maintainer decision: which option for the notice"`, `"needs an iPhone"`, `"both devices behind their lock screens"`). Clear `blocked_on` when it moves again, and say in `actual_steps` how it was unblocked.
   - `created`: today's date in `YYYY-MM-DD` format

   **What goes where.** `steps` is the plan; `actual_steps` is *what* was done, a few short lines per item; the folder's `progress.md` keeps the *why* and the evidence — measurements, mutation results, the maintainer's decisions with their options, what stayed unverified. Do not copy one into the other: an `actual_steps` line may point at `progress.md` ("measured on the Pixel; numbers in progress.md"), never repeat it.

4b. **Always end with a review item** (`REVIEW-001`, `category: "review"`, lowest priority, `depends_on` the last implementation/docs item — or the list of items it must follow). **In a kanban split into cycles, every cycle ends with its own review item** (`REVIEW-001`, `REVIEW-002`, … one per cycle, in cycle order). Each one has the cycle's lowest priority, `depends_on` the cycle's last items so that every item of the cycle is reached through `depends_on`, and tells the reviewer to write `review-report-<cycle>.md` so earlier cycles' reports survive. Its last steps hand the branch to the maintainer to push, open the PR, wait for CI and merge. **Before the cycle closes, the review item updates its report** so it shows the final state, not the state at review time: each finding's *Fix status* becomes how it was resolved (`fixed as FIX-00N in <sha>`, `fixed by the reviewer; committed in <sha>`, `won't fix (maintainer decision, <date>)`), headings that say "working tree, uncommitted" say where the fix was committed, and a short **Resolution** section goes under the verdict. The reviewer's findings themselves stay as written. Its steps dispatch the **`readout-code-reviewer`** subagent (via the Agent tool) over the whole change surface — committed changes since the cycle/feature base ref **plus** the current uncommitted working tree — to check the 8 hard rules (API keys, credit consent, cache correctness, streaming, fake-by-default tests, honest privacy copy, scope), conformance with the design doc's API contract, correctness, performance, duplication, readability, and test coverage. The agent auto-fixes only safe high-confidence issues in the working tree, leaves security/design judgment calls as suggested patches, and writes `<source-folder>/review-report.md` with a verdict (`PASS` | `PASS-WITH-FIXES` | `BLOCKED`). A `BLOCKED` verdict (open P0/P1) means the cycle/feature is not done until addressed. This item never commits — like every other item it ends by suggesting a scoped commit for the maintainer. (See `.claude/agents/readout-code-reviewer.md`.)

5. Review the full item list before writing:
   - Confirm every actionable element from the source document is covered (for a PRD: every Implementation Decisions bullet; for a bug report: root cause + every affected area; for a refactor description: every module/layer that needs touching)
   - Confirm dependency chains are complete (no item depends on a missing id — check every id in a `depends_on` list) and acyclic
   - Confirm each item's `depends_on` names every item whose output it uses (an API, a type, a file), not only the previous one in priority order
   - Confirm every item has `actual_steps: []`, `commit: null` and a `verify` list, and every `fix` item a `found_in`
   - Confirm a device-run item exists and covers every item whose `verify` includes `device`
   - Confirm no two items have the same `id`
   - Confirm the final `REVIEW-001` item is present (step 4b) — or, when the kanban uses `cycle`, that every item has a `cycle`, every cycle has its own review item reached from all of that cycle's items, and each cycle's first item depends on the previous cycle's review

6. Write the complete array to `kanban.json` in the same folder as the source document.

7. **Validate it:** `python3 -I .claude/scripts/validate_kanban.py <folder>/kanban.json --repo .` and fix every `ERROR` before showing the kanban to the maintainer (warnings are judgement calls — read them). Run it again whenever items are added or completed, and at the cycle's close, where it also proves every `commit` SHA exists. For a kanban written before 2026-10-27, add `--legacy` so the newer fields are only warnings.

8. **Later edits go through the helper**, not by reading and rewriting the whole file: `python3 -I .claude/scripts/kanban.py next|list|show|update` (see `--help`). It changes only `status`, `commit`, `blocked_on` and appends to `actual_steps`, so the planned `steps` stay untouched.
