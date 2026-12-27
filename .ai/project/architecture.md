---
type: Architecture
title: Architecture
description: How the Flask app, the shared catalogue core, the PWA shell and the media files fit together.
tags: [architecture, flask, pwa, data-flow]
status: stable
generated:
  by: pi/deepseek-flash
  at: 2026-12-18T15:20:00Z
---

# Architecture

## Process shape

```text
main.py ──create_app()──▶ Flask app
                            ├── routes/auth.py         /setup, /login, /logout, /users
                            ├── routes/pages.py        home, catalogue pages
                            ├── routes/plans.py        plans + workout pages
                            ├── routes/api.py          catalogue JSON under /api
                            ├── routes/api_training.py plans/workouts JSON under /api
                            ├── routes/media.py        /media/* (GIFs + photos + diagrams)
                            ├── routes/pwa.py          manifest, /sw.js, /healthz
                            ├── extensions["db"]        SQLAlchemy engine + sessions
                            └── extensions["catalogue"] Catalogue (in memory)
```

`create_app(config=None)` builds everything per call, so each test gets an
isolated app, database file and catalogue instance. `main.py` is for local
development; Docker runs `gunicorn app:create_app()`. It refuses to start with
the default `SECRET_KEY` outside `TESTING`/`DEBUG`.

## Accounts, sessions, CSRF and per-user scoping

Request flow, registered in `create_app`:

1. `load_request_user` (`before_request`): reads `user_id` from the signed Flask
   session, binds that account on the request's SQLAlchemy session
   (`scope.bind_user`) and loads `g.user`; a deleted account's stale cookie is
   cleared. A context processor exposes `current_user` to templates.
2. `require_login`: every endpoint except `/login`, `/setup`, `/logout`,
   `/healthz`, `/sw.js`, `/manifest.webmanifest`, `/offline`, `/static/*` and
   `/media/*` requires a login. Pages redirect to `/login?next=…`; `/api/*`
   returns `401 {"error": "login required"}`.
3. `enforce_csrf`: unsafe methods (POST/PUT/PATCH/DELETE) require the
   session-bound token from the form field `csrf_token` or the `X-CSRF-Token`
   header (constant-time compare). Missing/wrong → `400` page or
   `403 {"error": "invalid csrf token"}` for `/api/*`. `app.js` wraps `fetch`
   to add the header from `<meta name="csrf-token">`; `workout.js` sets it
   explicitly; templates render `{{ csrf_input() }}` in every POST form. Tokens
   rotate on login and logout.

Sessions are Flask signed cookies (`HttpOnly`, `SameSite=Lax`, `Secure` when
`COOKIE_SECURE=1`, 30-day lifetime). Accounts live in `app/services/accounts.py`
(werkzeug password hashes, in-process login throttle: 5 failures / 60 s per
username); routes are in `app/routes/auth.py` (`/setup` first admin or claim of
legacy data, `/login`, `/logout`, admin-only `/users` for create/reset/delete).
Deleting a member removes every row they own.

Per-user data scoping is enforced at the ORM layer by
`app/services/scope.py`: `do_orm_execute` adds `with_loader_criteria` for all
owned tables to SELECT/UPDATE/DELETE statements (children filtered through their
parent relationship), `before_flush` stamps `user_id` on new owned rows, and an
unbound session raises `ScopeError` instead of seeing all accounts' data. Only
`scope.system_access` (used by admin account deletion) bypasses the guard.

## Modules

| Path | Responsibility |
|---|---|
| `core/catalogue.py` | Stdlib-only catalogue: load, weighted search, facets, ladder lookup, stats |
| `core/prescriptions.py` | Stdlib-only parser for catalogue `sets` strings (`3x10-15 per side`) |
| `app/services/catalogue.py` | Re-export of `core` for the app layer (`from core.catalogue import …`) |
| `app/services/accounts.py` | Users: username/password validation, werkzeug hashing, `authenticate`, login throttle, admin create/reset/delete, legacy placeholder owner | 
| `app/services/scope.py` | Per-user ORM guard (`do_orm_execute` loader criteria, `before_flush` stamping, fail-closed, `system_access`) |
| `app/services/csrf.py` | Session-bound CSRF token issue/rotate/validate, form field and `X-CSRF-Token` header |
| `app/services/training.py` | Plans/workouts/sets service: CRUD, validation, tracking/set types, supersets, history, PRs, serializers |
| `app/services/default_plans.py` | Starter plan templates (Arms, Core, Legs, Full Body): list, add by slug, idempotent onboarding seed |
| `app/services/settings.py` | Settings store, validation, metric-only (kg) helpers |
| `app/services/measurements.py` | Body measurements CRUD and chart series |
| `app/services/library.py` | Custom exercises, favorites, recent exercises/suggestions and merged catalogue/custom search |
| `app/services/progress.py` | Overview, calendar, charts, muscle distribution, PRs, streak |
| `app/services/export.py` | JSON backup export/import and workouts CSV |
| `app/services/programs.py` | Multi-week programs, weekday schedules, resize/override/skip, linked completion and progress |
| `app/services/plan_generator.py` | Catalogue-driven program generator |
| `app/migrations.py` | Idempotent SQLite column/table migrations (`schema_version`, now 3 incl. users + user_id backfill/rebuilds) |
| `app/models.py` | SQLAlchemy models: `User` + `Owned` mixin, plans/sets, workouts/sets, custom exercises, favorites, measurements, settings (composite PK), programs |
| `app/config.py` | Environment configuration with local defaults (`HOST`, `PORT`, `DATABASE_URL`, `MEDIA_DIR`, `SECRET_KEY`, `COOKIE_SECURE`, session cookie flags/lifetime) |
| `app/db.py` | Engine, `scoped_session`, `Base`; creates tables on startup (no migrations yet) |
| `app/routes/*` | Thin controllers; no business logic beyond request parsing (`auth.py` adds setup/login/logout/users) |
| `app/templates/*` | Jinja: `base`, `login`, `setup`, `users`, `index`, `welcome`, `exercises`, `exercise`, `plans`, `plan_edit`, `workouts`, `workout`, `progress`, `measurements`, `settings`, `programs`, `program_edit`, `generate_program`, `custom_exercise_form`, `404`, `offline`; partials `_icons.html`, `_exercise_preview.html` |
| `app/static/*` | CSS design system (tokens + components, see [style guide](/project/style_guide.md)), JS (`app.js`: SW, install, theme, preview dialog, offline indicator/form guard; `workout.js`: set autosave, rest timer sound/vibration, calculators; `charts.js`: dependency-free SVG charts), service worker, manifest, icons |
| `.ai/tools/*` | Data maintenance CLI (build, validate, render, search, icons, photos) |

## Request paths

| Route | Behaviour |
|---|---|
| `GET/POST /setup`, `/login`, `/logout` | First-run admin creation (or claim legacy data), login/logout; public; CSRF protected |
| `GET/DELETE /users`-family | Admin-only family accounts page: list, create member, reset password, delete (with confirmation; cannot delete self) |
| `GET /` | Home: counts, featured exercises, active-workout banner, plan shortcuts, install button |
| `GET /exercises` | Search + filters (`q`, `muscle`, `equipment`, `pattern`, `level`, `home`) |
| `GET /exercises/<id>` | Detail: media gallery, cues, mistakes, sets, safety, ladders, history/PRs, add-to-plan |
| `GET/POST /plans`, `GET/POST /plans/<id>` | Plan list/create (with Starter plans add buttons), editor/update, duplicate, delete, search to add exercises; `POST /plans/templates/<slug>` adds a default plan |
| `POST /plans/<id>/start`, `POST /workouts` | Start a workout from a plan or empty (redirects to active if one exists) |
| `GET /workouts`, `GET /workouts/<id>` | History list with filters (`q`, `plan_id`, `from`, `to`), active/finished workout page (editable via `?edit=1`) |
| `GET /progress`, `GET /measurements` | Progress dashboard with period insights/charts/calendar (planned days + `?day=` details)/records; measurements with metric chart selector, all-field edit rows |
| `GET/POST /welcome`, `GET/POST /settings`, `/settings/export`, `/settings/import` | First-run onboarding, preferences (metric-only, no reminders), backup JSON/CSV download and import |
| `GET/POST /exercises/new`, `/exercises/<id>/favorite` | Custom exercise create/edit/archive and favorite toggle |
| `GET/POST /programs`, `/programs/<id>`, `/programs/<id>/days|days/schedule`, `/programs/generate` | Multi-week programs, weekday/resize/override/skip controls and catalogue-driven generator with weekday selection |
| `POST /workout-sets/<id>` and friends | No-JS form fallbacks for logging sets, adding/removing sets and exercises |
| `GET /api/exercises` | JSON search; `count` is the number matched, `results` is the page |
| `GET /api/exercises/<id>` | One entry, or `{"error": "not found"}` + 404 |
| `GET /api/exercises/<id>/history` | Recent finished sets + PRs for one exercise |
| `/api/exercises?recent=1` | Recent exercises ordered by latest workout use |
| Plan/workout exercise extras | Copy/duplicate exercise and set, superset action (`toggle`/`add_next`/`add_previous`/`leave`) and `superset/move` endpoints plus matching page forms (`/plan-exercises/<id>/duplicate|superset|move-group`, `/plan-sets/<id>/copy`, workout equivalents) |
| `/api/settings`, `/api/measurements*`, `/api/custom-exercises*`, `/api/favorites`, `/api/exercises/<id>/favorite` | Settings, body measurements, custom exercises and favorites |
| `/api/progress/*`, `/api/workouts/<id>/prs`, `/api/calculators/*` | Progress data/charts/calendar/muscles/records (incl. `days` insights and best-set-volume PR), plate & 1RM calculators |
| `/api/export`, `/api/export/workouts.csv`, `/api/import` | Backup export and import |
| `/api/programs*`, `/api/programs/generate` | Programs CRUD/days with override/skip/resize/schedule_days, linked completion, progress/today schedule, generator schedule_days |
| `/api/plans*`, `/api/plan-exercises*`, `/api/plan-sets*` | JSON CRUD for plans, plan exercises and target sets (422 validation, 404 missing) |
| `/api/workouts*`, `/api/workout-exercises*`, `/api/workout-sets*` | JSON CRUD for workouts, exercises and logged sets; 409 on a second active workout or edits after finish |
| `GET /api/stats` | Catalogue statistics |
| `GET /media/<gifs\|photos\|diagrams>/…` | Static files with `immutable` cache headers and a realpath guard |
| `GET /manifest.webmanifest` | Served as `application/manifest+json` |
| `GET /sw.js` | Served from the root with `Service-Worker-Allowed: /` |
| `GET /healthz` | `{"status","database","exercises"}`; 503 if the DB check fails |

## Data flow

```text
data/parts/*.json ──build──▶ data/exercises.json ──load──▶ Catalogue (memory)
data/media_map.json ──┘                                        │
media/gifs, media/photos, media/diagrams ──▶ /media route ◀────────────────┘ media[].url

SQLite (data/app.db) ──▶ users
                     ├──▶ plans → plan_exercises → plan_sets
                     ├──▶ workouts → workout_exercises → workout_sets
                     └──▶ custom_exercises, favorites, measurements, settings, programs
```

The catalogue is read once at startup: 204 entries, roughly 1 MB of JSON. Every
page and API call works from memory, which keeps the app fast without an index.

## Offline behaviour (service worker)

- **Precached shell**: `/offline`, manifest, CSS, JS (`app.js`, `workout.js`,
  `charts.js`), icons (cache `muscle-memory-v3`). Protected pages are not
  precached before login; they are cached on visit by the navigation handler.
- **Network-only auth pages**: `/login`, `/setup`, `/logout`, `/users`.
- **Shared-device safety**: the logout landing carries
  `data-clear-caches="1"` and `app.js` deletes every `muscle-memory-*` cache.
- **Cache-first** for `/static/` and `/media/` — photos and diagrams survive a
  reload without a network.
- **Network-first** for `/api/` GETs, falling back to the last good response.
- **Online-only writes**: no outbox or background sync. `app.js` shows an
  offline banner and blocks POST forms with an alert; `workout.js` set saves
  report a network error instead of queueing. `client_id` keeps create
  endpoints idempotent for retries. Read-only offline shell/pages/media/API GET
  cache remains.
- **UI**: `data-theme` on `<html>` (settings theme + persisted
  `muscle-memory-theme`) overrides `prefers-color-scheme`; catalogue results fetch
  `/api/exercises/<id>` into `#preview-dialog`; progress/exercise/weight charts
  render from inline JSON via `charts.js`; mobile bottom tab bar (5 tabs)
  below 760px; offline banner indicates cached-read mode. All UI details live
  in the [style guide](/project/style_guide.md).
- **Navigations**: network, then cache, then `/offline`; only GET responses are
  cached and auth paths are never cached.
- Versioned caches (`CACHE_VERSION`) with cleanup of older ones on activate.

## Known limits

- Search is linear over 204 entries; fine now, revisit above a few thousand.
- Writes (plans, workouts, sets) need the server; the PWA caches reads/shell
  only. Offline queue/sync is a follow-up.
- Schema changes use the small idempotent migration runner
  (`app/migrations.py` + `Base.metadata.create_all`), no Alembic.
- One active workout per member; finished workouts are editable, with stats/PRs
  recalculated from data.
- Login throttle is in-process (resets on restart); sessions are signed cookies,
  so changing `SECRET_KEY` logs everyone out. Per-user scoping relies on the
  ORM guard: any new owned model must inherit `Owned` and be listed in
  `scope.OWNED_TABLES`/`_criteria`.
- GIFs and personal-use photos are vendored for this private, unpublished app
  only; free-exercise-db photos still carry an unverified upstream licence (see
  the [media plan](/references/exercise_media_plan.md)).
