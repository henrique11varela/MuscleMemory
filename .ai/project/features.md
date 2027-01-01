---
type: Feature Registry
title: Features
description: Registry of what the app does today, kept current by the TDD loop's documentation step.
tags: [features, product, status]
status: draft
generated:
  by: pi/deepseek-flash
  at: 2026-12-18T15:20:00Z
---

# Features

Single source of truth for the capabilities the app actually has. It is updated
as the **Document** step of the
[TDD Development Loop](/workflow/tdd_development_loop.md); nothing here is
aspirational.

## Status values

| Status | Meaning |
|---|---|
| `planned` | Agreed in the [overview](/project/overview.md) but not built |
| `in progress` | Partially built; describe what works and what does not |
| `done` | Built, tested and documented |

## Registry

| Feature | Status | Notes | Concepts |
|---|---|---|---|
| Family accounts & auth | done | Username + password (no email); `/setup` first admin or claim of migrated data; admin `/users` page (create, reset password, delete cascade with checkbox + confirm dialog); login guard (pages redirect, `/api` 401); 5-failure login throttle; 30-day session cookie (HttpOnly, SameSite=Lax, optional `COOKIE_SECURE`); CSRF token required on every unsafe form/API request, rotated on login/logout; logout clears offline caches | [domain model](/project/domain_model.md), [architecture](/project/architecture.md) |
| Per-user data scoping | done | Every plan, workout, program, custom exercise, favorite, measurement, setting, progress/PR and export is private to its owner; default-deny ORM guard (`scope.py`, fail-closed unbound sessions); per-user settings, onboarding, starter-plan seeding and active workout; migration v3 backfills old single-user data to a claimable `owner` account | [domain model](/project/domain_model.md), [architecture](/project/architecture.md) |
| Exercise catalogue | done | 204 curated exercises with tracking modes (weight_reps/reps/duration/distance), validated schema, progression ladders, custom exercises and favorites | [contract](/project/exercise_catalogue.md), [ladders](/references/progression_ladders.md) |
| Exercise search | done | Search over catalogue + custom exercises with filters, favorites, previews, recents in pickers, CLI and JSON API | [skill](/skills/search_exercises.md) |
| Reference sources registry | done | Every site recorded with licence and robots/ToS policy before use | [sources](/references/sources.md) |
| Exercise media | done | All 204 exercises have a local animated GIF first (204 files, ~114 MB, from YouTube exercise videos, personal use only), then local vendored photos (272 files, ~24 MB; 110 exact personal-use + Wikimedia CC/PD + free-exercise-db), then a CC0 two-frame diagram last | [media plan](/references/exercise_media_plan.md) |
| App shell | done | Flask app factory, Jinja pages, `/api` search, media route, health check; login/setup/accounts pages; refreshed design system with dark/light theme toggle, mobile tab bar, exercise previews, recent/favorite picker suggestions, PWA shortcuts (Workout/Plans/Progress), first-run onboarding `/welcome`; phone declutter (compact header with theme/logout in Settings, folded disclosures for secondary actions/filters/editors, focus mode hiding the tab bar in active workouts, compact pickers/cards/stats, safe-area + `dvh` handling) | [architecture](/project/architecture.md), [style guide](/project/style_guide.md) |
| Installable PWA | done | Manifest, generated icons, service worker with offline shell, cached pages/media/API reads and offline page (read-only offline; writes online) | [architecture](/project/architecture.md) |
| Exercise browsing | done | Filterable catalogue pages plus a detail page with media, cues and ladders | [architecture](/project/architecture.md) |
| Docker deployment | done | Multi-stage image, gunicorn, compose file with persisted SQLite | [commands](/project/commands.md) |
| History | done | Workout logbook with filters (text/notes/exercise, plan, date range), kg volume display, linked program day and detail/edit pages | [domain model](/project/domain_model.md) |
| Routines | done | Plans: ordered exercises with per-set targets (reps weight RPE set type), tracking-aware sets, rest, notes, 2+ supersets/giant sets with group moves, duplicate exercise/plan, copy set to another exercise, start workout (delete actions confirm in a dialog); 4 default starter plans (Arms, Core, Legs, Full Body) addable in one click from `/plans` and seeded on new-install onboarding | [domain model](/project/domain_model.md), [architecture](/project/architecture.md) |
| Workout logging | done | Active session from plan/empty: tracking-aware set logging (kg/reps/duration/distance), set types, RPE, supersets/giant sets with group moves, replace/duplicate/move/copy sets, duplicate exercise, inline notes/rest in active and edit modes, editable name/notes/start/end, per-set previous values, rest timer with sound/vibration, plate & 1RM calculators, editable history, repeat, save as plan; every delete/discard/remove action confirms in a dialog | [domain model](/project/domain_model.md), [architecture](/project/architecture.md) |
| Progress tracking | done | Progress dashboard with period insights (average duration, frequency, most-trained exercises), workout calendar with planned/done/skipped program days and day details, muscle-group distribution, weekly volume chart, per-exercise charts (1RM/weight/volume/reps/sets/duration/distance + ranges), PRs incl. best set volume and finish celebration, weekly goal & week streak | [domain model](/project/domain_model.md), [architecture](/project/architecture.md) |
| Body metrics | done | Weight (kg), body-fat % and optional circumference (cm) measurements per date; edit form for all fields and chart metric selector for every field; delete confirms in a dialog | [domain model](/project/domain_model.md) |
| Programs & plan generator | done | Multi-week programs with weekday schedules (default evenly spaced), editable weeks/days/schedule, reschedule/skip/reset days, linked program-day completion for late workouts, calendar planned days, today’s workout, plus catalogue-driven generator with weekday selection | [domain model](/project/domain_model.md) |
| Custom exercises & favorites | done | Create/edit/archive custom exercises merged into search and pickers; favorite exercises and filter | [domain model](/project/domain_model.md) |
| Settings & backup | done | Per member: metric-only (kg weights, cm measurements), theme, rest defaults, sound/vibration, weekly goal, week start, bar/plates, JSON backup export/import and workouts CSV (only that member's data) | [domain model](/project/domain_model.md), [style guide](/project/style_guide.md) |
| Online-only writes | done | Forms/API writes need a connection (clear offline alert, no local outbox); service worker caches shell, pages, media and GET API reads; idempotent `client_id` creates remain for retries; cache v3 (static shell precache; auth pages network-only) | [architecture](/project/architecture.md) |
| Onboarding | done | Per member: `/welcome` first-run quick setup (theme, weekly goal, default rest, week start, bar/plates; skip option); home redirects only on that member's fresh install with no data; starter plans seed per member | [domain model](/project/domain_model.md), [style guide](/project/style_guide.md) |

## How to update this file

1. **New capability shipped** — add a row with the user-facing name, the
   `done` status, one line of notes and a link to the concepts that describe it.
2. **Behaviour changed** — edit the notes of the existing row; do not add a
   second row for the same capability.
3. **Capability removed** — delete the row and record why in the
   [log](/log.md).
4. Keep notes to one line. Detail belongs in the linked concept.
