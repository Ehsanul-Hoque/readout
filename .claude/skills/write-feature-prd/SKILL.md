---
name: write-feature-prd
description: Create a PRD for a feature through user interview, codebase exploration, and module design, then save it in a markdown file. It should be ideally called after the superpowers:brainstorming skill.
user-invocable: false
---

> Inspired by [Matt Pocock's skills](https://www.skills.sh/mattpocock/skills), modified for this project.

This skill will be invoked when the user wants to create a PRD. You may skip steps if you don't consider them necessary.

1. Read `idea.md` from the feature folder to understand the initial concept and any requirements the user has already described.

2. Explore the repo to verify their assertions and understand the current state of the codebase.

3. If any open questions remain that were not resolved in a prior brainstorming session, ask them one at a time. Skip this step if there are no remaining gaps.

4. Sketch out the major modules/packages you will need to build or modify to complete the implementation. Actively look for opportunities to extract deep modules/packages that can be tested in isolation.

   A deep module (as opposed to a shallow module) is one which encapsulates a lot of functionality in a simple, testable interface which rarely changes.

   Check with the user that these modules match their expectations. Check with the user which modules they want tests written for.

5. Once you have a complete understanding of the problem and solution, use the template below to write the PRD. The PRD should be saved in the `prd.md` file in the relevant feature folder (inside `.claude/features`).

   <prd-template>

   ## Problem Statement

   The problem that the user is facing, from the user's perspective.

   ## Solution

   The solution to the problem, from the user's perspective.

   ## User Stories

   A LONG, numbered list of user stories. Each user story should be in the format of:

   1. As an <actor>, I want a <feature>, so that <benefit>

   <user-story-example>
   1. As a mobile bank customer, I want to see balance on my accounts, so that I can make better informed decisions about my spending
   </user-story-example>

   This list of user stories should be extremely extensive and cover all aspects of the feature.

   ## Implementation Decisions

   A list of implementation decisions that were made. This can include:

   - The modules/packages that will be built/modified
   - The interfaces of those modules/packages that will be modified
   - Technical clarifications from the developer
   - Architectural decisions
   - Schema changes
   - API contracts
   - Specific interactions
   - Constraints
   - Edge cases

   Do NOT include specific file paths or code snippets. They may end up being outdated very quickly.

   ## Testing Decisions

   A list of testing decisions that were made. Include:

   - A description of what makes a good test (only test external behavior, not implementation details)
   - Which modules will be tested
   - Prior art for the tests (i.e. similar types of tests in the codebase)

   ## Out of Scope

   A description of the things that are out of scope for this PRD.

   ## Further Notes

   Any further notes about the feature.

   </prd-template>
