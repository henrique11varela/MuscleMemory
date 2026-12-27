# Provenance — `exercises_base.json`

## Origin

| Field | Value |
|---|---|
| Dataset | [yuhonas/free-exercise-db](https://github.com/yuhonas/free-exercise-db) |
| File | `dist/exercises.json` |
| Retrieved | 2026-12-13 |
| Rows | 887 |
| Size | 996 KB |
| sha256 | `11a126919fd0778c7fc9b696ecee9f003876bd854f830d9def5fe02727884755` |
| Licence | **Unlicense (public domain)** for the exercise data |
| Images | **Not public domain** — the images from this dataset are vendored locally in `media/photos/` only for this private personal-use app and are flagged `unverified-upstream` in `data/media_map.json`; not for publication |

## Why it is vendored

It gives the catalogue a legally clean, searchable long tail (`.ai/tools/
exercise_search.py --include-base`) and a source of factual fields (equipment, muscles, mechanic)
that we do not have to guess. It is **not** the curated catalogue: entries from
it carry `curated: false` and have no authored cues.

## Refresh procedure

```bash
curl -sSL -o data/exercises_base.json \
  https://raw.githubusercontent.com/yuhonas/free-exercise-db/main/dist/exercises.json
shasum -a 256 data/exercises_base.json   # update this file with the new hash
uv run python .ai/tools/validate_exercises.py
```

Update the retrieval date and hash above whenever the file changes, and record
it in `.ai/log.md`.
