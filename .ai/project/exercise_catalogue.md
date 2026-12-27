---
type: Data Contract
title: Exercise Catalogue Data Contract
description: Schema, vocabularies, commands and rules for data/exercises.json, the dataset the workout plan generator will consume.
tags: [data, schema, catalogue, contract]
resource: /references/index.md
status: stable
generated:
  by: pi/deepseek-flash
  at: 2026-12-13T23:40:00Z
---

# Exercise Catalogue Data Contract

`data/exercises.json` is the **only** source the plan generator may read for
exercises. It is generated from [`data/parts/`](../../data/parts) and validated
on every change.

## Pipeline

```bash
uv run python .ai/tools/build_catalogue.py      # parts + media_map -> data/exercises.json
uv run python .ai/tools/validate_exercises.py   # must print OK
uv run python .ai/tools/render_diagrams.py      # poses -> media/diagrams/<id>.svg
uv run python .ai/tools/exercise_search.py "squat"   # human/agent lookup
```

| File | Role |
|---|---|
| `data/parts/*.json` | Hand-authored source, one movement per line, grouped by theme |
| `data/exercises.json` | Generated, sorted by `pattern` then `name` — never edit by hand |
| `data/vocab.json` | Closed vocabularies; the validator enforces them |
| `data/sources.json` | Source registry ids that entries may cite |
| `custom_exercises` (SQLite) | User-created exercises merged into app search/pickers (not part of `data/exercises.json`) |
| `data/exercises_base.json` | Public-domain reference dataset, searchable long tail only |
| `data/diagrams.json` | exercise id -> diagram pose variant |
| `media/diagrams/*.svg` | generated start/end diagrams, one per exercise (CC0) |
| `media/gifs/<id>.gif` | one animated GIF per exercise, 204 files (~114 MB) |
| `media/photos/<id>/` | vendored photos for all 204 exercises, 272 files (~24 MB) |
| `data/media_map.json` | exercises with photos, licence + attribution per file |

## Entry schema

| Field | Type | Rules |
|---|---|---|
| `id` | string | `snake_case`, unique across parts |
| `name` | string | Human name, Title Case |
| `pattern` | enum | see vocab; drives the plan generator's movement coverage |
| `primaryMuscles`, `secondaryMuscles` | string[] | vocabulary values only |
| `equipment` | string[] | `[]` means bodyweight |
| `homeFriendly` | bool | must be `true` when `equipment` is empty |
| `unilateral` | bool | true when one side works at a time |
| `level` | enum | `beginner` / `intermediate` / `advanced` |
| `mechanics` | enum | `compound` / `isolation` / `static` |
| `cues` | string[] | at least 2 original sentences, each ≥10 characters |
| `commonMistakes` | string[] | at least 1 |
| `regressions`, `progressions` | string[] | must resolve to another entry id or a base-dataset id; never self-referencing |
| `sets` | object | keys from `set_schemes`, values like `"3x8-12"` |
| `safety` | string[] | may be empty |
| `tags` | string[] | `snake_case` |
| `sources` | string[] | ids from `data/sources.json` |
| `tracking` | enum | `weight_reps` (default), `reps`, `duration`, `distance` — how sets are logged and counted; validated by the tools |
| `curated` | bool | `true` for authored entries, `false` for imported rows |
| `media` | object[] | **GIF first, photos then, diagram last.** The animated GIF (`media/gifs/<id>.gif`) comes first, then local photo paths (`media/photos/<id>/start.jpg`, `…`), all from `data/media_map.json` with `page` and `original_url` provenance; the diagram (`media/diagrams/<id>.svg`, CC0) is always present as the offline fallback |

## Vocabularies (`data/vocab.json`)

- **patterns** — `horizontal_push`, `vertical_push`, `horizontal_pull`,
  `vertical_pull`, `squat`, `hinge`, `lunge`, `carry`, `core`, `mobility`,
  `conditioning`, `skill`, `accessory`.
- **levels** — `beginner`, `intermediate`, `advanced`.
- **mechanics** — `compound`, `isolation`, `static`.
- **equipment** — `pull_up_bar`, `rings`, `dip_bars`, `resistance_band`,
  `dumbbell`, `kettlebell`, `barbell`, `bench`, `chair`, `wall`, `ab_wheel`,
  `jump_rope`, `mat`, `step`.
- **set_schemes** — `hypertrophy`, `strength`, `endurance`, `skill`,
  `conditioning`, `mobility`.
- **muscles** — 25 anatomical values (add to the list, never invent inline).

## Current contents

| Measure | Value |
|---|---|
| Exercises | 204 curated |
| Bodyweight | 66 |
| Home-friendly | 192 |
| Levels | 107 beginner · 58 intermediate · 39 advanced |
| Diagrams | 204 start/end SVGs, generated, CC0 |
| Photos | 204 exercises: 110 exact personal-use photos (44 online sources), 39 Wikimedia Commons CC/PD photos, 132 free-exercise-db unverified-upstream photos, no variation-photo reuse |
| GIFs | 204 animated GIFs (one per exercise, from YouTube videos, personal use only) |
| Largest families | core 28, horizontal push 22, accessory 20, mobility 20 |

## Rules for adding an exercise

1. Add it to the matching part in `data/parts/` (new movement family → new part).
2. Write cues and mistakes in **your own words**; never paste text from a
   `link-only`, `do-not-fetch` or `personal_use` text source
   ([Sources](/references/sources.md)).
3. Wire it into the ladders with `regressions`/`progressions` and update
   [Progression Ladders](/references/progression_ladders.md).
4. Rebuild, validate, then update [Features](/project/features.md) and the
   [log](/log.md).
5. If it changes the vocabularies, update `vocab.json` **and** this page.

## What the plan generator may assume

- Every `pattern` is represented by at least one `beginner` and one
  `advanced` option, so a plan never dead-ends.
- Every non-root exercise has a regression; walk `regressions` until one is
  reachable to build a fallback.
- `sets` gives a starting prescription per goal; the generator may scale sets
  but not invent rep ranges.
- `homeFriendly: true` plus `equipment` lets it filter a plan to the kit the
  user actually owns.
