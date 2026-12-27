---
type: Workflow
title: TDD Development Loop
description: "Mandatory loop for all production code: write a failing test (red), make it pass minimally (green), refactor, then update the .ai documentation about the app and its features."
tags: [tdd, testing, workflow, must-follow, documentation]
status: stable
generated:
  by: pi/deepseek-flash
  at: 2026-12-13T22:35:00Z
---

# TDD Development Loop

All production code in this repository is written test-first, whatever the
language, framework or build tool. This loop is **mandatory** and has four
steps; a task is not finished until all four are done.

## The loop

1. **Red — write the failing test.**
   - Write one test for one behaviour, at the lowest level that can prove it.
   - Run it and **confirm it fails for the expected reason**. A test that
     passes immediately proves nothing; a test that fails because of a typo in
     the test proves nothing either.
   - Report the failure output (test name and message) before moving on.
2. **Green — implement the minimum.**
   - Write the smallest amount of production code that makes that test pass.
   - Do not add unrequested behaviour, options or abstractions; the next test
     drives those.
   - Run the whole test suite, not just the new test.
3. **Refactor — improve without changing behaviour.**
   - Remove duplication, rename for clarity, split files that grew.
   - Tests must stay green after every refactor step; never change a test's
     meaning to make a refactor pass.
   - Small enough refactors may be skipped when the code is already clean, but
     say so explicitly instead of silently skipping the step.
4. **Document — update `.ai/`.**
   - Update the [feature registry](/project/features.md) for any capability
     added, changed or removed.
   - Update the affected [project concepts](/project/index.md) — domain model,
     architecture, commands, conventions — so they describe the code as it is
     now, not as it was designed.
   - Add an entry to the bundle [log](/log.md) and keep every touched
     folder's `index.md` accurate, per the
     [OKF guide](/general-knowledge/open_knowledge_format.md).

Then repeat for the next behaviour. One behaviour per red/green cycle.

## Rules

- **Never write production code without a failing test first.** This includes
  endpoints, components, data access, migrations with logic and validators.
- **Test behaviour, not implementation.** Assert on observable results, so the
  refactor step is free to change internals.
- **Keep tests deterministic and fast.** No reliance on wall-clock time,
  network, real user data or test ordering; seed random values.
- **Never delete or weaken a test to get green.** If a test is genuinely wrong,
  fix it deliberately, explain why in the response, and keep the behaviour
  covered.
- **Cover the failure paths** — invalid input, empty state, boundary values —
  not just the happy path.
- **No docs drift.** If a change makes a `.ai` concept wrong, fixing it is part
  of the same task, not a follow-up.

## Exceptions

Documentation, diagrams, configuration, styling-only changes and throwaway
data scripts need no tests. The **Document** step still applies whenever user
visible behaviour changes.

## Example cycle

```text
Red      test: create_workout_requires_a_name -> fails: 500, expected 422
Green    fix: validate the name before persisting -> suite green
Refactor extract shared validation into one module -> suite still green
Document add row to .ai/project/features.md, note endpoint in
         .ai/project/architecture.md, log entry added
```

Commits follow the [Commit Rules](/workflow/commit_rules.md); planning follows
[Plan Before Work](/workflow/plan_before_work.md).
