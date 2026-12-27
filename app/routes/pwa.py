"""PWA plumbing: manifest, service worker, health check."""

from __future__ import annotations

import os

from flask import Blueprint, current_app, jsonify, send_from_directory
from sqlalchemy import text

pwa = Blueprint("pwa", __name__)

STATIC_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static")


@pwa.get("/manifest.webmanifest")
def manifest():
    response = send_from_directory(STATIC_DIR, "manifest.webmanifest")
    response.headers["Content-Type"] = "application/manifest+json"
    return response


@pwa.get("/sw.js")
def service_worker():
    response = send_from_directory(os.path.join(STATIC_DIR, "js"), "sw.js")
    response.headers["Content-Type"] = "text/javascript; charset=utf-8"
    response.headers["Service-Worker-Allowed"] = "/"
    response.headers["Cache-Control"] = "no-cache"
    return response


@pwa.get("/healthz")
def healthz():
    status = {"status": "ok", "database": "ok", "exercises": 0}
    try:
        engine = current_app.extensions["db"].engine
        with engine.connect() as connection:
            connection.execute(text("select 1"))
    except Exception:  # pragma: no cover - defensive
        status["database"] = "error"
        status["status"] = "degraded"

    status["exercises"] = current_app.extensions["catalogue"].count
    return jsonify(status), 200 if status["status"] == "ok" else 503
