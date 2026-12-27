# Skills

Reusable, step-by-step procedures. A skill is not a rule: the rules live in
[`workflow/`](/workflow/index.md) and always apply. A skill is the *how* for a
recurring request, and each one declares a `trigger` in its frontmatter — when a
request matches that trigger, follow the skill's steps in order.

## Available skills

- [Prepare Commits](/skills/prepare_commits.md) — use when asked to commit,
  prepare commits or split work into commits.
- [Search Exercises](/skills/search_exercises.md) — use when asked about an
  exercise, muscle, progression or home alternative; answers from
  `data/exercises.json`.

## Adding a skill

1. Create `<skill_name>.md` here, `snake_case`, one procedure per file.
2. Frontmatter: `type: Skill`, `title`, `description`, a `trigger` written as
   the user request it answers, `tags`, `status`, `generated`.
3. Body: numbered steps with the exact commands and the stopping points where
   the user must confirm something.
4. Link it from this index, from [`.ai/index.md`](/index.md) if it is a common
   one, and add a [log](/log.md) entry.
