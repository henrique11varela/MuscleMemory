---
type: Stack
title: Stack
description: Python 3.12 + uv + Flask + SQLAlchemy + Jinja/vanilla JS PWA, with Docker Compose for running it.
tags: [stack, python, flask, pwa, docker]
status: stable
generated:
  by: pi/deepseek-flash
  at: 2026-12-14T01:10:00Z
---

# Stack

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.12, pinned in `.python-version` | Modern typing, uv can install it |
| Dependencies | **uv** (`pyproject.toml` + committed `uv.lock`) | One tool for venv, Python version, lock, scripts |
| Web framework | Flask 3 (app factory + blueprints) | Small surface, no ceremony, easy testing |
| Database | SQLAlchemy 2 + SQLite (`data/app.db`) | No server to run; ORM for the M2 logging tables |
| Templates | Jinja2 | Server-rendered pages, works without JS |
| Frontend JS | Vanilla JS (`app/static/js/app.js`, `sw.js`) | No Node toolchain; uv stays the only manager |
| PWA | Web app manifest + service worker | Installable, offline shell, cached pages/media |
| Serving in Docker | gunicorn (`app:create_app()`) | Production-ish WSGI server |
| Auth | Werkzeug password hashing + Flask session cookie + session-bound CSRF token | No extra dependency; multiuser family accounts |
| Tests | pytest (+ `.ai/tools/tests` with stdlib `unittest`) | App tests and data-tool tests stay separate |

## Deliberate non-choices

- **No Node, no bundler, no npm** — CSS and JS are plain files served by Flask.
- **No external auth service** — accounts are username + password stored in
  SQLite with werkzeug hashing, Flask signed-cookie sessions (`SECRET_KEY`,
  HttpOnly, SameSite=Lax, optional `Secure`) and session-bound CSRF tokens
  (no extra dependency). No OAuth/email/password recovery.
- **No SPA framework** — pages are rendered on the server; the service worker
  provides the offline behaviour.

## Dependencies

Runtime: `flask`, `python-dotenv`, `sqlalchemy`, `gunicorn`.
Dev only: `pytest`, `pytest-cov`.

## Shared code

`core/catalogue.py` is **dependency-free** and holds the catalogue search, so the
CLI tools (`.ai/tools/exercise_search.py`) and the web API cannot disagree, and the
tools keep working without Flask installed.
