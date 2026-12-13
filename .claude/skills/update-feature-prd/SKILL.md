---
name: update-feature-prd
description: Surgically amend an existing feature PRD with a scope change captured during /update-feature. Appends new user stories, decisions, and an Update Log entry without rewriting existing content.
user-invocable: false
---

> Inspired by [Matt Pocock's skills](https://www.skills.sh/mattpocock/skills), modified for this project.

This skill amends an existing `prd.md` for a feature whose scope has changed mid-stream or post-implementation. It is invoked by `/update-feature`. You may skip steps if not necessary.

## Principles

- **Surgical edits, not rewrites.** Existing user stories, decisions, and notes are preserved verbatim. New content is appended to the relevant sections.
- **No history loss.** Every removed or modified scope element gets logged in the new `## Update Log` entry. A reader scanning the PRD top-to-bottom sees the original scope first, then the deltas.
- **Idempotent.** If the latest `## Update Log` entry already captures this exact change, do nothing.

## Steps

1. Read existing `prd.md` and reconstruct the change request from the conversation context (the user's plain-prose request plus any clarifications from the prior brainstorming conversation).

2. Confirm the change is not already in `prd.md`'s `## Update Log` section. If the latest entry matches the current request, stop and tell the user "PRD already reflects this change — skipping."

3. Apply surgical edits to existing sections:
   - **User Stories** — add new numbered entries, continuing the existing numbering. Do not renumber or rewrite existing stories.
   - **Implementation Decisions** — append new bullets under existing decisions for new modules, interfaces, schema changes, or constraints introduced by the amendment.
   - **Testing Decisions** — append new bullets covering tests for the amended scope.
   - **Out of Scope** — move items that no longer apply here. Each moved item gets a parenthetical note: `(previously planned, removed on [YYYY-MM-DD] because <reason>)`.

4. Append (or extend) a `## Update Log` section at the bottom of `prd.md`. Use this exact format:

   ```
   ## Update Log

   ### [YYYY-MM-DD] <one-line title of the change>
   - **Why:** <reason from user / brainstorming outcomes>
   - **What changed:** <bullet list of PRD sections that were amended, e.g. "added user stories 14-17", "appended new bullet under Implementation Decisions about long-press handler">
   - **Superseded items:** <list of kanban ids whose scope was modified or invalidated, or "none">
   ```

   If the section already exists, append a new `### [YYYY-MM-DD] ...` entry below the previous ones. Do not modify earlier entries.

5. Confirm with the user that the amended PRD captures their intent before treating the update as final. Show them the diff in conversation if helpful.

## Notes

- Do NOT rewrite the **Problem Statement**, **Solution**, or **Further Notes** sections unless the user explicitly says the original framing is wrong. Even then, prefer to extend rather than replace.
- Do NOT include specific file paths or code snippets in the PRD — they may end up outdated.
- The `## Update Log` section is the source of truth for "what changed since initial PRD." `/update-feature` Phase 3 reads it to decide which items to append to the kanban.
