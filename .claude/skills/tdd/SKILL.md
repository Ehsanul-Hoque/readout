---
name: tdd
description: Test-driven development with red-green-refactor loop. Use when user wants to build features or fix bugs using TDD, mentions "red-green-refactor", wants integration tests, or asks for test-first development.
---

> Inspired by [Matt Pocock's skills](https://www.skills.sh/mattpocock/skills), modified for this project.

# Test-Driven Development

## Philosophy

**Core principle**: Tests should verify behavior through public interfaces, not implementation details. Code can change entirely; tests shouldn't.

**Good tests** are integration-style: they exercise real code paths through public APIs. They describe _what_ the system does, not _how_ it does it. A good test reads like a specification - "user can check out with valid cart" tells you exactly what capability exists. These tests survive refactors because they don't care about internal structure.

**Bad tests** are coupled to implementation. They mock internal collaborators, test private methods, or verify through external means (like querying a database directly instead of using the interface). The warning sign: your test breaks when you refactor, but behavior hasn't changed. If you rename an internal function and tests fail, those tests were testing implementation, not behavior.

See [tests.md](tests.md) for examples and [mocking.md](mocking.md) for mocking guidelines.

## Anti-Pattern: Horizontal Slices

**DO NOT write all tests first, then all implementation.** This is "horizontal slicing" - treating RED as "write all tests" and GREEN as "write all code."

This produces **crap tests**:

- Tests written in bulk test _imagined_ behavior, not _actual_ behavior
- You end up testing the _shape_ of things (data structures, function signatures) rather than user-facing behavior
- Tests become insensitive to real changes - they pass when behavior breaks, fail when behavior is fine
- You outrun your headlights, committing to test structure before understanding the implementation

**Correct approach**: Vertical slices via tracer bullets. One test → one implementation → repeat. Each test responds to what you learned from the previous cycle. Because you just wrote the code, you know exactly what behavior matters and how to verify it.

```
WRONG (horizontal):
  RED:   test1, test2, test3, test4, test5
  GREEN: impl1, impl2, impl3, impl4, impl5

RIGHT (vertical):
  RED→GREEN: test1→impl1
  RED→GREEN: test2→impl2
  RED→GREEN: test3→impl3
  ...
```

## Workflow

### 1. Planning

Before writing any code:

- [ ] Confirm with user what interface changes are needed
- [ ] Confirm with user which behaviors to test (prioritize)
- [ ] Identify opportunities for [deep modules](deep-modules.md) (small interface, deep implementation)
- [ ] Design interfaces for [testability](interface-design.md)
- [ ] List the behaviors to test (not implementation steps)
- [ ] Get user approval on the plan

Ask: "What should the public interface look like? Which behaviors are most important to test?"

**You can't test everything.** Confirm with the user exactly which behaviors matter most. Focus testing effort on critical paths and complex logic, not every possible edge case.

### 2. Tracer Bullet

Write ONE test that confirms ONE thing about the system:

```
STUB:  Declare the API the test calls, returning a wrong-but-typed answer → it compiles
RED:   Write test for first behavior → test FAILS ON AN ASSERTION
GREEN: Replace the stub's body with minimal code to pass → test passes
```

This is your tracer bullet - proves the path works end-to-end.

### RED must fail on behaviour, never on compilation

A test that does not compile is not RED — it proves nothing about the behaviour, and every test in
the file is blocked with it. So before (or with) the test, write a **stub** of the API it calls:
the real signature and types, with a body that returns a deliberately wrong answer —
`Outcome.Ok(0L)`, `emptyList()`, `""`, `ViewerPosition.Close`, `this`, `false`. Then run it and read
the failure: it must be an assertion naming the behaviour (`expected:<Ok(3)> but was:<Ok(0)>`), not
`Unresolved reference`. GREEN replaces the stub's **body**, keeping its signature.

- Pick the stub's answer so the test can fail. A stub that happens to return the right value for a
  case makes that case pass on RED — e.g. an empty-list stub "passes" an absence check over the
  list, a `Close` stub "passes" the close case.
- **A case that passes against the stub has proved nothing yet.** Note it, and make the
  mutation check after GREEN break exactly that case. If no mutation can, the test does not
  discriminate.
- A new SQL query, an expect/actual or a new file the test needs is part of the stub step: add the
  declaration so the test compiles, leave the behaviour wrong.

### 3. Incremental Loop

For each remaining behavior:

```
STUB:  Declare any new API the next test calls (wrong-but-typed body)
RED:   Write next test → fails on an assertion
GREEN: Minimal code to pass → passes
```

Rules:

- One test at a time — or one **slice**: a small group of tests for one rule (e.g. "the start
  rules", "following a changed list", "the delete copy"), RED together, GREEN together. Never the
  whole item's tests at once.
- Only enough code to pass current test
- Don't anticipate future tests
- Keep tests focused on observable behavior
- Read every RED: the failing names must be the ones the slice is about, for the reason it is about.

### 4. Refactor

After all tests pass, look for [refactor candidates](refactoring.md):

- [ ] Extract duplication
- [ ] Deepen modules (move complexity behind simple interfaces)
- [ ] Apply SOLID principles where natural
- [ ] Consider what new code reveals about existing code
- [ ] Run tests after each refactor step

**Never refactor while RED.** Get to GREEN first.

## Mutation Check

After GREEN, prove the tests discriminate: break the code on purpose and confirm a test fails. Don't do it
with ad-hoc edits; write a spec and run the mutation script for the code's side of the repo:
`.claude/scripts/mutate-python.py` for `backend/` (runs pytest) and `.claude/scripts/mutate-android.py`
for `android/` (runs the `:app` JVM unit tests). Each places each mutation by line and anchor, runs the
tests, restores every file and proves the restore byte for byte:

```
python3 -I .claude/scripts/mutate-python.py .claude/features/<feature>/mutations/<ITEM-ID>.json --dry-run
python3 -I .claude/scripts/mutate-python.py .claude/features/<feature>/mutations/<ITEM-ID>.json
```

Keep the spec in the feature's `mutations/` folder, named after the kanban item, so the evidence stays
with the work. A mutation that SURVIVES is either a missing test (add the case, run again) or a change
that genuinely can't matter (say why in progress.md and in the code comment, if one claims otherwise).
Every case that passed against the stub must be broken by at least one mutation. Line numbers drift as later
items add code; the script follows an anchor that moved (its only occurrence, or the one nearest the
old line) and says so — check with `--dry-run`, then `--update` writes the new lines back. If an item
changes the anchored code itself, update the mutation's `old` text by hand. A mutant that crashes
every test (e.g. an invalid regex group) proves nothing about the tests: replace it with one that changes
behaviour.

## Checklist Per Cycle

```
[ ] A stub made the test compile; RED failed on an assertion, not a compile error
[ ] Any case that passed against the stub is noted, and a mutation later breaks it
[ ] Test describes behavior, not implementation
[ ] Test uses public interface only
[ ] Test would survive internal refactor
[ ] Code is minimal for this test
[ ] No speculative features added
```
