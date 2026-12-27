"""Serve GIFs, photos and diagrams with cache headers and no path traversal."""

from __future__ import annotations

import os

from flask import Blueprint, abort, current_app, send_from_directory

media = Blueprint("media", __name__)

ALLOWED_ROOTS = ("gifs", "photos", "diagrams")


@media.get("/<path:subpath>")
def serve(subpath):
    if not subpath.startswith(ALLOWED_ROOTS):
        abort(404)

    root = os.path.realpath(current_app.config["MEDIA_DIR"])
    target = os.path.realpath(os.path.join(root, subpath))
    if not target.startswith(root + os.sep) or not os.path.isfile(target):
        abort(404)

    directory, filename = os.path.split(target)
    response = send_from_directory(directory, filename, max_age=31_536_000)
    response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return response
