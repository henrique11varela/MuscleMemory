# syntax=docker/dockerfile:1

# ---- build the virtualenv with uv ------------------------------------------
FROM python:3.12-slim AS build

COPY --from=ghcr.io/astral-sh/uv:0.11.23 /uv /uvx /usr/local/bin/

ENV UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never

WORKDIR /srv

# Dependencies first: this layer is cached until pyproject.toml/uv.lock change.
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# ---- runtime ---------------------------------------------------------------
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/srv/.venv/bin:$PATH" \
    HOST=0.0.0.0 \
    PORT=8000 \
    DATABASE_URL=sqlite:////srv/data/app.db

# Build with the host UID/GID so the bind-mounted ./data is writable without
# running as root. Override with UID=/GID= when the host differs from 1000.
ARG UID=1000
ARG GID=1000
RUN groupadd --gid ${GID} app && \
    useradd --uid ${UID} --gid ${GID} --create-home app
WORKDIR /srv

COPY --from=build /srv/.venv /srv/.venv
COPY app ./app
COPY core ./core
COPY main.py ./
COPY data/exercises.json data/vocab.json data/sources.json data/media_map.json ./data/
COPY media ./media

RUN mkdir -p /srv/data && chown -R app:app /srv
USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD python -c "import urllib.request,sys; \
r=urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=4); \
sys.exit(0 if r.status == 200 else 1)"

CMD ["gunicorn", "--workers", "2", "--threads", "4", \
     "--bind", "0.0.0.0:8000", "--access-logfile", "-", "app:create_app()"]
