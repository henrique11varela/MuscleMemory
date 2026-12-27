---
type: Rule
title: Commit Rules
description: Must-follow rules for commits made by AI agents in this repository, covering message format and user confirmation.
tags: [git, commits, must-follow]
status: stable
generated:
  by: pi/deepseek-flash
  at: 2026-12-13T22:28:16Z
---

# Commit Rules

These rules are **mandatory** for every commit an agent creates.

## Message format

Use a Conventional Commits subject: a type, a colon and a lowercase
imperative summary with no trailing period.

```text
feat: add workout session logging
```

Add a body only when the reason is not obvious from the subject.

## Rules

1. **Never add a commit message trailer.** No `Co-Authored-By:`,
   `Signed-off-by:`, `Generated-by:` or any other `Key: value` footer. The
   message is the subject line plus an optional body, nothing else. If your
   tool adds attribution trailers automatically, disable that in your own
   local tool configuration (never commit tool-specific config).
2. **Never commit without the user's confirmation.** Before running any
   commit, show the user the commits you plan to make: for each one, the
   full message and the files it includes. Commit only after the user
   approves. If they ask for changes, update the plan and confirm again.
3. **Keep `.ai/` in the same commit as the change it describes**, so the
   bundle never drifts from the code.
