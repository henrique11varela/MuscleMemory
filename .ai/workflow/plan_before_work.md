---
type: Workflow
title: Plan Before Work
description: "Must-follow planning step: write the plan to .plan/<plan>.md and stop; implement only when the user approves it."
tags: [planning, workflow, must-follow]
status: stable
generated:
  by: pi/deepseek-flash
  at: 2026-12-13T22:28:16Z
---

# Plan Before Work

Every task starts with a plan. Planning ends by writing the plan to a file,
not by starting implementation.

## Steps

1. **Investigate** — read the relevant code, docs and this `.ai` bundle.
   Reading and searching need no approval.
2. **Write the plan** — save it to `.plan/<plan>.md` at the repository root,
   where `<plan>` is a short lowercase `snake_case` name for the task (for
   example `.plan/workout_logging.md`). The plan contains:
   - the goal, as you understood it;
   - the files you will create, change or delete, and what changes in each;
   - for production code, the tests you will write first;
   - the `.ai` docs you will update;
   - open questions and assumptions.
3. **Stop** — do not start implementation. Tell the user the path of the plan
   file and wait. The plan file is the only file you write in this step.
4. **Revise or implement** — if the user asks for changes, update the plan
   file and wait again. Implement only after the user explicitly approves the
   plan.
5. **Follow the plan** — if the work needs to depart from the approved plan
   in a meaningful way (new files, a different approach, wider scope), stop,
   update the plan file and get approval again.

## Exceptions

Documentation-only edits, typo fixes and adding a new concept to `.ai/` do not
need a plan file, but they still follow the
[OKF guide](/general-knowledge/open_knowledge_format.md).

Commits have their own confirmation step in the
[Commit Rules](/workflow/commit_rules.md); an approved plan does not replace it.
