# Bundle Update Log

## 2027-01-01

- **Update**: Docker default user — the runtime stage no longer creates an
  `app` user or takes `UID`/`GID` build args; it runs as the base image's
  default user (`root`), and `docker-compose.yml`/`.env.example` drop the
  UID/GID settings. Files created in the bind-mounted `./data` are root-owned
  on the host; documented in `README.md` and
  [Commands](/project/commands.md).

- **Update**: Mobile UI declutter (iPhone 17, 402×874) — compact phone shell
  (hidden `.who`/theme/logout in header, theme + logout in Settings
  `.account-panel`, `.foot` hidden ≤760px), safe-area/dvh dialog fixes and
  `@media (hover: none)` resets; active workouts hide the tab bar via
  `data-tabbar="hidden"`; exercise/set/add-set/calculator/filter/program-day
  secondary actions moved into native `<details>` disclosures; per-set
  previous values become placeholders; compact picker items, 2-column
  catalogue cards, 2-column stats, and collapsed starter plans/month list.
  Tests added in `tests/test_mobile_ui.py`; style guide, features and README
  updated. Finished-workout set tables now render only tracking-relevant
  columns and scroll inside `.table-wrap` (they caused horizontal page scroll
  on phones).

- **Update**: Docker runtime user — the `runtime` stage now takes `ARG UID`/`ARG GID`
  (default `1000`) and creates `app` with those ids (`groupadd` + `useradd`)
  instead of hardcoded 10001, so the bind-mounted `./data:/srv/data` is
  writable by the non-root user; `docker-compose.yml` passes them via
  `build.args`, documented in `.env.example`, `README.md` and
  [Commands](/project/commands.md).

## 2026-12-24

- **Update**: Delete confirmation dialog — shared `<dialog id="confirm-dialog">`
  in `base.html` (Cancel autofocus, danger Confirm, Esc/backdrop cancel), every
  delete form and `formaction` delete button tagged with `data-confirm`
  (+ `data-confirm-title`) in plan editor, workout page, program page,
  measurements and family accounts, delegated submit handler in `app.js` using
  `requestSubmit(submitter)` after confirm, `.confirm-dialog` styles in
  `app.css`. Added `tests/test_confirm_dialogs.py`; style guide and features
  updated.

- **Update**: Multiuser family accounts — added `User` + `Owned` scoping
  (`app/services/scope.py` default-deny ORM guard, fail-closed), username +
  password login with werkzeug hashes and throttle (`app/services/accounts.py`),
  `/setup`, `/login`, `/logout`, admin `/users` page (`app/routes/auth.py`,
  `login.html`, `setup.html`, `users.html`), session-bound CSRF tokens on every
  unsafe form/API request (`app/services/csrf.py`), login guard, `SECRET_KEY`
  requirement, `COOKIE_SECURE`, session cookie flags/lifetime, migration v3
  (users, user_id columns, rebuilt settings/favorites/custom tables, legacy
  data backfilled to a claimable placeholder owner), per-user settings/
  onboarding/starter plans/export/import, logout clears offline caches and auth
  pages are network-only (`sw.js` cache v3). Tests added: `test_accounts.py`,
  `test_csrf.py`, `test_auth_routes.py`, `test_scoping.py`,
  `test_scoping_routes.py`; migration tests extended. Docs updated: overview,
  domain model, architecture, features, commands, stack, style guide, README.

- **Update**: Planar UI restyle — Soft Planes direction with near-black page
  (`#0f0f0f`), safety-yellow accent (`#ffd60a`) and a kept light theme (paper
  `#f5f4ef`, black ink, dark-amber `--accent-text` for accent text on light).
  `app/static/css/app.css` rewritten tokens + components: borderless tonal
  planes, 2–6px radii (squared chips), hard offset blocks (`--shadow-*`
  `Npx Npx 0 var(--block)`, table/set rows flat), no blur/gradients, uppercase
  micro-labels + tight headings, bold tabular numerals, new `--accent-text`
  token for yellow-on-plane text. Manifest + `<meta name="theme-color">`
  `#0f0f0f`; PWA icons regenerated black tile + yellow dumbbell via
  `.ai/tools/make_icons.py`; service-worker cache bumped to `muscle-memory-v2`.
  Added `tests/test_style_tokens.py`; style guide rewritten; verified with
  desktop/mobile dark/light screenshots. Fixed the header settings icon
  (`_icons.html` macro was drawing a sun) to a cog, guarded by a test.
- **Update**: Mobile touch targets + set-row polish — header `.icon-btn` and
  `.calendar-day` raised to 44px (2px calendar gap on phones); phone
  (`≤620px`) overrides raise `.tiny`/`.mini`/set-tool icon buttons,
  `.preview-btn`, summary toggles and compact set-row/chart/copy-box fields to
  44px. Added `workout-set-row`/`plan-set-row` classes for phone layouts
  (workout equal field grid + save/done row + tools row; plan editor three
  fields per line + tools row). Added `tests/test_mobile_ui.py`; style guide
  updated; 390px audit shows no overflow.

- **Update**: Renamed the app from **Fitness** to **Muscle Memory** across
  brand, tooling and docs: page title/brand/footer (`base.html`,
  `index.html`), meta description, PWA manifest `name`/`short_name`
  (`Muscle Memory` / `Muscle Memory — personal training`), backup download
  filename (`muscle-memory-backup.json`), localStorage keys
  (`muscle-memory-theme`, `muscle-memory-rest`), service-worker cache version
  (`muscle-memory-v1`, purges old `fitness-v7-*` caches), package name
  (`muscle-memory`, `uv.lock` refreshed), Docker image/container, photo-tool
  user-agent, CSS header and CLI text. README, project overview, architecture
  and style guide updated; tests updated and a branding/storage-key test plus a
  backup-filename test added. Old saved theme/rest preferences reset once.

## 2026-12-18

- **Creation**: Default starter plans — `app/services/default_plans.py`
  defines four templates built from curated catalogue exercises (Arms, Core,
  Legs, Full Body) with catalogue hypertrophy target sets. One-click add
  buttons live in the "Starter plans" section of `/plans`
  (`POST /plans/templates/<slug>`, unknown slug → 404), and onboarding with
  "Start training" seeds any missing templates on a fresh install (Skip seeds
  none). No schema change. Added `tests/test_default_plans.py` plus page and
  onboarding tests; features, domain model, architecture and README updated.

## 2026-12-16

- **Update**: Extended **every** GIF to ~6–7.5 s loops (most 7 s, min 5.9 s) so
  a full rep/cycle is visible, rebalancing width/fps/palette (260–340 px, 6–8
  fps, 32–80 colours) to stay ≤1 MB each (~114 MB total); replaced/trimmed
  windows for `active_hang`, `db_lateral_raise`, `db_hip_thrust`, `walking_lunge`,
  `db_shrug`, `chin_up`, `back_extension`, `kb_clean`, `plank`, `scapular_shrug`,
  `knee_plank`, `reverse_hyper`, `hollow_body_hold`, `db_front_raise` and
  refreshed all GIF provenance from the current source videos.
- **Creation**: Animated GIF for every exercise — added **204 local GIFs** in
  `media/gifs/<id>.gif` (one per exercise, ≤1 MB each, ~111 MB total), extracted
  from YouTube exercise video clips via `yt-dlp`/`ffmpeg` under the
  `personal_use` policy; all visually reviewed on contact sheets, motion-window
  selection and per-exercise fixes; every GIF records `source` (`youtube_com`),
  `license` (`personal-use (all rights reserved)`), `attribution` (video title +
  channel), `page`, `original_url` and `checked_at` in `data/media_map.json` and
  `data/exercises.json`. Media order is now **GIF first → photos → CC0 diagram
  last**; `build_catalogue.py` attaches it, `exercise.html` renders an animation
  card and the `/media` route now allows the `gifs` root (fixing 404s);
  `test_photos.py` adds GIF header/animation/size/order/provenance contracts and
  `test_media_route.py` covers serving GIFs; SW cache bumped to v7; media plan, features, catalogue contract,
  architecture and README updated. Full suite, validator and diagrams check
  green.


- **Creation**: Exact exercise photos — replaced **110** variation/mismatch
  photos (all 99 notes mentioning a variation plus the version-mismatch notes
  and 3 duplicates; the 59 free-exercise-db variation entries included) with
  photos that actually depict each exercise, sourced from 44 online sites
  under the new `personal_use` policy (private, unpublished app; all rights
  reserved, fair use ignored per owner decision). All photos visually reviewed
  on contact sheets, vendored locally in `media/photos/`, with `source`,
  `license` (`personal-use (all rights reserved)`), `attribution`, `page`,
  `original_url` and `checked_at` recorded; variation notes removed; every
  photo (including older Wikimedia/free-exercise-db entries) now carries
  `page` provenance. `build_catalogue.py` now carries `page` and
  `original_url` into `data/exercises.json`; `test_photos.py` adds no-reuse,
  no-variation-note and full-provenance contracts. Catalogue now 110 exact
  personal-use + 39 Wikimedia CC/PD + 132 free-exercise-db photos (272 files,
  ~24 MB); docs, sources registry, media plan, features, catalogue contract
  and README updated; full suite, validator and diagrams check green.

## 2026-12-15

- **Creation**: Hevy gap closure **Phase 5** — all 204 curated exercises now
  have at least one local vendored photo (336 photo files, ~27 MB) plus the CC0
  diagram last: 49 previously missing photos newly sourced from Wikimedia
  Commons deep category search (CDC public-domain strength-training series,
  calisthenics/kettlebell/yoga/mobility collections) and 59 filled with
  closest-variation local photos carrying explicit notes. All new media
  visually reviewed on contact sheets; provenance/licence/attribution recorded
  in `data/media_map.json`; new `.ai/tools/tests/test_photos.py` contract covers
  local-only paths, licence/attribution/source registry and diagram-last order;
  `README`, catalogue contract, sources and media plan updated. Validator,
  diagrams check and full test suite green.
- **Creation**: Hevy gap closure **Phase 4** — onboarding `/welcome`
  (quick setup + skip, fresh-install redirect only, never with existing data),
  removed dead reminder settings/UI/OS Notification calls (rest timer keeps
  in-app sound + vibration), online-only cleanup (removed `fitness-outbox` /
  `FitnessQueue`, offline banner now cached-read notice with POST-form offline
  alert, `workout.js` direct fetch), service worker cache v6. Updated
  page/PWA/settings tests and added `tests/test_phase4_onboarding.py`; all 282
  tests green; welcome/settings screenshots checked desktop/mobile.
- **Creation**: Hevy gap closure **Phase 3** — program scheduling: migration v2
  (`programs.schedule_days`, `program_days.override_date/skipped`,
  `workouts.program_day_id`), default evenly spaced weekdays anchored to start
  week with legacy null fallback, editable weeks/days/schedule with grid resize
  preserving assignments, reschedule/skip/reset day controls, linked program
  day completion for late workouts (fallback same-date plan completion
  preserved), today's schedule includes day_id/skipped, calendar planned entries
  + `?day=` details panel, generator weekday selection and saved schedules.
  New tests (`tests/test_phase3_programs.py`, updated `test_programs.py` and
  `test_migrations.py`) all green; screenshots checked desktop/mobile.
- **Creation**: Hevy gap closure **Phase 2** — progress period insights
  (most-trained exercises, average duration, frequency), best-set-volume PR
  (records, history, finish celebration, exercise page), history filters
  (`q`/`plan_id`/`from`/`to` page + API, kg volume fix), "Used in plans" list,
  recent & favorite picker suggestions (`/api/exercises?recent=1`), measurement
  edit form for all fields + metric chart selector, metric-only settings
  (`units` kg only, legacy lb falls back to kg, cm measurements), PWA shortcuts
  (Workout/Plans/Progress) and cache v5. New/extended tests
  (`tests/test_phase2_gaps.py`, settings/measurements/features/export tests)
  all green; visual checks desktop/mobile.
- **Creation**: Hevy gap closure **Phase 1** — notes/rest editing in active and
  finished-edit modes, replace exercise in edit mode, editable workout
  start/end times (page + validation), tracking-aware plan set editor
  (`seconds`/`metres`/`reps` labels, no kg field for duration, add-set type +
  RPE), duplicate plan/workout exercise, copy set to another exercise,
  superset actions (`toggle`/`add_next`/`add_previous`/`leave`) and whole-group
  move without splitting, plus page/API routes and new tests
  (`tests/test_phase1_edit_parity.py`, 9 tests). All tests green.
- **Creation**: Hevy feature parity except social/native features. **Phase 1**:
  set types (normal/warm-up/drop/failure/AMRAP; warm-ups excluded from
  stats/PRs), exercise tracking modes (`tracking` added to catalogue parts,
  contract, validator and app: weight_reps/reps/duration/distance; duration/
  distance set logging), supersets (A1/A2), per-set previous hints, replace/
  duplicate/move sets, editable finished workouts (stats/PRs recalculated),
  repeat workout, save workout as plan, rest timer settings/pause/sound/
  vibration, plate & 1RM calculators (pure `core/calculators.py` + API + JS).
  **Phase 2**: progress dashboard (`/progress`: overview, weekly goal, streak,
  weekly volume chart, calendar, muscle distribution, records), per-exercise
  charts with metric/range selectors, body measurements (`/measurements`) with
  weight chart, workout PR celebration on finish, extended PRs (duration/
  distance). **Phase 3**: custom exercises (`/exercises/new`, edit/archive,
  merged into search/pickers), favorites, settings page (`/settings`: kg/lb,
  theme, rest defaults, feedback, weekly goal, week start, bar/plates),
  JSON backup export/import + CSV export, kg/lb display filters. **Phase 4**:
  localStorage offline outbox for set updates (`FitnessQueue`) with flush on
  reconnect, idempotent `client_id` creates for workouts/sets/measurements,
  offline banner, PWA cache v4 with charts.js and new routes. **Phase 5**:
  multi-week programs (`/programs`, weeks × days grid, schedule/today/progress)
  and catalogue-driven plan generator (`/programs/generate`, `plan_generator`).
  Schema additions handled by `app/migrations.py` (idempotent column/table
  migrations); 5 new services, 2 new route blueprints + many pages/templates,
  `charts.js`, expanded `workout.js`/`app.js`, CSS components and style guide.
  Test-first: new test files for calculators, tracking, migrations, phase 1
  training, settings/measurements, progress, library, export/import, programs,
  feature API and pages. Existing tests kept green.

## 2026-12-14

- **Creation**: Visual refresh and UI style guide. Added
  [UI Style Guide](/project/style_guide.md) (tokens, components, input rules,
  accessibility, copy, future-work rules). Rebuilt `app.css` as a token-driven
  design system (dark-first slate + orange, light theme), rewrote every
  template with inline SVG icons (`_icons.html`), sticky header with active
  nav, theme toggle persisted in `localStorage`, mobile bottom tab bar,
  redesigned home/catalogue/detail/plans/editor/history/workout focus mode,
  Hevy-style set rows, rest-timer progress bar, recoloured PWA icons and
  manifest, cache `fitness-v3`. Every form control (inputs, selects,
  textareas, checkboxes, number fields) now uses shared styling. Added
  **exercise previews**: quick-preview dialog on catalogue results
  (`data-preview-exercise` + `/api/exercises/<id>`), and thumbnail + chips +
  cue snippet + expandable preview with media/cues/mistakes and Add action on
  plan-editor and workout search pickers. Tests: new `tests/test_ui_preview.py`.
  Visually checked with headless Chrome screenshots at desktop/mobile in
  light/dark.

- **Creation**: Hevy-style exercise plans + workout logging. New
  [domain model](/project/domain_model.md) (`plans`, `plan_exercises`,
  `plan_sets`, `workouts`, `workout_exercises`, `workout_sets`) with service
  rules (one active workout, locked finished sessions, one-shot validation,
  prescription parsing from catalogue `sets`, history and PRs: heaviest weight,
  best reps, Epley 1RM). Added `/plans*` and `/workouts*` pages with a
  plan editor, no-JS set logging fallback, rest timer (`workout.js`), JSON API
  under `/api/plans*`, `/api/workouts*`, `/api/exercise-history`, per-exercise
  history on the exercise page and add-to-plan; PWA shell cache bumped to v2.
  Written test-first: 6 new test files (prescription parser, plan and workout
  services, API, pages, PWA shell). Updated features, architecture, overview,
  project index and README.

- **Update**: Arm and limb anatomy pass across every diagram: two-bone IK no
  longer collapses elbows/knees onto the line for close targets (so curls,
  crunches, presses and squats show real bends), all hand/foot targets are
  clamped to anatomical reach and every pose was re-authored to stay within it —
  no limb stretches, shortens or floats. Fixed short torsos, short straight
  limbs and misplaced elbows (standing folds, planks, rows, pull-ups/hangs
  re-anchored to a higher bar, get-ups, cobra, puppy, crouches, bridges). Three
  new tests enforce reach, non-foreshortened straight limbs and anatomical
  torso length for every pose.

- **Update**: Front-facing diagrams now use a dedicated front rendering —
  symmetric wide-shoulder/waist/hip torso in blue-slate, ears on the head, and
  left limbs dark against right limbs light blue-slate — and the six front-view
  poses (`band_chest_fly`, lateral raises, hip abduction, lateral walk,
  jumping jack/star jump, lateral lunge/Cossack) were re-authored on a
  symmetric centre line so they no longer read like profiles.

- **Update**: Fact-checked all 19 resistance-band diagrams against their cues:
  added the missing bands (front raise, lateral raise, good morning, squat) and
  reworked glute kickback (kick back not forward, holding a wall, band around
  the ankles), chest fly (front view, arms wide to together), lateral walk
  (quarter squat stepping instead of standing abduction), hip abduction (band
  above the knees), pulldown (kneeling under a high anchor), pull-apart
  (shoulder-height straight arms), chest press (band wrapped behind the back),
  shoulder dislocate (straight arms front to overhead/behind), clamshell and
  band-assisted pull-up band placement.

- **Update**: Fact-checked the diagram poses against each exercise's cues and
  fixed the ones that did not read correctly: ab-wheel rollout (kneeling start,
  straight extended rollout to the wheel), knuckle-plank/knee plank, wall
  push-up, pseudo planche push-up, skater squat, crunch/reverse crunch,
  burpee crouch, crow, pigeon, clamshell, 90/90 hip switch, seated band row,
  band face pull, band chest fly, wall slide, world's greatest stretch,
  roll-up woodchop direction, reverse fly, calf and couch stretches, tibialis
  raise, deep squat hold and wall walk. Poses can now take explicit elbow/knee
  positions where 2-bone IK cannot express a folded limb (crow, pigeon,
  clamshell, 90/90).

- **Update**: Redesigned the exercise diagrams — `.ai/tools/render_diagrams.py`
  now draws a tapered-body mannequin (near/far limbs, spine control point,
  facing), places equipment from per-pose anchors, adds a motion arrow and a
  `<title>`/`<desc>`; all 204 exercises in `data/diagrams.json` map to a pose
  that matches their cues instead of shared pattern defaults. Poses follow
  the authored cues and the public-domain `free_exercise_db` instructions;
  diagrams stay own-work CC0 with no external URLs. 20 renderer tests added
  (pose validity, key movement geometry, prop anchors, SVG contract) and all
  204 SVGs regenerated and visually reviewed on contact sheets.

- **Update**: Moved the AI-only maintenance scripts from `tools/` into the
  bundle as `.ai/tools/` (scripts + `tests/`), with an
  [index](/tools/index.md) and updated import/repo-root paths; every command
  in `AGENTS.md`, `README.md`, the project concepts and the skills now uses
  `uv run python .ai/tools/…`.

- **Update**: Project rule — every app run and every test goes through `uv`
  (`uv run main.py`, `uv run pytest`). `pytest` now also discovers
  `tools/tests`, so a single `uv run pytest` runs both suites (109 tests);
  all documented commands use `uv run python tools/…`.

- **Creation**: Bootstrapped the app on Flask: uv-managed dependencies
  (Python 3.12 pinned), `main.py` entrypoint, `app/` package with factory,
  blueprints, SQLAlchemy wiring, Jinja pages and a JSON API. 50 pytest tests
  written first.
- **Creation**: Installable PWA — manifest, three generated PNG icons, service
  worker with precached shell, cache-first media, network-first API and an
  offline fallback page.
- **Creation**: `core/catalogue.py` is now the single search implementation;
  `tools/exercise_search.py` became a stdlib-only wrapper around it so the CLI
  and the API cannot disagree.
- **Creation**: Docker Compose setup (multi-stage `uv` image, gunicorn,
  healthcheck, `./data` volume) and the [stack](/project/stack.md),
  [architecture](/project/architecture.md) and [commands](/project/commands.md)
  concepts.

- **Update**: Photos are now vendored locally — `tools/fetch_photos.py` wrote 174
  files into `media/photos/<id>/` (~11 MB) and relinked `data/media_map.json`,
  keeping `original_url`, licence and attribution. Nothing loads from a
  third-party host at runtime any more.
- **Update**: The validator now fails when a local `media` path does not exist,
  so the catalogue cannot reference a missing image.
- **Update**: Commons curation added 17 verified photos (crow pose, L-sit,
  front lever, straddle planche, Turkish get-up, pigeon, downward dog, reverse
  plank, cossack and shrimp squat, chest-to-bar pull-up, bike crunch, hindu
  push-up, boxing, jumping jack, walking lunge, crunch line art) — 96 of 204
  exercises now have a photo. Yield is documented in the
  [media plan](/references/exercise_media_plan.md).
- **Update**: Replaced the diagrams as the *primary* media with real photos for
  79 exercises (`data/media_map.json`), verified one by one on contact sheets
  because name matching produced mismatches (`wall_push_up` -> "Clock Push-Up",
  `plank` -> a kneeling photo). `media` is now ordered photos-then-diagram.
- **Update**: [Media plan](/references/exercise_media_plan.md) records the
  licence position of the free-exercise-db images (`unverified-upstream`,
  personal use only) and the 125 exercises still without a photo.

- **Creation**: Every exercise now has an original start/end SVG diagram:
  `tools/render_diagrams.py` (pose DSL + two-bone IK), `data/diagrams.json`
  (id → variant) and 204 files in `media/diagrams/`. Written test-first (11
  tests) and visually reviewed.
- **Update**: [Exercise media plan](/references/exercise_media_plan.md) moved
  from `draft` to `stable` and records why the third-party image sources were
  rejected (free-exercise-db images are not public domain; Everkinetic covered
  only 13 of our 204 exercises).
- **Update**: `tools/build_catalogue.py` now attaches the diagram to every
  entry, so `media` can never drift from the files.

## 2026-12-13

- **Creation**: Added the exercise knowledge base: the [source
  registry](/references/sources.md) with robots/ToS policy per site, the
  [home training](/references/home_training_sources.md) and
  [calisthenics](/references/calisthenics_sources.md) source collections,
  [progression ladders](/references/progression_ladders.md) and
  [home equipment substitutions](/references/home_equipment_substitutions.md).
- **Creation**: Added the [exercise catalogue data
  contract](/project/exercise_catalogue.md) and the dataset it describes: 204
  curated exercises in `data/exercises.json`, built from `data/parts/`, with
  tooling (`tools/build_catalogue.py`, `tools/validate_exercises.py`,
  `tools/exercise_search.py`) and 33 unit tests written test-first.
- **Creation**: Added the [exercise media
  plan](/references/exercise_media_plan.md) — an image per exercise is wanted,
  but no licensed source is attached yet.
- **Creation**: Added the [Search Exercises](/skills/search_exercises.md) skill.
- **Update**: Recorded that most of the user's original link list must not be
  scraped (Darebee, Hybrid Calisthenics, Reddit, MuscleWiki, wger); the
  catalogue is authored and the sites are linked, not copied.
- **Creation**: Added the [temporary reference
  folder](/general-knowledge/tmp_workspace.md) convention — `tmp/` is ignored
  except its `.gitkeep`.

- **Creation**: Added the [Skills](/skills/index.md) section and the
  [Prepare Commits](/skills/prepare_commits.md) skill, the procedure that
  implements the [Commit Rules](/workflow/commit_rules.md).
- **Creation**: Added the mandatory
  [TDD Development Loop](/workflow/tdd_development_loop.md) — red, green,
  refactor, then update the `.ai` docs about the app and its features — and
  the [feature registry](/project/features.md) that loop keeps current.
- **Creation**: Established the bundle with the [General
  Knowledge](/general-knowledge/index.md), [Project](/project/index.md) and
  [Workflow](/workflow/index.md) sections, including the
  [OKF guide](/general-knowledge/open_knowledge_format.md) and the
  [project overview](/project/overview.md).
