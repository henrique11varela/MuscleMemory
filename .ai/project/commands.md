---
type: Runbook
title: Commands
description: Every command needed to run, test, maintain and containerise the app.
tags: [commands, uv, docker, testing]
status: stable
generated:
  by: pi/deepseek-flash
  at: 2026-12-14T01:10:00Z
---

# Commands

## App

```bash
uv sync                       # create .venv from uv.lock (also fetches Python 3.12)
SECRET_KEY=change-me uv run main.py          # http://127.0.0.1:8000
FLASK_DEBUG=1 uv run main.py --port 8011     # local dev (allows the default SECRET_KEY)
uv run python -c "import secrets; print(secrets.token_hex(32))"   # generate SECRET_KEY
```

`SECRET_KEY` is required outside testing/debug: `create_app` raises if it is
still the placeholder `dev-only-change-me`. Put it in `.env` for convenience.

## Tests

```bash
uv run pytest                  # everything: tests/ + .ai/tools/tests/
uv run pytest tests -q         # app tests only
uv run pytest -k pwa -q        # one area
```

**Rule:** every app run and every test goes through `uv run`. Never call a bare
`python`, `python3` or `.venv/bin/python` for them.

The maintenance scripts under `.ai/tools/` have no third-party dependencies,
so they still work with a plain `python3`, but the standard invocation here is
`uv run python .ai/tools/<script>.py` for consistency.

## Data maintenance

```bash
uv run python .ai/tools/build_catalogue.py      # data/parts/*.json + media_map -> data/exercises.json
uv run python .ai/tools/validate_exercises.py   # schema, vocab, ladders, media files exist
uv run python .ai/tools/render_diagrams.py      # pose table -> media/diagrams/*.svg
uv run python .ai/tools/fetch_photos.py         # vendor any remote photo into media/photos/
uv run python .ai/tools/make_icons.py           # regenerate PWA icons (needs rsvg-convert)
uv run python .ai/tools/exercise_search.py "band row"
```

## Docker

```bash
SECRET_KEY=change-me docker compose up --build   # http://localhost:8000
COOKIE_SECURE=1 SECRET_KEY=... docker compose up # behind HTTPS
APP_PORT=8123 docker compose up --build    # if 8000 is taken
docker compose logs -f app
docker compose ps                          # shows "healthy"
docker compose down
docker compose build --no-cache
UID=$(id -u) GID=$(id -g) docker compose up --build  # host user != 1000
```

The runtime container runs as the host UID/GID (build args `UID`/`GID`,
default `1000:1000`) so the `./data:/srv/data` bind mount is writable by the
non-root user. Set them in `.env` if your user id differs.

| Piece | Detail |
|---|---|
| Image | multi-stage: `uv sync --frozen --no-dev` then `python:3.12-slim` runtime |
| Server | `gunicorn -w 2 --threads 4 app:create_app()` on `0.0.0.0:8000` |
| Data | `./data` mounted at `/srv/data`, so `exercises.json` and `app.db` persist |
| Health | container healthcheck hits `/healthz` every 30 s |
| Host port | `APP_PORT` env var, default `8000` |

## Environment variables

| Variable | Default | Purpose |
|---|---|---|
| `HOST` | `127.0.0.1` | bind address (`0.0.0.0` in Docker) |
| `PORT` | `8000` | bind port |
| `DATABASE_URL` | `sqlite:///<repo>/data/app.db` | SQLAlchemy URL |
| `EXERCISES_PATH` | `<repo>/data/exercises.json` | catalogue file |
| `MEDIA_DIR` | `<repo>/media` | photos and diagrams |
| `FLASK_DEBUG` | `0` | reloader and debug pages (also allows the default `SECRET_KEY`) |
| `SECRET_KEY` | `dev-only-change-me` | **required** outside testing/debug; signs the login session cookie (changing it logs everyone out) |
| `COOKIE_SECURE` | `0` | set to `1` when served over HTTPS so the session cookie is `Secure` |

Deployment is network-agnostic: LAN, private VPN or a TLS-terminating reverse
proxy in front of the container; no provider-specific configuration exists in
the app.

## Reset local data

```bash
rm -f data/app.db data/app.db-wal data/app.db-shm
```
