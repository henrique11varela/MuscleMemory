# Project

Context for working on this product. Read the overview first, then the concepts
relevant to the task at hand.

## Product

- [Overview](/project/overview.md) — what the app does, who it is for, current
  scope and the decisions still open (stack, hosting, data model).
- [Features](/project/features.md) — registry of what the app does today and
  its status. Updated by every TDD cycle.

## App

- [Stack](/project/stack.md) — Python 3.12, uv, Flask, SQLAlchemy, Jinja +
  vanilla JS PWA, gunicorn in Docker.
- [Architecture](/project/architecture.md) — factory, blueprints, services,
  routes, data flow and the offline behaviour of the service worker.
- [Commands](/project/commands.md) — run, test, maintain data, Docker, env vars.
- [UI Style Guide](/project/style_guide.md) — design tokens, components, inputs,
  accessibility, copy and rules for every future UI change.

## Data

- [Training Domain Model](/project/domain_model.md) — users/accounts, per-user
  scoping, plans (routines), workouts, logged sets, history and personal records
  (SQLAlchemy/SQLite).
- [Exercise Catalogue](/project/exercise_catalogue.md) — the data contract for
  `data/exercises.json`: schema, vocabularies, commands, validation rules and
  what the plan generator may assume.
- [Exercise knowledge base](/references/index.md) — sources, progression
  ladders, home equipment substitutions and the media plan.

## Still to write

- `plan_generator.md` — the rules that turn the catalogue into a weekly plan (M3).
- `pwa.md` — caching strategy and read-only offline limits (writes are online-only).
