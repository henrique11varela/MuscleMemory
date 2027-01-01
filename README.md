# Muscle Memory - My First Pure Vibecoded App

Training webapp for you and your family: each person has their own login and
private plans, workouts and progress.

> **Status:** working app. Browse the exercise catalogue, build plans, log
> workouts and review history/PRs; see
> [`.ai/project/overview.md`](.ai/project/overview.md) for scope and open
> decisions.

## Documentation

| Audience | Where to start |
|---|---|
| People using or running the app | This file |
| AI agents working on the code | [`AGENTS.md`](AGENTS.md), then [`.ai/index.md`](.ai/index.md) |

[`.ai/`](.ai/index.md) is an
[Open Knowledge Format](.ai/general-knowledge/open_knowledge_format.md) bundle:
the single place for AI-centric knowledge (project context, workflow rules,
conventions). Add new agent knowledge there as OKF concepts, not as ad-hoc
notes.

## Run the app

```bash
uv sync                                         # Python 3.12 + dependencies from uv.lock
SECRET_KEY=change-me uv run main.py             # http://127.0.0.1:8000
uv run pytest                                   # app + tooling tests
```

`SECRET_KEY` signs the login session cookie. Generate one with
`uv run python -c "import secrets; print(secrets.token_hex(32))"` and put it in
a `.env` file (loaded automatically) or the environment; the app refuses to
start with the placeholder value unless `FLASK_DEBUG=1` is set (use
`FLASK_DEBUG=1 uv run main.py` for local development).

Or in Docker (set `SECRET_KEY` in `.env` or the shell first):

```bash
SECRET_KEY=change-me docker compose up --build   # http://localhost:8000
```

The container runs as the image's default user (`root`), so files it creates in
the bind-mounted `./data` (e.g. `app.db`) will be owned by `root` on the host.

It is an installable PWA: open it in the browser once, then use the install
button (or the browser menu) and it keeps working offline, including the
exercises and images you already visited.

The interface is mobile-first with a dark/light theme toggle (persisted per
browser), a bottom tab bar on phones, and exercise previews in search results
(quick preview on the catalogue, inline preview with Add in plan/workout
pickers). On phones the header stays compact (theme and log out move to
Settings), active workouts hide the tab bar for focus, and secondary actions
are folded into expandable rows; pickers, cards and stats are compact. The
design system and rules for future UI changes live in
[`.ai/project/style_guide.md`](.ai/project/style_guide.md).

## Family accounts

The app is multiuser with username + password accounts (no email needed).

- **First run**: open the app and you are taken to `/setup` to create the first
  account, which is the family admin. If a database from the earlier
  single-user version exists, `/setup` keeps its data and asks you to choose the
  login that owns it.
- **Add the family**: as an admin open **Accounts** (`/users`) to add a member
  with a username and initial password, reset a password, or delete an account
  (deleting removes all of that member's data).
- **Isolation**: each member only sees their own plans, workouts, programs,
  custom exercises, favourites, measurements, settings and progress. The
  exercise catalogue and media are shared read-only. Onboarding and the starter
  plans are per member.
- **Security**: passwords are stored hashed (werkzeug), sessions expire after
  30 days, login is throttled after repeated failures, and every unsafe request
  (forms and `/api`) requires a per-session CSRF token. Set `COOKIE_SECURE=1`
  when the app is served over HTTPS so the session cookie is only sent over
  TLS.
- **Offline cache**: logging out clears the service-worker caches so a shared
  device does not keep the previous member's cached pages.
- **Backups** (Settings → export/import) contain only the logged-in member's
  data and import never touches anyone else's.

### Exposing it beyond your LAN

The app has no dependency on a particular VPN, proxy or host. For access from
outside your home network, keep the port private and reach it through a private
VPN (for example Tailscale or WireGuard) or put it behind a TLS-terminating
reverse proxy; in the TLS case set `COOKIE_SECURE=1`. Nothing in the code or
configuration assumes a specific provider.

## Exercise data and tools

```bash
uv run python .ai/tools/exercise_search.py "beginner pull-up progression"
uv run python .ai/tools/exercise_search.py --muscle chest --equipment bodyweight --home-only
uv run python .ai/tools/exercise_search.py --pattern vertical_pull --json
```

Dataset: `data/exercises.json` — 204 curated exercises (66 bodyweight, 192
doable at home), each with cues, common mistakes, regressions, progressions and
set prescriptions.

## Plans and workouts

Build a routine from the catalogue and log your workouts Hevy-style:

1. Open **Plans** (`/plans`), create a plan (e.g. “Push A”), or add one of
   the starter plans (Arms, Core, Legs, Full Body); a fresh install also seeds
   them when onboarding starts. Then search the
   catalogue in the plan editor to add exercises (with inline previews plus
  recent/favorite suggestions). Target
   sets are prefilled from each exercise's catalogue prescription (e.g.
   `3x10-15 per side`) and can be edited per set: min/max (reps, seconds or
   metres depending on the exercise tracking mode), optional kg, target RPE,
   set type (normal, warm-up, drop, failure, AMRAP), per side, rest and notes.
   Link exercises into supersets (A1/A2/A3 giant sets; leave a group or move
   the whole group), duplicate/move/remove sets and exercises, copy a set to
   another exercise, or duplicate the whole plan.
2. Press **Start workout** to create a session from the plan, or start an
   empty workout. Log the metric you need (weight × reps, reps, seconds or
   metres), optional RPE and tick **done** per set; previous performance is
   shown per exercise and per set, add-set prefills from the last set, and the
   rest timer (auto-start option, pause, +15 s, skip, sound, vibration) runs in
   a sticky pill. Sets/exercises can be added, removed, reordered, duplicated
   or replaced, and each exercise has inline editable notes/rest (also in
   finished-workout edit mode, along with name/notes and start/end times).
   Sets can be copied to another exercise, exercises duplicated, and superset
   groups moved without splitting. Everything saves as you go
   through the JSON API and works without JavaScript too. Writes need a
   connection (the PWA caches pages/exercises for offline reading and shows an
   offline notice).
3. Press **Finish workout** to see duration, sets, volume and any **new
   personal records**. Finished workouts are editable later (`Edit workout`),
   can be **repeated** as a new session or **saved as a plan**.
   **History** (`/workouts`) lists every session.
4. A **plate calculator** and **1RM calculator** are built into the active
   workout screen; each exercise page shows recent sessions, PRs and a progress
   chart (estimated 1RM, max weight, volume, reps, sets, duration, distance
   across ranges).

## Progress, measurements and programs

- **Progress** (`/progress`): totals, weekly workout goal and week streak,
  training insights for a chosen period (average duration, weekly frequency,
  most-trained exercises), 12-week volume chart, workout calendar with
  planned/done/skipped program days and clickable day details, muscle-group set
  distribution, and personal-records list including best-set-volume PRs. Body measurements live at `/measurements` (weight in kg;
  body-fat %, neck/shoulders/chest/waist/hips and left/right biceps, forearms,
  thighs, calves in cm) with an edit form for every field and a chart that can
  show any measurement metric.
- **History** (`/workouts`): filter finished workouts by text (name, notes or
  exercise), plan and date range; volume shown in kg.
- **Programs** (`/programs`): multi-week programs built from routines — a
  weeks × days grid where each day is a rest day or a routine, evenly spaced
  weekday schedules (Mon/Wed/Fri etc. — editable), start date, reschedule/skip
  days, linked completion when a scheduled workout is logged late, today’s
  workout on the home screen, and a **generator** that builds a program from
  the catalogue (days per week + weekdays, goal, weeks, equipment, level,
  home-only).
- **Library**: browse/search/filter with previews, favorite exercises, and
  create/edit/archive your own custom exercises (tracking mode, muscles,
  equipment, instructions) which appear alongside the catalogue in search and
  pickers.
- **Settings** (`/settings`): metric units only (weights in kg, body
  measurements in cm), theme (system/light/dark), default rest seconds,
  auto-start rest, sound/vibration, weekly goal, first day of week, bar weight
  and plate inventory; download a full **JSON backup** or
  workouts **CSV**, and import a backup (merge or replace).

Only one workout can be active at a time. Social features from Hevy
(feed/followers/challenges/sharing) and native-only features (Apple Watch,
widgets, cloud sync) are intentionally not built; everything runs locally on
your own server. API endpoints (login required, CSRF header on writes) live
under `/api/plans`, `/api/workouts`,
`/api/measurements`, `/api/custom-exercises`, `/api/progress`,
`/api/programs`, `/api/settings`, `/api/export`, `/api/import` and
`/api/exercises/<id>/history`.

## Development

```bash
uv run pytest                             # app tests
uv run python .ai/tools/tests/test_exercise_search.py   # data-tool tests, stdlib only
uv run python .ai/tools/build_catalogue.py          # data/parts/*.json -> data/exercises.json
uv run python .ai/tools/validate_exercises.py       # schema + vocab + ladder checks
uv run python .ai/tools/render_diagrams.py          # poses -> media/diagrams/*.svg
uv run python .ai/tools/render_diagrams.py --check  # every exercise has a diagram
uv run python .ai/tools/tests/test_exercise_search.py
uv run python .ai/tools/tests/test_validate_exercises.py
uv run python .ai/tools/tests/test_build_catalogue.py
uv run python .ai/tools/tests/test_render_diagrams.py
```

Each exercise ships with media in `media`, ordered **animation first, photos
then, diagram last**:

- **An animated GIF** for all 204 exercises (204 files, ~114 MB), stored in
  `media/gifs/<exercise_id>.gif` (5.9–7.5 s loop, most loop at ~7 s, 260–340 px wide,
  6–8 fps, ≤1 MB each), extracted from online exercise videos under the same
  private/personal-use policy; each records its video page, title and channel
  in `data/media_map.json`.
- **Photos** for all 204 exercises (272 files, ~24 MB), stored in
  `media/photos/<exercise_id>/`, with licence, attribution, source page and
  original URL recorded in `data/media_map.json`. 110 exercises use exact
  exercise photos from online sources, recorded as `personal-use (all rights
  reserved)` because this app is private and unpublished; the rest keep the
  earlier Wikimedia Commons (CC BY/CC BY-SA/public domain) and free-exercise-db
  (`unverified-upstream`) photos. All photos are **personal/local use only**.
- **A start/end diagram** for all 204, CC0, generated by
  `.ai/tools/render_diagrams.py` — always the last media item, kept as the
  offline fallback for every exercise.

Python 3 standard library only; no dependencies to install.

## Contributing

Agents must follow [`AGENTS.md`](AGENTS.md): plan before work, test-first (red,
green, refactor), then update `.ai/` documentation. Sources may only be used as
permitted by [`.ai/references/sources.md`](.ai/references/sources.md).

## Layout

```text
main.py       entrypoint (local dev; Docker uses gunicorn)
pyproject.toml + uv.lock   dependencies managed by uv
app/          Flask app: routes, services, templates, static (PWA)
core/         shared, dependency-free catalogue logic (app + CLI)
tests/        pytest suite for the app
Dockerfile, docker-compose.yml   container setup
AGENTS.md     instructions for AI agents
README.md     human-facing entry point (this file)
.ai/          OKF knowledge bundle for agents (incl. the exercise references)
.ai/tools/    build, validate, render and search scripts, with tests
data/         exercise catalogue (parts, vocab, sources, diagrams map)
media/        photos (media/photos/<id>/) and diagrams (media/diagrams/) per exercise
.plan/        implementation plans written before work starts
tmp/          untracked scratch space for temporary reference files
```
