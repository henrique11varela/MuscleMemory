---
type: Reference Collection
title: Home Training Sources
description: Programs, libraries and mobility resources for training at home, curated from the user's link list with an access policy per entry.
tags: [home, sources, programs, mobility]
resource: /references/sources.md
status: stable
sources:
  - id: darebee
    resource: https://darebee.com/
    title: Darebee
  - id: nhs_exercise
    resource: https://www.nhs.uk/live-well/exercise/
    title: NHS Live Well - Exercise
  - id: ace_fitness
    resource: https://www.acefitness.org/resources/everyone/exercise-library/
    title: ACE Exercise Library
---

# Home Training Sources

Curated from the user's own list (`tmp/links_sources.md`) plus the source
registry. Access policy per entry lives in [Sources](/references/sources.md);
**link-only** entries are reading material, never text to copy.

## Programs to follow

| Source | Why it is useful | Level | Policy |
|---|---|---|---|
| [Darebee](https://darebee.com/) | Huge free bodyweight program library, poster-style sessions, no equipment. | all | do-not-fetch |
| [Darebee Programs](https://darebee.com/programs.html) | Structured multi-week plans worth copying *ideas* from (not text). | all | do-not-fetch |
| [NHS Home Workout Videos](https://www.nhs.uk/live-well/exercise/) | Conservative, beginner-safe dosage guidance. | beginner | link-only |
| [Fitness Blender](https://www.fitnessblender.com/) | Follow-along full-body sessions, good pacing reference. | all | link-only |

## Exercise libraries

| Source | Why it is useful | Level | Policy |
|---|---|---|---|
| [ACE Exercise Library](https://www.acefitness.org/resources/everyone/exercise-library/) | Technique standards from a certification body. | all | link-only |
| [MuscleWiki](https://musclewiki.com/) | Anatomy-first browsing; the best candidate for exercise imagery later. | all | do-not-fetch |
| [StrengthLog Exercise Library](https://www.strengthlog.com/exercise-library/) | Written instructions for common lifts. | all | link-only |
| [MuscleWiki Bodyweight](https://musclewiki.com/) | Bodyweight-filtered demonstrations. | beginner | do-not-fetch |

## Resistance bands

The user's list had two "ACE resistance band" entries that both pointed at the
ACE homepage; the specific band pages were never captured. Until real URLs are
available they are recorded as **needs-url** and are not cited by the
catalogue. Band content in the catalogue is authored, not imported.

| Source | Status |
|---|---|
| ACE resistance band exercises | needs-url (homepage only) |
| ACE resistance band workouts | needs-url (homepage only) |

## Mobility, yoga and flexibility

| Source | Why it is useful | Level | Policy |
|---|---|---|---|
| [Yoga with Adriene](https://www.youtube.com/@yogawithadriene) | Long-form mobility sessions, beginner friendly. | beginner | link-only |
| [GMB Fitness](https://gmb.io/) | Joint prep and movement quality. | all | link-only |

## How this list feeds the app

- These sources justify *which* movements and *how much* volume the catalogue
  offers; they are not imported into it.
- When a session template is generated, the plan generator only uses
  `data/exercises.json` entries. Sources stay as "further reading" links.
