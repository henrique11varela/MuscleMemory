---
type: Product Overview
title: Muscle Memory Overview
description: Multiuser family webapp for planning training, logging workouts and tracking progress.
tags: [product, scope, draft]
status: draft
generated:
  by: pi/deepseek-flash
  at: 2026-12-24T02:25:35Z
---

# Muscle Memory Overview

A **private multiuser** fitness webapp for one household: each member logs in
with a username and password and owns their own data. It is not a public SaaS:
there is no signup, email, billing or data sharing between members; the exercise
catalogue is shared read-only. Hosting is deployment-agnostic (LAN, private VPN
or TLS reverse proxy) — the app does not depend on a specific provider.

## Goals

- Plan training ahead of time: build routines from a catalogue of exercises.
- Log what was actually performed, set by set, while training.
- Track progress over time: volume, estimated strength, body measurements.

## Non-goals (for now)

- Scraping third-party training sites; see the
  [source registry](/references/sources.md) for what may be fetched at all.
- Social features, coaching marketplace, payments.
- Native mobile apps; the product is a web app that works on a phone browser.

## Built so far

The app runs as a Flask + SQLite PWA with near-Hevy feature parity (social and
native-only features excluded): browsable catalogue with photos/diagrams,
previews, custom exercises and favorites; plans (routines) with tracking-aware
sets, set types and supersets; workouts with rest timer/feedback, calculators,
editable history, repeat/save as plan; progress dashboard, charts, calendar,
muscle insights, PRs and weekly goal/streak; body measurements; settings with
metric-only units, themes, backup export/import, onboarding; family accounts
(username + password, admin-managed members, CSRF-protected writes) with
per-member data scoping; online writes with cached offline reads; multi-week
programs and a catalogue-driven plan generator — see the
[domain model](/project/domain_model.md),
[architecture](/project/architecture.md) and
[style guide](/project/style_guide.md).

## Intended capabilities

| Area | Intent |
|---|---|
| Exercises | Reusable catalogue with muscle group, equipment and notes |
| Routines | Named, ordered plans of exercises with target sets, reps and load |
| Sessions | A performed workout, with actual sets, reps, load and RPE |
| Progress | History, personal records and simple trend charts |
| Body metrics | Optional weight and measurement log |

## Open decisions

These are **not decided**. Ask the user before assuming an answer.

1. ~~Stack~~ — settled: Flask + SQLAlchemy + SQLite + uv, see
   [Stack](/project/stack.md).
2. ~~Persistence~~ — settled: server-side SQLite (`data/app.db`) via SQLAlchemy,
   see the [domain model](/project/domain_model.md).
3. ~~Multi-user readiness~~ — settled: family multiuser with username +
   password accounts (no email/signup), admin-managed members and fully separate
   per-member data; see [domain model](/project/domain_model.md).
4. ~~Scope of analytics~~ — settled: progress dashboard, per-exercise charts
   (1RM/weight/volume/reps/sets/duration/distance), muscle distribution,
   weekly goal/streak, PRs and body measurements.

Content decisions already settled: **English only**, and the exercise dataset
lives in `data/exercises.json` under the
[data contract](/project/exercise_catalogue.md).

When one of them is settled, write it down as its own concept (for example
`stack.md`) and update the [Project index](/project/index.md).
