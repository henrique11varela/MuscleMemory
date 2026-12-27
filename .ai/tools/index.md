# Maintenance Tools

AI-only scripts for data maintenance and exercise lookup. Standard library
only, with no dependence on the Flask app; run them from the repository root
with `uv run python .ai/tools/<script>.py`. Tests live in `tests/` beside the
scripts and run under the same `uv run pytest` as the app suite.

## Scripts

- `build_catalogue.py` — merge the hand-authored `data/parts/*.json` and
  `data/media_map.json` into `data/exercises.json`.
- `validate_exercises.py` — check the catalogue against
  `data/vocab.json`, `data/sources.json`, the ladder links and the local media
  files; must print OK before any data commit.
- `render_diagrams.py` — render the per-exercise pose library, spine/IK
  mannequin, anchored props and motion arrow into `media/diagrams/<id>.svg`
  (CC0); `--check` fails when an exercise has no diagram.
- `fetch_photos.py` — vendor remote photos into `media/photos/<id>/` and
  rewrite `data/media_map.json` to local paths, keeping licence and
  attribution.
- `make_icons.py` — regenerate the PWA icons from the authored SVG (needs
  `rsvg-convert`).
- `exercise_search.py` — search the catalogue from the command line, wrapping
  `core/catalogue.py` so CLI and web API agree.

## Tests

`tests/test_*.py` — stdlib `unittest` suites for each script, using fixture
catalogues and temp files. Run everything with `uv run pytest`, or one file
with `uv run python .ai/tools/tests/test_<script>.py`.
