---
type: Skill
title: Search Exercises
description: Answer questions about exercises, muscles, progressions and home alternatives from the curated catalogue instead of guessing.
trigger: The user asks about an exercise, a muscle group, a progression or regression, home equipment alternatives, or "what do we have on X" for training.
tags: [exercise, catalogue, search, skill]
status: stable
generated:
  by: pi/deepseek-flash
  at: 2026-12-13T23:45:00Z
---

# Search Exercises

The catalogue is authoritative. Do not answer training questions from memory
when an entry covers it, and never invent an exercise, URL or progression.

## Steps

1. **Search the catalogue.**
   ```bash
   uv run python .ai/tools/exercise_search.py "<the user's terms>"
   ```
   Narrow with `--muscle`, `--equipment bodyweight`, `--pattern`, `--level`,
   `--home-only`, `--curated-only`. Use `--any` when the user mixes several
   concepts, and `--json` when you need to process the results.
2. **Widen once if needed.** No match → retry with a broader term or with
   `--include-base` to search the 887-row public-domain long tail. Results
   from the base have `curated: false`: summary only, no authored coaching.
3. **Open the entry.** Read the matching part in
   [`data/parts/`](../../data/parts) for cues, mistakes, sets and ladder links.
   For the wider chain, read
   [Progression Ladders](/references/progression_ladders.md).
4. **Answer from the catalogue.** Cite the exercise id and its ladder position.
   `media` is ordered photos first, diagram last; link `media[0]` when the user
   asks *how* to do the movement, and mention the diagram only when there is no
   photo. Add a source link only when the
   user asks where to read more, and only from
   [Sources](/references/sources.md) — never a `do-not-fetch` site's text.
5. **Say what is missing.** If nothing covers the request, say so and offer to
   add an entry (needs an authored cue set) rather than filling the gap with
   generic advice.
6. **Keep data and docs in sync.** Any new or edited exercise: rebuild
   (`.ai/tools/build_catalogue.py`), validate (`.ai/tools/validate_exercises.py`),
   update the ladders page if the chain changed, and add a [log](/log.md) entry.

## Rules

- Only `data/exercises.json` counts as catalogue knowledge; scratch files in
  `tmp/` are not.
- Prescriptions come from the entry's `sets` block. Do not invent rep schemes.
- Prefer regressions over "just try harder" when the user cannot do a movement.
- Respect equipment the user actually owns; use
  [Home Equipment Substitutions](/references/home_equipment_substitutions.md).
