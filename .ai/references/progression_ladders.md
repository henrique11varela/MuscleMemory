---
type: Reference Collection
title: Progression Ladders
description: How each movement family advances in data/exercises.json, from the easiest regression to the hardest progression.
tags: [calisthenics, progression, programming, catalogue]
resource: /project/exercise_catalogue.md
status: stable
generated:
  by: pi/deepseek-flash
  at: 2026-12-13T23:40:00Z
sources:
  - id: original
    resource: null
    title: Authored for this project
  - id: overcoming_gravity
    resource: https://stevenlow.org/overcoming-gravity/
    title: Overcoming Gravity (progression theory, link only)
---

# Progression Ladders

Each ladder is a chain of catalogue ids connected by `regressions` and
`progressions`. The plan generator walks a chain: pick the hardest step the
user can do for the prescribed sets and reps, then advance when the rule below
is met.

Every id here exists in [`data/exercises.json`](../../data/exercises.json); the
validator rejects a ladder step that points at nothing.

## Advancement rule

| Signal | Action |
|---|---|
| 3 sets of the **top** of the rep range, 2 reps in reserve, on 2 sessions in a row | move to the next step |
| Form breaks (hips sag, knees cave, shoulders shrug) | repeat the same step, add a set |
| Cannot reach the bottom of the range with clean form | drop back one step for 2–3 weeks |
| Joint pain (not muscle soreness) | regress immediately and check the [media/technique reference](/references/exercise_media_plan.md) |

## Vertical pull — pull-up family

`dead_hang` → `active_hang` → `scapular_pull_up` → `negative_pull_up` →
`band_assisted_pull_up` → `chin_up` → `pull_up` → `chest_to_bar_pull_up` →
`archer_pull_up` → `one_arm_pull_up`

Side branches: `wide_pull_up`, `close_grip_chin_up`, `typewriter_pull_up` are
variations of `pull_up`/`archer_pull_up`, not separate rungs.
Explosive path: `pull_up` → `explosive_pull_up` → `muscle_up`, with
`l_sit_pull_up` as the strength prerequisite for the transition.

## Horizontal pull — row family

`towel_row` → `australian_pull_up` → `feet_elevated_row` →
`tuck_front_lever_row` → `front_lever_row`

`ring_row` slots between `towel_row` and `feet_elevated_row` when rings exist.
Weighted path: `db_row` → `db_renegade_row`.

## Horizontal push — push-up family

`wall_push_up` → `incline_push_up` → `knee_push_up` → `push_up` →
`decline_push_up` → `archer_push_up` → `one_arm_push_up`

Variations that do not change the rung: `diamond_push_up`, `wide_push_up`,
`hindu_push_up`, `spiderman_push_up`, `explosive_push_up`, `clap_push_up`,
`typewriter_push_up`. Band alternative: `band_press` → `band_chest_fly`.

## Vertical push — press family

`pike_push_up` → `elevated_pike_push_up` → `wall_handstand_push_up` →
`freestanding_handstand_push_up`

`handstand_wall_walk` is the on-ramp to `wall_handstand_push_up`.
Dips are their own branch: `bench_dip`/`dip_negative` → `parallel_bar_dip` →
`ring_dip`. Dumbbell path: `db_floor_press` → `db_bench_press`, and
`db_overhead_press` → `db_push_press` → `db_thruster`.

## Squat family

`chair_squat` → `bodyweight_squat` → `split_squat` → `bulgarian_split_squat` →
`pistol_squat` → `shrimp_squat`

Assist path: `assisted_pistol_squat` sits between
`bulgarian_split_squat` and `pistol_squat`. Frontal-plane branch:
`lateral_lunge` → `cossack_squat` → `pistol_squat`. Loaded path:
`db_goblet_squat`/`kb_goblet_squat` → `db_bulgarian_split_squat`.

## Hinge family

`glute_bridge` → `glute_bridge_march`/`single_leg_glute_bridge` → `hip_thrust`
→ `db_hip_thrust`

Posterior chain: `good_morning` → `db_rdl` → `db_single_leg_rdl`;
`nordic_curl_negative` → `nordic_curl`; `superman`/`back_extension` →
`reverse_hyper`. Kettlebell: `kb_deadlift` → `kb_swing`, and `kb_clean` →
`kb_press` → `kb_turkish_get_up`.

## Core family

Anti-extension: `knee_plank` → `plank` → `hollow_body_hold` → `hollow_rock` →
`tuck_l_sit` → `l_sit` → `v_sit`

Flexion: `reverse_crunch` → `leg_raise` → `hanging_knee_raise` →
`hanging_leg_raise` → `toes_to_bar` → `tuck_l_sit`

Lateral: `side_plank` → `side_plank_dip`; `reverse_plank` →
`copenhagen_plank`. Rotation: `crunch` → `bicycle_crunch` → `russian_twist`.

## Skill family

| Skill | Ladder |
|---|---|
| Handstand | `wall_handstand_hold` → `freestanding_handstand_hold` |
| Planche | `pseudo_planche_push_up` → `planche_lean` → `tuck_planche` → `straddle_planche` |
| Front lever | `hanging_knee_raise` → `tuck_front_lever` → `front_lever` |
| Support strength | `support_hold_parallel_bars` → `ring_support_hold` → `ring_dip` |
| Balance | `crow_pose` → `headstand` → `wall_handstand_hold` |

## Conditioning family

`bear_plank_hold` → `bear_crawl` → `crab_walk`;
`squat_jump` → `broad_jump`; `walking_lunge` → `jump_lunge`;
`jumping_jack` → `star_jump`.
