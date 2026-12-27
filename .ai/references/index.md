# Exercise Catalogue

AI-facing documentation for the exercise dataset that will feed the workout
plan generator. Read the [data contract](/project/exercise_catalogue.md) before
editing data, and the [source registry](/references/sources.md) before adding a
source.

## Collections

- [Sources](/references/sources.md) — every site and dataset used, with licence
  and robots/ToS status (**allowed / link-only / do-not-fetch**).
- [Home Training Sources](/references/home_training_sources.md) — programs,
  libraries and mobility resources for training at home.
- [Calisthenics Sources](/references/calisthenics_sources.md) — beginner
  programs, technique channels, skill progressions, communities and books.
- [Progression Ladders](/references/progression_ladders.md) — how each movement
  family advances, and which catalogue ids form the ladder.
- [Home Equipment Substitutions](/references/home_equipment_substitutions.md) —
  what to swap when a bar, bench, ring or bell is missing.
- [Exercise Media Plan](/references/exercise_media_plan.md) — the original
  two-frame SVG diagrams that now illustrate every exercise, plus how to
  improve them or add photos later.

## Data

- [`data/exercises.json`](../../data/exercises.json) — the curated catalogue
  (204 exercises), generated from [`data/parts/`](../../data/parts).
- [`data/exercises_base.json`](../../data/exercises_base.json) — 887 exercise
  rows from the public-domain free-exercise-db, used as a searchable long tail.
- [`data/vocab.json`](../../data/vocab.json) — the closed vocabularies.
- [`data/sources.json`](../../data/sources.json) — machine-readable registry
  that `data/exercises.json` cites by id.
- [`media/diagrams/`](../../media/diagrams) — one start/end SVG per exercise
  (204 files, CC0, generated).
- [`data/diagrams.json`](../../data/diagrams.json) — exercise → pose variant map.

## Tools

```bash
uv run python .ai/tools/exercise_search.py "pull-up progression"     # what do we have
uv run python .ai/tools/exercise_search.py --muscle chest --home-only
uv run python .ai/tools/validate_exercises.py                        # must pass before commit
uv run python .ai/tools/build_catalogue.py                           # parts -> exercises.json
uv run python .ai/tools/render_diagrams.py                           # poses -> media/diagrams
uv run python .ai/tools/render_diagrams.py --check                   # fail if a diagram is missing
```
