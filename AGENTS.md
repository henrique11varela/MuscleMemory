# Agent Instructions

These instructions apply to every AI coding agent, whatever the tool. Do not
add tool-specific instruction or configuration files to the repository; this
file and [`.ai/`](.ai/index.md) are the single source of truth for agent
guidance.

Project knowledge for agents lives in [`.ai/`](.ai/index.md), an
[Open Knowledge Format](.ai/general-knowledge/open_knowledge_format.md) bundle.
Everything written to `.ai/` must follow OKF.

## Must follow

Read and apply every rule in [`.ai/workflow/`](.ai/workflow/index.md) before
starting work:

- [Plan Before Work](.ai/workflow/plan_before_work.md) — write the plan (goal,
  files, tests, docs, open questions) to `.plan/<plan>.md` instead of starting
  implementation; implement only after the user approves it, and re-confirm if
  the plan changes.
- [Commit Rules](.ai/workflow/commit_rules.md) — use Conventional Commits,
  never add commit message trailers, and never commit without first showing
  the planned commits and getting the user's confirmation.
- [TDD Development Loop](.ai/workflow/tdd_development_loop.md) — **mandatory
  for all production code**: write the failing test first (red), confirm it
  fails for the right reason, implement the minimum (green), refactor with the
  suite green, then update the `.ai` documentation about the app and its
  features ([feature registry](.ai/project/features.md), affected project
  concepts and the [log](.ai/log.md)). A change that makes a `.ai` concept
  wrong is not finished until that concept is fixed.
- **Always use `uv`** — every app run and every test goes through uv:
  `uv run main.py` and `uv run pytest` (which runs both `tests/` and
  `.ai/tools/tests/`). Never invoke a bare `python`, `python3` or `.venv/bin/python`
  for app runs or tests. Maintenance scripts are also run as
  `uv run python .ai/tools/<script>.py`.
- **Vendor- and language-agnostic** — keep `.ai/` rules independent of
  programming language, framework, agent vendor and build tool. Never create
  files or rules aimed at one specific agent, vendor or stack.

## Documentation

- Every AI-facing document is an OKF concept under `.ai/`; read the
  [OKF guide](.ai/general-knowledge/open_knowledge_format.md) before editing
  anything there.
- When you add, rename or remove a concept, update that folder's `index.md` and
  add an entry to [`.ai/log.md`](.ai/log.md).
- Human-facing documentation (setup, features, usage) goes in
  [`README.md`](README.md), not in `.ai/`.

## Skills

Reusable procedures live in [`.ai/skills/`](.ai/skills/index.md). Each skill has
a `trigger` in its frontmatter; when a request matches it, follow that skill's
steps instead of improvising.

- [Prepare Commits](.ai/skills/prepare_commits.md) — use when asked to commit
  or to prepare commits.

## Project context

Read [`.ai/project/index.md`](.ai/project/index.md) before changing code: it
holds the product scope, the feature registry, the exercise data contract and
conventions. Parts of it are still `draft` — if something is marked as
undecided, ask the user instead of assuming.

The exercise knowledge base lives in [`.ai/references/`](.ai/references/index.md)
and in `data/`. Answer training questions from it:

```bash
uv sync                                    # app dependencies (Python 3.12 locked)
uv run pytest                              # app tests — must pass
uv run main.py                             # local server on 127.0.0.1:8000
uv run python .ai/tools/exercise_search.py "pull-up progression"
uv run python .ai/tools/validate_exercises.py       # must pass before any data commit
uv run python .ai/tools/render_diagrams.py          # regenerate media/diagrams after pose edits
uv run python .ai/tools/render_diagrams.py --check  # every exercise must keep a diagram
```

Exercise media is ordered **photos first, diagram last**, and every path is
local: `media/photos/<id>/start.jpg` (vendored by `.ai/tools/fetch_photos.py`) then
`media/diagrams/<id>.svg`. No image may be loaded from a third-party host at
runtime. Add a photo only from a source in the
[source registry](.ai/references/sources.md), record its licence and attribution,
and keep the CC0 diagram as the final item. The free-exercise-db photos are
flagged `unverified-upstream`: personal use only, and they must be replaced
before the app is published. See
[the media plan](.ai/references/exercise_media_plan.md).

Never fetch or copy from a source marked **do-not-fetch** in the
[source registry](.ai/references/sources.md).
