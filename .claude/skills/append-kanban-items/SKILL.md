---
name: append-kanban-items
description: Append new work items to an existing kanban.json based on the latest Update Log entry in prd.md, continuing the existing ID sequence and marking superseded items. Invoked by /update-feature.
user-invocable: false
---

> Inspired by [Matt Pocock's skills](https://www.skills.sh/mattpocock/skills), modified for this project.

This skill appends new work items to an existing `kanban.json` based on a scope amendment captured in `prd.md`'s `## Update Log` section. It is invoked by `/update-feature` Phase 3. You may skip steps if not necessary.

## Principles

- **Done items are immutable.** Never edit content of items with status `done` or `to-be-tested`. Only flip their status to `superseded` when the amendment explicitly invalidates them. (Their `actual_steps` and `commit` are part of that record; leave them as they are.)
- **No id collisions.** Continue numbering from `max(existing TASK-NNN)`, even for ids whose items are `superseded`.
- **Cross-referenced supersession.** When a new item replaces an old one, both items get linked: old gets `superseded_by`, new gets `supersedes`.

## Steps

1. Read `kanban.json` and the latest `## Update Log` entry in `prd.md`. Read the amended sections of `prd.md` (User Stories, Implementation Decisions, Testing Decisions) to understand the full delta.

2. Determine the next available id per category:
   - Scan existing items for `TASK-NNN` ids — next is `TASK-{max + 1}` zero-padded to 3 digits.
   - Same for `FIX-NNN` and `REFACTOR-NNN`.

3. Break the delta into atomic work items using the same rules as `generate-kanban`:
   - Each item is small enough to implement and commit independently.
   - Each item has a single, clear definition of done.
   - Items that depend on each other are ordered via `depends_on`; no circular dependencies.
   - Prefer more smaller items over fewer large ones.
   - New items can `depends_on` existing items (including ones already `done` — that just means the dependency is already satisfied).

4. For each new item, populate fields:
   - `id`: next available per category from step 2.
   - `category`: `task`, `fix`, or `refactor`.
   - `priority`: continue from the current max priority + 1 (or assign within an internal chain). Lower number = higher priority.
   - `depends_on`: the item(s) that must reach `done` before this item can start — one id string, a list of ids when it needs several, or `null`.
   - `cycle` (only when the kanban uses cycles): the cycle the item belongs to. Add it to a cycle whose review item is not yet `done`, and make that review item depend on it too (add it to the review's `depends_on`; this is the one change allowed to an existing non-superseded item). If every cycle is closed, start a new cycle: its first item creates the branch and depends on the last review, and the new cycle gets its own review item at the end (next free `REVIEW-` id).
   - `description`: one sentence describing what this item does.
   - `steps`: the planned steps — ordered list of concrete sub-steps. The final step of every item must be a git commit (e.g. `"Commit the change with a scoped <type>(<scope>): <description> message"`) so the work is committed before moving on to the next item.
   - `actual_steps`: `[]` — filled while building with what was actually done (amended / added / dropped steps, with why), never by editing `steps`.
   - `commit`: `null` — set to the completing commit's SHA (or a list of SHAs) when the item is done.
   - `verify`: how the item is proven done — a non-empty list from `host-test`, `mutation-checked`, `device`, `real-api`, `deployed`, `docs-only`, `review` (meanings in `generate-kanban`).
   - `found_in` (`fix` items only): the item id whose work found the defect, `"maintainer"`, or `"planning"`.
   - `status`: `"todo"` (or `"blocked"` with a `blocked_on` reason, if it cannot start for a reason outside the work).
   - `created`: today's date in `YYYY-MM-DD` format.
   - `supersedes`: id of the item this one replaces, if any. Omit the field otherwise.

5. For each existing item that is being superseded by one of the new items:
   - Set its `status` to `"superseded"`.
   - Add a `superseded_by` field with the new item's id.
   - Do NOT modify any other field on the existing item.

6. Review before writing:
   - Every Update Log bullet is covered by at least one new item, or explicitly noted as "no kanban work needed."
   - No two items share an id.
   - Every `depends_on` reference — each id, when it is a list — points to an item that exists in the kanban.
   - Every `supersedes` reference points to an existing item that has been flipped to `superseded` in this run.
   - If the kanban uses cycles: every new item has a `cycle`, and every cycle still ends with a review item that follows all of its items.

7. Write the updated array back to `kanban.json` — existing non-superseded items unchanged (except a cycle's review item gaining a `depends_on` entry, as above), superseded items with status flipped + `superseded_by` added, new items appended at the end.

8. Validate: `python3 -I .claude/scripts/validate_kanban.py <folder>/kanban.json --repo .` (add `--legacy` for a kanban written before 2026-10-27) and fix every `ERROR`.
