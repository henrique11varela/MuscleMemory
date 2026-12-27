---
type: Domain Model
title: Training Domain Model
description: Plans (routines), workouts (sessions), logged sets, history and personal records persisted in SQLite.
tags: [domain, data-model, plans, workouts, sqlalchemy]
status: stable
generated:
  by: pi/deepseek-flash
  at: 2026-12-18T15:20:00Z
---

# Training Domain Model

Persistence for the Hevy-style training loop: build a **Plan** (routine), start
a **Workout** (session) from it, log **Sets**, finish, and review history and
personal records. Every row below is **owned by one User** and invisible to
other accounts (see Rules → per-user scoping). Models live in `app/models.py` on the existing SQLAlchemy
`Base`; tables are created at startup with `Base.metadata.create_all` (no
migration tool yet). Weights are stored in **kg** (nullable = bodyweight or
unloaded); timestamps are naive UTC in SQLite and serialized with a trailing
`Z`. Exercise ids are catalogue ids (see the
[data contract](/project/exercise_catalogue.md)) and are validated against the
loaded catalogue on every write.

## Entities

```text
User 1─* Plan / Workout / Program / CustomExercise / ExerciseFavorite /
         Measurement / Setting
Plan 1─* PlanExercise 1─* PlanSet
Workout 1─* WorkoutExercise 1─* WorkoutSet
Program 1─* ProgramDay
Workout.plan_id ──▶ Plan (nullable; SET NULL when the plan is deleted)
```

| Entity | Table | Fields | Notes |
|---|---|---|---|
| User | `users` | `id`, `username` (lowercase unique 3–40 `[a-z0-9._-]`), `password_hash` (werkzeug, never plaintext), `is_admin`, `created_at` | Username + password only, no email. First account is admin; `/setup` claims the legacy placeholder `owner` or creates a fresh admin. Admin manages members on `/users` (create, reset password, delete cascade). Placeholder hash `!unusable` can never authenticate. |
| Plan | `plans` | `id`, `user_id`, `name` (1–80 chars), `notes`, `created_at`, `updated_at` | A routine template owned by one user. Duplicating copies exercises and target sets (`"<name> copy"`). |
| PlanExercise | `plan_exercises` | `id`, `plan_id`, `exercise_id`, `position`, `rest_seconds` (default 90), `notes`, `tracking`, `superset_group` nullable | Ordered; positions renumbered 0..n-1 after remove/move; `superset_group` groups consecutive exercises (A1/A2 labels derived). |
| PlanSet | `plan_sets` | `id`, `plan_exercise_id`, `position`, `reps_min`, `reps_max`, `weight`, `per_side`, `set_type`, `rpe` nullable | Per-set target: `reps_min ≥ 1`, `reps_max ≥ reps_min`, `weight` null or ≥ 0; `set_type` in `normal/warmup/drop/failure/amrap`; `reps_min/max` are reps, seconds or metres depending on the exercise `tracking`. Adding an exercise prefills from the catalogue `hypertrophy` prescription (fallback 3x8-12). |
| Workout | `workouts` | `id`, `user_id`, `plan_id` nullable, `program_day_id` nullable, `name`, `started_at`, `finished_at` nullable, `notes`, `client_id` nullable | `finished_at IS NULL` means **active**. Only one active workout at a time (conflict → 409). `client_id` makes retried creates idempotent. Finished workouts are editable (edit mode recalculates stats/PRs). |
| WorkoutExercise | `workout_exercises` | `id`, `workout_id`, `exercise_id`, `position`, `rest_seconds`, `notes`, `tracking`, `superset_group` nullable | Copied from the plan or added from the catalogue/workout picker; replace/swap keeps logged sets; `tracking` snapshots the exercise mode. |
| WorkoutSet | `workout_sets` | `id`, `workout_exercise_id`, `position`, `weight`, `reps`, `duration_seconds`, `distance_m`, `target_reps_min`, `target_reps_max`, `per_side`, `completed`, `rpe`, `set_type`, `client_id` nullable | Starts unchecked; required metric to complete depends on tracking (`reps` for weight_reps/reps, `duration_seconds` for duration, `distance_m` for distance); `set_type` warm-up sets are excluded from stats, history and PRs; `client_id` idempotent creates. |
| CustomExercise | `custom_exercises` | `id`, `user_id`, `slug` (unique per user), `name`, `pattern`, `primary_muscles`, `secondary_muscles`, `equipment`, `tracking`, `level`, `mechanics`, `instructions`, `notes`, `archived`, timestamps | User-created exercises exposed with public id `custom_<slug>` and merged into app search/pickers; archive (never hard delete) keeps history intact. |
| ExerciseFavorite | `exercise_favorites` | `id`, `user_id`, `exercise_id` (unique per user), `created_at` | Starred catalogue or custom exercises; filter in catalogue. |
| Measurement | `measurements` | `id`, `user_id`, `date`, `weight_kg`, `body_fat_pct`, `neck`, `shoulders`, `chest`, `waist`, `hips`, `biceps_l/r`, `forearms_l/r`, `thighs_l/r`, `calves_l/r`, `note`, `client_id`, timestamps | All fields optional; weight stored canonical kg; date YYYY-MM-DD; idempotent client id. |
| Setting | `settings` | `user_id` + `key` (composite PK), `value` (JSON text) | Per-user settings. Keys: `units` (always `kg`, legacy `lb` falls back to kg), `theme` (system/light/dark), `default_rest_seconds`, `auto_start_rest`, `sound`, `vibration`, `weekly_goal`, `week_start`, `bar_weight`, `plates`, `onboarding_done`. |
| Program | `programs` | `id`, `user_id`, `name`, `notes`, `goal`, `weeks`, `days_per_week`, `start_date` nullable, `schedule_days` JSON nullable, timestamps | Multi-week program; days form a weeks × days grid. `schedule_days` is a sorted weekday list (0=Mon..6=Sun); null keeps legacy consecutive dates. New programs default to evenly spaced weekdays (`1→[0]`, `2→[0,3]`, `3→[0,2,4]`, `4→[0,1,3,4]`, 5–7 weekday order). |
| ProgramDay | `program_days` | `id`, `program_id`, `week_index`, `day_index`, `plan_id` nullable, `title`, `override_date` nullable, `skipped` bool | References a routine. Scheduled date = `override_date` if set, else (`schedule_days` ? Monday of start week + week×7 + weekday : legacy start_date + week×7 + day_index). Planned day is complete when a finished workout links to it (`workouts.program_day_id`) OR a matching-plan finished workout happened on the scheduled date; skipped days are shown skipped and start is hidden. |

## Rules

- **Per-user scoping (default deny)**: `Owned` models (`Plan`, `Workout`,
  `Program`, `CustomExercise`, `ExerciseFavorite`, `Measurement`) carry
  `user_id`; `Setting` has `user_id` in its composite PK; children
  (`PlanExercise`, `PlanSet`, `WorkoutExercise`, `WorkoutSet`, `ProgramDay`)
  inherit ownership through their parent FK. `app/services/scope.py` binds the
  account on the SQLAlchemy session (done per request from the login session)
  and enforces it in ORM events: every SELECT/UPDATE/DELETE touching an owned
  table gets `with_loader_criteria` filtered to the bound user, and
  `before_flush` stamps `user_id` on new rows. A session with no bound user
  raises `ScopeError` for owned tables (fail closed); only privileged internals
  (`scope.system_access`, used by admin account deletion) bypass it. Unbound
  sessions can still read `users` for login/setup. Cross-user references
  (`plan_id`, `program_day_id`) are treated as not found (404/422).
- **Per-user uniques**: favorites unique on `(user_id, exercise_id)`, custom
  exercise slugs unique on `(user_id, slug)` (two members can both have
  `custom_sled_push`; resolution is scoped per user). Settings are independent
  per member, including `onboarding_done` and starter-plan seeding.
- **Finished workouts stay editable**: after `finish_workout` sets
  `finished_at`, the workout name/notes/timestamps, its exercises and its sets
  remain editable (edit mode); stats, history and PRs are recalculated from
  current data. Calling `finish` again is a conflict.
- **One active workout**: starting a plan or an empty workout while another is
  active is a conflict; the API returns the `active_id` and pages redirect to
  the active workout; `client_id` makes retried starts idempotent.
- **Set types**: `normal`, `warmup`, `drop`, `failure`, `amrap`; **warm-up sets
  are excluded** from volume, set counts, history and PRs.
- **Tracking modes**: `weight_reps` (default), `reps`, `duration`, `distance`
  stored on catalogue entries and snapshotted on plan/workout exercises; set
  completion requires the matching field (`reps`, `duration_seconds`,
  `distance_m`); optional `weight` is allowed for added load.
- **Supersets**: consecutive exercises sharing a non-null `superset_group`;
  labels A1/A2… are derived in serializers (3+ exercises/giant sets work).
  Leave clears the exercise and normalises groups with fewer than two members
  or non-contiguous members; moving a grouped exercise moves its whole
  contiguous group.
- **Copy/duplicate/editing**: duplicate plan/workout exercise (copies sets,
  targets, notes, rest; workout copy leaves sets unchecked; grouped duplicates
  get their own group); copy a set to another exercise in the same plan or
  workout (workout copy keeps logged values, starts unchecked, respects target
  tracking); exercise notes/rest editable in active and finished-edit modes;
  workout name/notes/start/finished editable with end ≥ start validation.
- **Program scheduling**: creating a program defaults to evenly spaced weekdays
  anchored to the Monday of the start date's week; `schedule_days` length must
  equal `days_per_week`. Resizing weeks/days preserves matching grid cells and
  deletes removed ones. Reschedule/skip/reset are per ProgramDay; starting a
  scheduled day from today's schedule sets `Workout.program_day_id` and marks it
  complete even if the workout is logged late. Calendar month includes planned
  entries (done/skipped/plan/title) and supports `?day=YYYY-MM-DD` day details.
  Legacy programs with `schedule_days = null` keep consecutive dates.
- **Default starter plans**: `app/services/default_plans.py` ships four
  templates — `arms` (Arms), `core` (Core), `legs` (Legs), `full_body`
  (Full Body) — each an ordered list of curated catalogue ids with the
  catalogue `hypertrophy` target sets. `POST /plans/templates/<slug>` adds one
  as a normal `Plan` (unknown slug → 404); duplicates are allowed. A fresh
  install seeds any missing templates when onboarding completes with **Start
  training** (the Skip path leaves plans empty); `seed_default_plans` skips
  templates whose name already exists, so it is idempotent.
- **Deleting a plan** keeps its finished workouts, setting `plan_id` to null;
  deleting a program keeps its routines.
- **Ordering**: exercises and sets are sorted by `position`; positions are
  renormalised on delete and reorder/move; duplicate/move set helpers exist for
  both plans and workouts.
- **Custom exercises** live in SQLite and are searched alongside the catalogue
  (which stays read-only); archived customs disappear from pickers but old
  workouts keep their `exercise_id`. Names/media resolve from catalogue or
  custom row at render time.
- **Schema migrations**: `app/migrations.py` adds missing columns/tables on
  startup (idempotent, `schema_version` table, currently version 3) so existing
  databases keep data. v2 adds program schedule/override/skip and workout
  program_day_id. v3 adds `users`, `user_id` on owned tables (indexed),
  rebuilds `settings` (composite PK), `exercise_favorites` and
  `custom_exercises` (per-user uniques), and backfills pre-existing data to a
  placeholder `owner` account that `/setup` claims; a fresh database creates no
  user until `/setup`.
- **Online-only writes**: browser/API writes require a connection; there is no
  offline outbox. `client_id` still makes workout/set/measurement creation
  idempotent for retries. Client-side handlers show an offline alert/error.
- **Onboarding**: home redirects to `/welcome` only when `onboarding_done` is
  false and there are no plans/workouts/measurements/custom exercises/programs;
  `/welcome` saves preferences and sets `onboarding_done` per user (Start or
  Skip) and never redirects again for that member; starter plans seed per
  member. Accounts are created on `/setup` (first admin) or by an admin on
  `/users`.

## History and personal records

- `exercise_history(session, exercise_id, limit=5)` returns recent finished
  sessions (newest first) and PRs computed **only from completed sets in
  finished workouts** (active workouts and unchecked sets are ignored):
  - `heaviest_weight` — heaviest completed set weight (null if none);
  - `best_reps` — most reps in a completed set;
  - `best_1rm` — best Epley estimate `weight × (1 + reps / 30)`, rounded to
    1 decimal, for weighted sets (null if none);
  - `last_performed` — start of the most recent finished session with a
    completed set.
- `last_performance(session, exercise_id, exclude_workout_id)` returns the
  completed non-warm-up sets of the previous finished workout, excluding the
  current session, for the "Last time" hint on the workout page.
- `workout_stats(workout)` counts completed non-warm-up sets, total volume
  `Σ weight×reps` (bodyweight counts as weight 0) and duration in seconds
  between `started_at` and `finished_at`.
- `progress` adds overview (totals, weekly goal, streak weeks, period insights
  with `days`: most-trained exercises by sets/volume, average workout duration,
  frequency per week), calendar, muscle-group distribution (primaryMuscles on
  completed non-warm-up sets), per-exercise chart series (1rm/max_weight/
  volume/reps/sets/duration/distance with range 1m/3m/6m/1y/all), personal
  records (heaviest weight, best reps, best 1RM, best set volume, duration/
  distance) and `workout_prs` for PR celebration on finish.
- **History filters**: `training.list_workouts` / `finished_workouts` accept
  `query` (workout name/notes/exercise id or catalogue name), `plan_id`,
  `start_date`/`end_date`; invalid dates raise 422 (page 400); volume displays
  via `display_volume` in kg.
- **Discovery**: exercise page lists `plans_containing_exercise`; pickers show
  favorites plus `library.recent_exercises` derived from workout exercise
  history (newest workout first, deduped); `/api/exercises?recent=1` returns
  recents.
- **Body measurements** store weight/body-fat and optional circumferences per
  date; weights are kg and circumferences cm (metric-only app). The page has an
  edit form with every field, expands all fields per row and charts any
  measurement metric (`?metric=`); `MEASUREMENT_LABELS`/`metric_unit` provide
  labels and units. **Settings** are metric-only: `units` must be `kg` (legacy
  stored lb reads as kg), plus theme, rest timer defaults, feedback toggles,
  weekly goal, week start and bar/plates. **Export/import**
  round-trips all entities as JSON; CSV exports logged workout sets.

## Tests

- `tests/test_plan_prescriptions.py`, `tests/test_calculators.py` — pure parsers/math.
- `tests/test_default_plans.py` — starter plan templates, add and seed.
- `tests/test_plan_service.py`, `tests/test_workout_service.py`,
  `tests/test_phase1_training.py` — plans/workouts/sets, set types, tracking,
  supersets, editable history, repeat/save-as-plan.
- `tests/test_migrations.py` — upgrading an old SQLite schema keeps data.
- `tests/test_settings_measurements.py`, `tests/test_progress.py`,
  `tests/test_library.py`, `tests/test_export_import.py`,
  `tests/test_programs.py` — phase 2–5 services.
- `tests/test_training_api.py`, `tests/test_features_api.py` — JSON endpoints
  and error statuses.
- `tests/test_training_pages.py`, `tests/test_features_pages.py` — pages,
  no-JS logging flow, history/PRs, progress, measurements, settings, custom
  exercises, programs and generator.
- `tests/test_ui_preview.py` — design-system hooks and exercise previews.
