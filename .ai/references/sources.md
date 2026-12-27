---
type: Source Registry
title: Source Registry
description: Every site and dataset this project uses, with its licence and an explicit allowed / link-only / do-not-fetch access policy.
tags: [sources, licensing, robots, policy]
resource: ../../data/sources.json
status: stable
sources:
  - id: free_exercise_db
    resource: https://github.com/yuhonas/free-exercise-db
    title: free-exercise-db (Unlicense)
  - id: musclewiki
    resource: https://musclewiki.com/
    title: MuscleWiki
  - id: darebee
    resource: https://darebee.com/
    title: Darebee
  - id: hybrid_calisthenics
    resource: https://www.hybridcalisthenics.com/
    title: Hybrid Calisthenics
  - id: wger
    resource: https://wger.de/
    title: wger
---

# Source Registry

Every source this project learns from, with its licence and its access policy.
**Read this before fetching anything.** The machine-readable copy is
[`data/sources.json`](../../data/sources.json); this page explains the policy.

## Policies

| Policy | Meaning |
|---|---|
| **allowed** | Facts may be read and cross-checked; public-domain content may be reused with attribution. |
| **link-only** | Crawling is not forbidden, but the text is copyrighted: cite the URL, never copy prose. |
| **do-not-fetch** | robots.txt or terms forbid automated access. Do not request the pages, do not mirror content. |
| **personal_use** | Images may be fetched and copied locally **only for this private, unpublished personal-use app** (owner decision 2026-12-16: fair use ignored, never redistributed or hosted publicly). Source URL, page and attribution must be recorded. Text rules are unchanged. |

Policy was checked on **2026-12-16** for the image sources added below, and **2026-12-13** for the original text/fact sources; re-check before any bulk use.

## Allowed

| Id | Source | Licence | Notes |
|---|---|---|---|
| `free_exercise_db` | [yuhonas/free-exercise-db](https://github.com/yuhonas/free-exercise-db) | Unlicense (public domain) | 887 exercises, vendored as `data/exercises_base.json`. **Images are not public domain.** |
| `original` | This repository | Own work | All cues, mistakes, sets and ladders written for this project. Diagrams are CC0. |
| `wikimedia_commons` | [Wikimedia Commons](https://commons.wikimedia.org/) | Per file (CC BY-SA, CC BY or public domain) | Exercise photos and Everkinetic line art. The licence of each file is recorded in `data/media_map.json`; CC BY / CC BY-SA require attribution. Deep category search (exercise categories, CDC public-domain older-adult strength-training series, calisthenics/yoga/kettlebell collections) filled the remaining photo gaps in 2026-12-15. |

## Link-only

| Id | Source | Why |
|---|---|---|
| `ace_fitness` | [ACE Exercise Library](https://www.acefitness.org/resources/everyone/exercise-library/) | All rights reserved; certification-body technique standards. |
| `strengthlog` | [StrengthLog](https://www.strengthlog.com/) | All rights reserved; useful volume and programming advice. |
| `gmb_fitness` | [GMB Fitness](https://gmb.io/) | Crawlable but copyrighted; movement quality and joint prep. |
| `nhs_exercise` | [NHS Live Well](https://www.nhs.uk/live-well/exercise/) | Crown copyright; beginner dosage sanity checks. |
| `fitness_blender` | [Fitness Blender](https://www.fitnessblender.com/) | Follow-along sessions, no reusable data. |
| `yoga_with_adriene` | [Yoga with Adriene](https://www.youtube.com/@yogawithadriene) | Video only. |
| `calisthenics_movement`, `calisthenics_movement_yt`, `fitnessfaqs`, `thenx`, `caliverse` | see registry | Technique videos and paid programs. |
| `overcoming_gravity`, `convict_conditioning` | books | Progression theory. |

## Do not fetch

| Id | Source | Reason |
|---|---|---|
| `darebee` | [Darebee](https://darebee.com/) | robots.txt blocks AI crawlers by name ("training, scraping and live fetching"). |
| `hybrid_calisthenics` | [Hybrid Calisthenics](https://www.hybridcalisthenics.com/) | robots.txt blocks `ClaudeBot`, `anthropic-ai`, `CCBot`, … |
| `musclewiki` | [MuscleWiki](https://musclewiki.com/) | Returns `403` to scripted clients; `/api/` disallowed. |
| `bodyweightfitness_sub`, `calisthenics_sub` | Reddit | `Disallow: /` plus the Public Content Policy. |
| `wger` | [wger](https://wger.de/) | robots.txt disallows `/api/v2`; CC-BY-SA would still need an agreement. |

## Personal use (photos only)

Photo sources used to replace the 110 variation/mismatch photos on 2026-12-16.
Each is recorded with `policy: personal_use` in [`data/sources.json`](../../data/sources.json);
the app is private and unpublished, and these photos must never be redistributed
or published. Per-file attribution, page and original URL live in
`data/media_map.json`.

| Id | Domain |
|---|---|
| `acropt_com` | acropt.com |
| `backintelligence_com` | backintelligence.com |
| `bodybuilding_wizard_com` | bodybuilding-wizard.com |
| `calisteniapp_com` | calisteniapp.com |
| `calisthenicsworld_org` | calisthenicsworld.org |
| `calistree_app` | calistree.app |
| `coachweb_com` | coachweb.com |
| `conorharris_com` | conorharris.com |
| `criticalbody_com` | criticalbody.com |
| `ericflag_com` | ericflag.com |
| `fitbod_me` | fitbod.me |
| `fitsimplify_com` | fitsimplify.com |
| `fitnessvolt_com` | fitnessvolt.com |
| `freetrainers_com` | freetrainers.com |
| `gmb_io` | gmb.io |
| `google_storage` | storage.googleapis.com |
| `gymbox_de` | gymbox.de |
| `gymless_org` | gymless.org |
| `hingehealth_com` | hingehealth.com |
| `jefit_com` | cdn.jefit.com |
| `julielohre_com` | julielohre.com |
| `liftmanual_com` | liftmanual.com |
| `marathonhandbook_com` | marathonhandbook.com |
| `medium_com` | medium.com |
| `motra_com` | motra.com |
| `muscleandfitness_com` | muscleandfitness.com |
| `muscleandstrength_com` | muscleandstrength.com |
| `opstudiohk_com` | opstudiohk.com |
| `pikabu_ru` | pikabu.ru |
| `pinterest_com` | pinterest.com |
| `popsugar_com` | popsugar.com |
| `rollerderbyathletics_com` | rollerderbyathletics.com |
| `samarpanphysioclinic_com` | samarpanphysioclinic.com |
| `self_com` | self.com |
| `setforset_com` | setforset.com |
| `skimble_com` | skimble.com |
| `soletreadmills_com` | soletreadmills.com |
| `tomsguide_com` | tomsguide.com |
| `totalworkout_fitness` | totalworkout.fitness |
| `trainheroic_com` | trainheroic.com |
| `virtuagym_com` | exercises.virtuagym.com |
| `wellfitinsider_com` | wellfitinsider.com |
| `yogajournal_com` | yogajournal.com |
| `youtube_com` | youtube.com |

## How a source gets added

1. Check `robots.txt` and the terms; record the date you checked.
2. Add it to [`data/sources.json`](../../data/sources.json) with `id`, `policy`
   and `license`.
3. Add a row to the matching table here, under the right policy heading.
4. Only then reference it from `data/exercises.json` (`sources: [...]`).
