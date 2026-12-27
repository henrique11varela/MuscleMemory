"""Configuration, driven by environment variables with local-friendly defaults."""

from __future__ import annotations

import os
from datetime import timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

try:  # optional: .env support without making it mandatory
    from dotenv import load_dotenv

    load_dotenv(os.path.join(ROOT, ".env"))
except Exception:  # pragma: no cover
    pass


class Config:
    HOST = os.environ.get("HOST", "127.0.0.1")
    PORT = int(os.environ.get("PORT", "8000"))
    DEBUG = os.environ.get("FLASK_DEBUG", "0") == "1"
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-only-change-me")

    DATABASE_URL = os.environ.get(
        "DATABASE_URL", "sqlite:///" + os.path.join(ROOT, "data", "app.db"))

    EXERCISES_PATH = os.environ.get(
        "EXERCISES_PATH", os.path.join(ROOT, "data", "exercises.json"))
    MEDIA_DIR = os.environ.get("MEDIA_DIR", os.path.join(ROOT, "media"))

    JSON_SORT_KEYS = False
    SEND_FILE_MAX_AGE_DEFAULT = 3600

    # auth session cookie: HttpOnly + SameSite always; Secure behind HTTPS only
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "0") == "1"
    PERMANENT_SESSION_LIFETIME = timedelta(days=30)
