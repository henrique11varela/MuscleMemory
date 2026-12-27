---
type: Skill
title: Prepare Commits
description: Turn the current working tree into a small set of Conventional Commits, and commit them only after the user confirms.
trigger: The user asks to commit, to prepare commits, or to split the current work into commits.
tags: [git, commits, skill]
status: stable
generated:
  by: pi/deepseek-flash
  at: 2026-12-13T22:40:00Z
---

# Prepare Commits

Implements the [Commit Rules](/workflow/commit_rules.md). Use this skill
whenever the user asks for commits; do not invent commit messages ad hoc.

## Steps

1. **Inspect the working tree.**
   ```bash
   git status --short
   git diff                 # unstaged changes
   git diff --cached        # staged changes
   ```
   Read the actual diffs; never guess what changed from file names alone.
2. **Check for things that must not be committed.** Secrets (`.env`, keys,
   tokens), local databases, binaries, build output and editor noise. If any
   are present, tell the user and skip them; the
   [`.gitignore`](../../.gitignore) should cover them, so propose an entry
   instead of committing the file.
3. **Group by concern, not by file.** One commit per logical change: a
   feature, a fix, a refactor, a docs update. Docs written for a change stay in
   the same commit as that change, `.ai/` included.
4. **Write the messages.** Conventional Commits subject, lowercase imperative,
   no trailing period; a body only when the reason is not obvious.
   ```text
   feat: add workout session logging
   fix: reject empty routine name
   docs: document the tdd loop
   ```
5. **Show the plan and stop.** Present a list where each entry has the full
   message and the files it contains. Ask for approval. **Run no commit yet.**
6. **Commit after approval only.** Stage precisely, then commit:
   ```bash
   git add <paths for this commit>
   git commit -m "feat: add workout session logging"
   ```
   Use `git add -p` when one file holds changes belonging to two commits.
7. **Verify and report.** Re-run `git status --short` and `git log --oneline -n <count>`
   so the user sees the result, and state anything intentionally left
   uncommitted.

## Rules

- **No trailers of any kind** — no `Co-Authored-By:`, `Signed-off-by:`,
  `Generated-by:`. If your tool adds them automatically, disable that locally.
- **No history rewriting** — no `--amend`, `rebase`, `reset --hard`, `push
  --force` or tag moves unless the user asks for exactly that in this turn.
- **No pushing** unless the user asks; that is a separate confirmation.
- **Never split a change that only passes its tests as a whole** into commits
  that leave the suite red, unless the user accepts intermediate red commits.
- **Approval is per plan.** If the user changes the grouping or a message,
  show the full corrected plan again before committing.
