---
type: Standard
title: Open Knowledge Format (OKF)
description: How to write and maintain knowledge in this repository's .ai bundle using Google Cloud's Open Knowledge Format v0.2.
resource: https://github.com/GoogleCloudPlatform/knowledge-catalog/blob/main/okf/SPEC.md
tags: [okf, conventions, ai, knowledge]
status: stable
generated:
  by: pi/deepseek-flash
  at: 2026-12-13T22:28:16Z
sources:
  - id: spec
    resource: https://github.com/GoogleCloudPlatform/knowledge-catalog/blob/main/okf/SPEC.md
    title: OKF SPEC.md (v0.2)
  - id: overview
    resource: https://agentic-ai.readthedocs.io/en/latest/Standards/open-knowledge-format/
    title: Open Knowledge Format overview
---

# Open Knowledge Format (OKF)

OKF is a vendor-neutral format published by Google Cloud for packaging
knowledge for humans and AI agents (current version 0.2). A knowledge
**bundle** is a directory of Markdown files with YAML frontmatter; each file is
one **concept**, its path is its identity, and Markdown links between files form
a knowledge graph.[^spec]

**Rule for this repository:** everything under [`.ai/`](/index.md) is an OKF
bundle. Every file added or edited there must follow the instructions below.

## Bundle layout

- `.ai/` is the bundle root. Organise concepts in topic folders (for example
  [`project/`](/project/index.md) or [`general-knowledge/`](/general-knowledge/index.md)).
- `index.md` and `log.md` are **reserved** names at any level and are never
  concepts. Every other `.md` file is a concept.
- One concept per file. Use lowercase `snake_case` file names
  (`workout_model.md`, `nutrition_log.md`).
- External material, code or run instructions may go in a `references/`
  folder (optional convention).

## Concept documents

Each concept is a UTF-8 Markdown file starting with a YAML frontmatter block
delimited by `---`.

| Key | Required | Notes |
|---|---|---|
| `type` | **yes** | Free text, non-empty (e.g. `Standard`, `Domain Concept`, `Runbook`, `Decision`, `Reference`). Not centrally registered. |
| `title` | recommended | Human-readable name. |
| `description` | recommended | One sentence; shown in indexes. |
| `resource` | recommended | URL or path of the thing described. |
| `tags` | recommended | YAML list. |
| `status` | optional | `draft`, `stable` (default) or `deprecated`. |
| `stale_after` | optional | ISO 8601 UTC instant after which the content should be re-checked. |
| `generated` | optional | `{ by, at }` — who wrote the current content and when. `by` required. |
| `verified` | optional | List of `{ by, at }` — who confirmed the content. A bare `{ by, at }` mapping counts as a one-element list. |
| `sources` | optional | List of `{ resource, id?, title?, author?, usage_count?, last_modified? }`, with an optional `usage_window` sibling. |

- Custom keys are allowed; tools must preserve unknown keys.
- The body has no required sections. Conventional headings: `# Schema`,
  `# Examples`, `# Computation`. Prefer structural Markdown (headings, lists,
  tables) over long prose.
- Attribute claims with footnotes whose labels match a `sources[].id`
  (e.g. `[^spec]`).
- `usage_count` records how often a source was exercised over `usage_window`
  (`{ from, to }`), a liveness signal; `last_modified` is when the source
  itself last changed.
- Timestamps are ISO 8601 with an explicit UTC offset (`2026-12-13T22:28:16Z`).
- `timestamp` and a `# Citations` body section are v0.1 forms; use
  `generated.at` and `sources` instead.

Minimal example:

```markdown
---
type: Domain Concept
title: Workout Session
description: One training session performed by the user, made of ordered exercises.
tags: [training, domain]
generated:
  by: human:1230001
  at: 2026-12-13T22:28:16Z
---

# Workout Session

References one [routine](/project/overview.md) and records the
[exercise sets](/project/overview.md) actually performed.
```

## Actors and trust

Actor identifiers used in `generated.by` and `verified[].by`:

- `<producer>/<version>` for agents and tools — each agent records its own
  tool and model (e.g. `<agent-tool>/<model>`).
- `human:<id>` for people (e.g. `human:1230001`). Hand-written or
  human-confirmed content **must** use the `human:` prefix.
- `process:<id>` for automated processes (e.g. `process:ci`).

Trust tiers are derived from `verified`: no key → *unverified*; only non-human
actors → *machine-confirmed*; any `human:` actor → *human-reviewed*. When a team
member reviews AI-generated content, append an entry to `verified`.

## Links

- Use standard Markdown links. Prefer bundle-relative links starting with `/`,
  resolved from the `.ai/` root (`[OKF](/general-knowledge/open_knowledge_format.md)`).
- Meaning comes from the surrounding sentence, so write the relation in prose
  ("FK to [workout sessions](/project/overview.md)").
- Broken links are tolerated: they mark knowledge not yet written. Prefer a
  broken link over inventing content.

## Index files (`index.md`)

- Put an `index.md` in each folder for progressive disclosure: agents read it
  first, then open the concepts they need.
- No frontmatter, except the bundle-root [`index.md`](/index.md), which may
  carry `okf_version`.
- Body: headings grouping links, each with a short description.
- When you add, rename or remove a concept, update the folder's `index.md`.

## Log files (`log.md`)

- Newest-first entries grouped under `## YYYY-MM-DD` headings.
- Entries are short prose; bold labels such as **Creation** or **Update** are
  conventional.
- Record notable changes to the bundle in the root [`log.md`](/log.md).

## Project checklist

Before committing changes to `.ai/`:

1. Every non-reserved `.md` file has parseable YAML frontmatter.
2. Every frontmatter block has a non-empty `type`.
3. `index.md` files have no frontmatter (except `okf_version` at the root) and
   list the folder's concepts.
4. `log.md` entries are newest-first under `## YYYY-MM-DD` headings.

[^spec]: OKF SPEC.md v0.2, GoogleCloudPlatform/knowledge-catalog.
